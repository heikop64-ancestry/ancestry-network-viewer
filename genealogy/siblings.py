"""Biological sibling side branches and their immediate family units."""
from __future__ import annotations
from i18n import tr

from collections import defaultdict
from collections import deque
from dataclasses import dataclass, field
from typing import Iterator, Literal
import re
from statistics import median

from gedcom.model import GedcomDocument
from .relationships import (Direction, GenealogyPath, ParentEdge,
                            TraversalResult, biological_parent_edges)
from .start_rules import CalculationResult, StartPersonResult, calculate_descendants
from .relationships import biological_ancestors
from .exclusions import excluded_person_xrefs

SiblingMode = Literal[
    "none", "all", "partnered", "biological_children", "biological_descendants"
]
GenerationBoundary = int | Literal["all"]
SIBLING_GENERATIONS = tuple(range(0, -11, -1))
SIBLING_CHILD_YEARS = tuple(range(1800, 2026, 25))
ESTIMATED_GENERATION_YEARS = 30
SiblingRange = Literal["before", "after", "own"]


@dataclass(frozen=True)
class SiblingSettings:
    """Global sibling settings, independent of ancestor/descendant rules."""

    generation_boundary: GenerationBoundary = -2
    before_mode: SiblingMode = "none"
    after_mode: SiblingMode = "none"
    include_own_siblings: bool = False
    only_selected_ancestors: bool = False
    include_descendant_partners: bool = False
    always_children_from_year: int | None = None
    include_own_sibling_partners: bool = False

    def __post_init__(self):
        if self.always_children_from_year is not None and (
            type(self.always_children_from_year) is not int
            or self.always_children_from_year not in SIBLING_CHILD_YEARS
        ):
            raise ValueError(tr('Kinder-Jahresgrenze muss zwischen 1800 und 2025 in 25-Jahres-Schritten liegen oder Nie sein.'))
        if self.generation_boundary != "all" and (
            type(self.generation_boundary) is not int or self.generation_boundary not in SIBLING_GENERATIONS
        ):
            raise ValueError(tr("Geschwistergrenze muss zwischen 0 und -10 oder 'all' sein"))
        allowed = {
            "none", "all", "partnered", "biological_children",
            "biological_descendants",
        }
        if self.before_mode not in allowed or self.after_mode not in allowed:
            raise ValueError(tr('Ungültiger Geschwisterfilter'))


@dataclass(frozen=True, order=True)
class PartnerEdge:
    """A documented marriage/partnership edge between two GEDCOM people."""

    person_xref: str
    partner_xref: str
    family_xref: str
    relationship_type: str


@dataclass(frozen=True)
class SiblingProvenance:
    """Why a sibling was selected and through which biological parent."""

    start_xref: str
    ancestor_xref: str
    ancestor_generation: int
    shared_parent_xref: str
    ancestor_parent_edge: ParentEdge
    sibling_parent_edge: ParentEdge
    selection_range: SiblingRange


@dataclass
class SiblingStartResult:
    start_xref: str
    people: set[str] = field(default_factory=set)
    parent_edges: set[ParentEdge] = field(default_factory=set)
    partner_edges: set[PartnerEdge] = field(default_factory=set)
    provenance: dict[str, set[SiblingProvenance]] = field(default_factory=lambda: defaultdict(set))
    # Keeps the complete, lazy ancestor path graph available for provenance.
    source_traversal: TraversalResult | None = None
    descendant_partner_edges: set[PartnerEdge] = field(default_factory=set)
    additional_partner_xrefs: set[str] = field(default_factory=set)
    year_child_edges: set[ParentEdge] = field(default_factory=set)
    year_parent_years: dict[str, int] = field(default_factory=dict)

    def iter_paths_to_branchpoint(self, sibling_xref: str,
                                  max_paths: int | None = None) -> Iterator[GenealogyPath]:
        """Lazily expose every source path that led to an included sibling."""
        if self.source_traversal is None:
            return iter(())
        ancestors = sorted({p.ancestor_xref for p in self.provenance.get(sibling_xref, ())})

        def paths() -> Iterator[GenealogyPath]:
            yielded = 0
            for ancestor_xref in ancestors:
                for path in self.source_traversal.iter_paths_to(ancestor_xref):
                    yield path
                    yielded += 1
                    if max_paths is not None and yielded >= max_paths:
                        return

        return paths()


@dataclass
class SiblingCalculationResult:
    start_results: dict[str, SiblingStartResult]
    people: set[str]
    parent_edges: set[ParentEdge]
    partner_edges: set[PartnerEdge]


def _mode_matches(mode: SiblingMode, sibling_xref: str,
                  partnered_people: set[str],
                  children_by_parent: dict[str, list[ParentEdge]]) -> bool:
    if mode == "none":
        return False
    if mode == "all":
        return True
    if mode == "partnered":
        return sibling_xref in partnered_people
    if mode == "biological_descendants":
        return bool(children_by_parent.get(sibling_xref))
    return bool(children_by_parent.get(sibling_xref))


def _family_relationship_type(family) -> str:
    marriage = family.raw_record.first("MARR") if family.raw_record else None
    return "marriage" if marriage else "partnership"


def _edges_to_ancestor(traversal: TraversalResult, ancestor_xref: str) -> set[ParentEdge]:
    """Return all reachable path edges from the start to one ancestor."""
    incoming: dict[str, list[ParentEdge]] = defaultdict(list)
    for edge in traversal.edges:
        incoming[edge.parent_xref].append(edge)
    toward = {ancestor_xref}
    queue = deque([ancestor_xref])
    result: set[ParentEdge] = set()
    roots = set(traversal.start_xrefs)
    while queue:
        current = queue.popleft()
        for edge in incoming.get(current, ()):
            result.add(edge)
            if edge.child_xref not in toward and edge.child_xref not in roots:
                toward.add(edge.child_xref)
                queue.append(edge.child_xref)
            elif edge.child_xref in roots:
                toward.add(edge.child_xref)
    return result


def _estimated_birth_years(document: GedcomDocument, parent_edges: list[ParentEdge]) -> dict[str, int]:
    """Estimate missing years from the last dated biological ancestor.

    Prefer the nearest known ancestor (+30 years per generation); if none
    exists, use the nearest dated biological relative in either direction.
    Equal-distance estimates use their median, independent of record order.
    Never write estimates back into GEDCOM or use unrelated partners.
    """
    exact = {}
    for xref, person in document.people.items():
        match = re.search(r"(?<!\d)(1[0-9]{3}|20[0-9]{2})(?!\d)", person.birth_date or "")
        if match:
            exact[xref] = int(match.group(1))
    down = defaultdict(set)
    both = defaultdict(set)
    for edge in parent_edges:
        parent, child = edge.parent_xref, edge.child_xref
        down[parent].add((child, ESTIMATED_GENERATION_YEARS))
        both[parent].add((child, ESTIMATED_GENERATION_YEARS))
        both[child].add((parent, -ESTIMATED_GENERATION_YEARS))

    def propagate(graph):
        years = dict(exact)
        frontier = set(exact)
        while frontier:
            candidates = defaultdict(list)
            for xref in frontier:
                for other, delta in graph.get(xref, ()):
                    if other not in years:
                        candidates[other].append(years[xref] + delta)
            additions = {xref: round(median(values)) for xref, values in candidates.items()}
            years.update(additions)
            frontier = set(additions)
        return years

    return {**propagate(both), **propagate(down)}


def calculate_siblings(document: GedcomDocument, calculation: CalculationResult,
                       settings: SiblingSettings | None = None,
                       ancestor_depths: dict[str, int | None] | None = None
                       ) -> SiblingCalculationResult:
    """Select biological siblings of ancestors and their immediate family units.

    Generation limits apply only to the ancestor whose siblings are considered.
    They never cut off the source ancestor traversal. Ancestor paths remain
    available lazily through each ``SiblingStartResult.source_traversal``.
    The per-start ancestor depth caps the older-than-boundary range.
    """
    settings = settings or SiblingSettings()
    ancestor_depths = ancestor_depths or {}
    parent_edges = biological_parent_edges(document)
    parents_by_child: dict[str, list[ParentEdge]] = defaultdict(list)
    children_by_parent: dict[str, list[ParentEdge]] = defaultdict(list)
    for edge in parent_edges:
        parents_by_child[edge.child_xref].append(edge)
        children_by_parent[edge.parent_xref].append(edge)

    partner_families: dict[str, list[tuple[str, str, str]]] = defaultdict(list)
    partnered_people: set[str] = set()
    for family in document.families.values():
        first, second = family.husband_xref, family.wife_xref
        if not first or not second or first == second:
            continue
        kind = _family_relationship_type(family)
        partnered_people.update((first, second))
        partner_families[first].append((second, family.xref, kind))
        partner_families[second].append((first, family.xref, kind))
    for values in partner_families.values():
        values.sort()

    excluded = excluded_person_xrefs(document) if settings.include_descendant_partners else set()
    birth_years = (_estimated_birth_years(document, parent_edges)
                   if settings.always_children_from_year is not None else {})
    per_start: dict[str, SiblingStartResult] = {}
    all_people: set[str] = set()
    all_parent_edges: set[ParentEdge] = set()
    all_partner_edges: set[PartnerEdge] = set()

    for start_xref, start_result in calculation.start_results.items():
        selected = SiblingStartResult(start_xref)
        if start_result.hide_siblings:
            per_start[start_xref] = selected
            continue
        descendant_roots: set[str] = set()
        sibling_branch_people: set[str] = set()
        traversed_descendants: dict[str, set[str]] = defaultdict(set)
        own_only = settings.generation_boundary == 0
        own_mode = settings.after_mode if own_only else "none"
        traversal = (start_result.traversals.get("ancestors")
                     if settings.only_selected_ancestors or own_only
                     else biological_ancestors(document, [start_xref]))
        selected.source_traversal = traversal
        if traversal is None:
            per_start[start_xref] = selected
            continue

        # The checkbox always selects own siblings. At generation zero the
        # near-side filter can also select them and extend their branches.
        if settings.include_own_siblings or own_mode != "none":
            visited_own_siblings = set()
            for ancestor_edge in parents_by_child.get(start_xref, ()):
                shared_parent = ancestor_edge.parent_xref
                for sibling_edge in children_by_parent.get(shared_parent, ()):
                    sibling_xref = sibling_edge.child_xref
                    if sibling_xref == start_xref:
                        continue
                    matches = _mode_matches(own_mode, sibling_xref, partnered_people, children_by_parent)
                    if not settings.include_own_siblings and not matches:
                        continue
                    selected.provenance[sibling_xref].add(SiblingProvenance(
                        start_xref=start_xref,
                        ancestor_xref=start_xref,
                        ancestor_generation=0,
                        shared_parent_xref=shared_parent,
                        ancestor_parent_edge=ancestor_edge,
                        sibling_parent_edge=sibling_edge,
                        selection_range="own",
                    ))
                    sibling_branch_people.add(sibling_xref)
                    selected.people.update((start_xref, shared_parent, sibling_xref))
                    selected.parent_edges.update((ancestor_edge, sibling_edge))
                    if settings.include_own_siblings and settings.include_own_sibling_partners:
                        for partner_xref, family_xref, kind in partner_families.get(sibling_xref, ()):
                            if partner_xref not in document.people:
                                continue
                            selected.people.add(partner_xref)
                            first, second = sorted((sibling_xref, partner_xref))
                            selected.partner_edges.add(PartnerEdge(first, second, family_xref, kind))
                    # The start person's individual descendant scope applies to
                    # each own sibling. Reuse the normal traversal, including
                    # first-step X/Y filtering and all later generations.
                    if sibling_xref not in visited_own_siblings:
                        visited_own_siblings.add(sibling_xref)
                        scope = start_result.descendant_scope if settings.include_own_siblings else False
                        depth = start_result.descendant_depth
                        if matches and own_mode == "biological_descendants":
                            scope, depth = True, None
                        branch_edges = set()
                        if scope is not False:
                            branch_edges.update(calculate_descendants(
                                document, sibling_xref, scope,
                                parent_edges=parent_edges, max_depth=depth,
                            ).edges)
                        if matches and own_mode == "biological_children":
                            branch_edges.update(calculate_descendants(
                                document, sibling_xref, True,
                                parent_edges=[edge for edge in parent_edges
                                              if children_by_parent.get(edge.child_xref)],
                            ).edges)
                        branch_people = {edge.child_xref for edge in branch_edges}
                        sibling_branch_people.update(branch_people)
                        selected.people.update(branch_people)
                        selected.parent_edges.update(branch_edges)
                        if settings.include_descendant_partners:
                            descendant_roots.update(branch_people - {sibling_xref})

        depth_bounds = {} if own_only else traversal.path_depth_bounds()
        ancestor_depth = ancestor_depths.get(start_xref)
        bounded_depths = (
            depth_bounds if ancestor_depth is None or settings.generation_boundary == "all"
            else traversal.path_depth_bounds(max_depth=ancestor_depth)
        )
        for ancestor_xref, (shortest_depth, longest_depth) in depth_bounds.items():
            # Generation zero is the selected person, not an ancestor.
            if shortest_depth <= 0:
                continue
            if settings.generation_boundary == "all":
                # All extends the nearer (UI: After limit) range without a
                # separate depth cap, just like the finite nearer range.
                ranges = [("before", -shortest_depth)]
            else:
                max_before_depth = abs(settings.generation_boundary)
                ranges = []
                # The shortest simple path witnesses an ancestor between the
                # start and the boundary (UI: "Nach Grenze").
                if shortest_depth <= max_before_depth:
                    ranges.append(("before", -shortest_depth))
                # UI "Vor Grenze" is the older side. Restrict its farthest
                # qualifying path to the per-start ancestor-depth limit.
                bounded = bounded_depths.get(ancestor_xref)
                bounded_longest = bounded[1] if bounded else 0
                if bounded_longest > max_before_depth:
                    ranges.append(("after", -bounded_longest))

            for selection_range, generation in ranges:
                # Traversal names are relative to the numeric boundary. The UI
                # labels follow the historical timeline: "Vor Grenze" means
                # older than the limit, "Nach Grenze" means closer to the start.
                mode = (settings.after_mode if selection_range == "before"
                        else settings.before_mode)
                if mode == "none":
                    continue

                ancestor_edges = parents_by_child.get(ancestor_xref, ())
                for ancestor_edge in ancestor_edges:
                    shared_parent = ancestor_edge.parent_xref
                    for sibling_edge in children_by_parent.get(shared_parent, ()):
                        sibling_xref = sibling_edge.child_xref
                        if sibling_xref == ancestor_xref:
                            continue
                        if not _mode_matches(mode, sibling_xref, partnered_people, children_by_parent):
                            continue

                        provenance = SiblingProvenance(
                            start_xref=start_xref,
                            ancestor_xref=ancestor_xref,
                            ancestor_generation=generation,
                            shared_parent_xref=shared_parent,
                            ancestor_parent_edge=ancestor_edge,
                            sibling_parent_edge=sibling_edge,
                            selection_range=selection_range,
                        )
                        selected.provenance[sibling_xref].add(provenance)
                        sibling_branch_people.add(sibling_xref)
                        # Include the branchpoint, common parent and all documented
                        # common-parent links. Sets deduplicate repeated discoveries.
                        selected.people.update((ancestor_xref, shared_parent, sibling_xref))
                        selected.parent_edges.update((ancestor_edge, sibling_edge))
                        selected.parent_edges.update(_edges_to_ancestor(traversal, ancestor_xref))
                        for edge in _edges_to_ancestor(traversal, ancestor_xref):
                            selected.people.update((edge.parent_xref, edge.child_xref))

                        # Include partners of the selected sibling. Both biological
                        # modes traverse all descendant generations: one filters
                        # terminal people, the other includes them.
                        for partner_xref, family_xref, kind in partner_families.get(sibling_xref, ()):
                            if partner_xref not in document.people:
                                continue
                            selected.people.add(partner_xref)
                            first, second = sorted((sibling_xref, partner_xref))
                            selected.partner_edges.add(PartnerEdge(first, second, family_xref, kind))
                        if mode in ("biological_children", "biological_descendants"):
                            # Process each root/descendant at most once per mode
                            # and start person, even with repeated ancestry paths.
                            visited = traversed_descendants[mode]
                            pending = deque()
                            if sibling_xref not in visited:
                                visited.add(sibling_xref)
                                pending.append(sibling_xref)
                            while pending:
                                descendant_parent = pending.popleft()
                                for child_edge in children_by_parent.get(descendant_parent, ()):
                                    if (mode == "biological_children"
                                            and not children_by_parent.get(child_edge.child_xref)):
                                        continue
                                    sibling_branch_people.add(child_edge.child_xref)
                                    selected.parent_edges.add(child_edge)
                                    selected.people.update((
                                        child_edge.parent_xref,
                                        child_edge.child_xref,
                                    ))
                                    if settings.include_descendant_partners and child_edge.child_xref != sibling_xref:
                                        descendant_roots.add(child_edge.child_xref)
                                    if child_edge.child_xref not in visited:
                                        visited.add(child_edge.child_xref)
                                        pending.append(child_edge.child_xref)
                        else:
                            for child_edge in children_by_parent.get(sibling_xref, ()):
                                sibling_branch_people.add(child_edge.child_xref)
                                selected.parent_edges.add(child_edge)
                                selected.people.add(child_edge.parent_xref)
                                selected.people.add(child_edge.child_xref)
                                if settings.include_descendant_partners and child_edge.child_xref != sibling_xref:
                                    descendant_roots.add(child_edge.child_xref)

        # Extend only selected sibling branches, never the unrelated spouses
        # or ancestor-path context. Each newly included child can in turn be a
        # qualifying parent; unknown or older parents stop only their branch.
        if settings.always_children_from_year is not None:
            pending = deque(sorted(sibling_branch_people))
            visited = set(sibling_branch_people)
            while pending:
                parent = pending.popleft()
                year = birth_years.get(parent)
                if year is None or year < settings.always_children_from_year:
                    continue
                for child_edge in children_by_parent.get(parent, ()):
                    child = child_edge.child_xref
                    selected.people.update((parent, child))
                    if child_edge not in selected.parent_edges:
                        selected.year_child_edges.add(child_edge)
                        selected.year_parent_years[parent] = year
                    selected.parent_edges.add(child_edge)
                    if settings.include_descendant_partners and child not in selected.provenance:
                        descendant_roots.add(child)
                    if child not in visited:
                        visited.add(child)
                        pending.append(child)

        # Expand exactly one partner hop after biological selection is done.
        # Never turn newly added partners into descendant or ancestor roots.
        if settings.include_descendant_partners:
            already_selected = selected.people | calculation.people
            for descendant in sorted(descendant_roots - excluded):
                for partner, family_xref, kind in partner_families.get(descendant, ()):
                    if partner not in document.people or partner in excluded:
                        continue
                    selected.people.add(partner)
                    first, second = sorted((descendant, partner))
                    edge = PartnerEdge(first, second, family_xref, kind)
                    selected.partner_edges.add(edge)
                    selected.descendant_partner_edges.add(edge)
                    if partner not in already_selected:
                        selected.additional_partner_xrefs.add(partner)

        per_start[start_xref] = selected
        all_people.update(selected.people)
        all_parent_edges.update(selected.parent_edges)
        all_partner_edges.update(selected.partner_edges)

    return SiblingCalculationResult(per_start, all_people, all_parent_edges, all_partner_edges)


def extend_visible_children(document: GedcomDocument, calculation: CalculationResult,
                            siblings: SiblingCalculationResult, settings: SiblingSettings,
                            *, extra_visible_by_start=None, extra_parent_edges=()) -> None:
    """Apply the additive year rule to ALL visible parents, not only sibling branches.

    Run after the other person-selection rules. Search context is intentionally
    not eligible. The rule creates only biological child links, no spouses
    or ancestors. Each newly added child may itself qualify as a parent.
    """
    cutoff = settings.always_children_from_year
    if cutoff is None:
        return
    edges = biological_parent_edges(document)
    years = _estimated_birth_years(document, edges)
    children = defaultdict(list)
    for edge in edges:
        children[edge.parent_xref].append(edge)
    extra_visible_by_start = extra_visible_by_start or {}
    existing_edges = calculation.edges | siblings.parent_edges | set(extra_parent_edges)
    for start, base in calculation.start_results.items():
        selected = siblings.start_results[start]
        visible = set(base.people) | selected.people | set(extra_visible_by_start.get(start, ()))
        pending = deque(sorted(visible))
        visited = set(visible)
        while pending:
            parent = pending.popleft()
            year = years.get(parent)
            if year is None or year < cutoff:
                continue
            for edge in children.get(parent, ()):
                child = edge.child_xref
                if edge not in existing_edges or child not in visible:
                    selected.people.update((parent, child))
                    selected.parent_edges.add(edge)
                    selected.year_child_edges.add(edge)
                    selected.year_parent_years[parent] = year
                    siblings.people.update((parent, child))
                    siblings.parent_edges.add(edge)
                if child not in visited:
                    visited.add(child)
                    pending.append(child)
    return None
