"""Biological sibling side branches and their immediate family units."""
from __future__ import annotations
from i18n import tr

from collections import defaultdict
from collections import deque
from dataclasses import dataclass, field
from typing import Iterator, Literal

from gedcom.model import GedcomDocument
from .relationships import (Direction, GenealogyPath, ParentEdge,
                            TraversalResult, biological_parent_edges)
from .start_rules import CalculationResult, StartPersonResult, calculate_descendants
from .relationships import biological_ancestors

SiblingMode = Literal[
    "none", "all", "partnered", "biological_children", "biological_descendants"
]
GenerationBoundary = int | Literal["all"]
SiblingRange = Literal["before", "after", "own"]


@dataclass(frozen=True)
class SiblingSettings:
    """Global sibling settings, independent of ancestor/descendant rules."""

    generation_boundary: GenerationBoundary = -2
    before_mode: SiblingMode = "none"
    after_mode: SiblingMode = "none"
    include_own_siblings: bool = False
    only_selected_ancestors: bool = False

    def __post_init__(self):
        if self.generation_boundary not in {-1, -2, -3, -4, "all"}:
            raise ValueError(tr("Grenze 1 muss -1, -2, -3, -4 oder 'all' sein"))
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

    per_start: dict[str, SiblingStartResult] = {}
    all_people: set[str] = set()
    all_parent_edges: set[ParentEdge] = set()
    all_partner_edges: set[PartnerEdge] = set()

    for start_xref, start_result in calculation.start_results.items():
        selected = SiblingStartResult(start_xref)
        traversal = (start_result.traversals.get("ancestors")
                     if settings.only_selected_ancestors
                     else biological_ancestors(document, [start_xref]))
        selected.source_traversal = traversal
        if traversal is None:
            per_start[start_xref] = selected
            continue

        # This option is independent of the generation boundary and the
        # before/after filters: it selects the start person's own biological
        # siblings directly.
        if settings.include_own_siblings:
            own_descendants = {}
            for ancestor_edge in parents_by_child.get(start_xref, ()):
                shared_parent = ancestor_edge.parent_xref
                for sibling_edge in children_by_parent.get(shared_parent, ()):
                    sibling_xref = sibling_edge.child_xref
                    if sibling_xref == start_xref:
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
                    selected.people.update((start_xref, shared_parent, sibling_xref))
                    selected.parent_edges.update((ancestor_edge, sibling_edge))
                    for partner_xref, family_xref, kind in partner_families.get(sibling_xref, ()):
                        if partner_xref not in document.people:
                            continue
                        selected.people.add(partner_xref)
                        first, second = sorted((sibling_xref, partner_xref))
                        selected.partner_edges.add(PartnerEdge(first, second, family_xref, kind))
                    # The start person's individual descendant scope applies to
                    # each own sibling. Reuse the normal traversal, including
                    # first-step X/Y filtering and all later generations.
                    if start_result.descendant_scope is not False:
                        if sibling_xref not in own_descendants:
                            own_descendants[sibling_xref] = calculate_descendants(
                                document, sibling_xref, start_result.descendant_scope,
                                parent_edges=parent_edges)
                        branch = own_descendants[sibling_xref]
                        selected.people.update(branch.people)
                        selected.parent_edges.update(branch.edges)

        depth_bounds = traversal.path_depth_bounds()
        ancestor_depth = ancestor_depths.get(start_xref)
        bounded_depths = (
            depth_bounds if ancestor_depth is None
            else traversal.path_depth_bounds(max_depth=ancestor_depth)
        )
        for ancestor_xref, (shortest_depth, longest_depth) in depth_bounds.items():
            # Generation zero is the selected person, not an ancestor.
            if shortest_depth <= 0:
                continue
            if settings.generation_boundary == "all":
                bounded = bounded_depths.get(ancestor_xref)
                ranges = [("before", -bounded[0])] if bounded else []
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
                # older than the limit; when there is no boundary, all eligible
                # ancestors belong to that older-side selection.
                if settings.generation_boundary == "all":
                    mode = settings.before_mode
                else:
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
                        # Include the branchpoint, common parent and all documented
                        # common-parent links. Sets deduplicate repeated discoveries.
                        selected.people.update((ancestor_xref, shared_parent, sibling_xref))
                        selected.parent_edges.update((ancestor_edge, sibling_edge))
                        selected.parent_edges.update(_edges_to_ancestor(traversal, ancestor_xref))
                        for edge in _edges_to_ancestor(traversal, ancestor_xref):
                            selected.people.update((edge.parent_xref, edge.child_xref))

                        # Keep the existing immediate family unit. The explicit
                        # biological-descendants mode additionally follows every
                        # generation of biological descendants from this sibling.
                        for partner_xref, family_xref, kind in partner_families.get(sibling_xref, ()):
                            if partner_xref not in document.people:
                                continue
                            selected.people.add(partner_xref)
                            first, second = sorted((sibling_xref, partner_xref))
                            selected.partner_edges.add(PartnerEdge(first, second, family_xref, kind))
                        if mode == "biological_descendants":
                            pending = deque([sibling_xref])
                            visited = {sibling_xref}
                            while pending:
                                descendant_parent = pending.popleft()
                                for child_edge in children_by_parent.get(descendant_parent, ()):
                                    selected.parent_edges.add(child_edge)
                                    selected.people.update((
                                        child_edge.parent_xref,
                                        child_edge.child_xref,
                                    ))
                                    if child_edge.child_xref not in visited:
                                        visited.add(child_edge.child_xref)
                                        pending.append(child_edge.child_xref)
                        else:
                            for child_edge in children_by_parent.get(sibling_xref, ()):
                                selected.parent_edges.add(child_edge)
                                selected.people.add(child_edge.parent_xref)
                                selected.people.add(child_edge.child_xref)

        per_start[start_xref] = selected
        all_people.update(selected.people)
        all_parent_edges.update(selected.parent_edges)
        all_partner_edges.update(selected.partner_edges)

    return SiblingCalculationResult(per_start, all_people, all_parent_edges, all_partner_edges)
