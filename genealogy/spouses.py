"""One-hop inclusion of documented spouses/partners for calculated people."""
from __future__ import annotations
from i18n import tr

from collections import defaultdict
from dataclasses import dataclass, field
from typing import Iterable

from gedcom.model import GedcomDocument

from .exclusions import excluded_person_xrefs
from .siblings import PartnerEdge
from .relationships import ParentEdge, biological_ancestors
from .start_rules import calculate_descendants


@dataclass(frozen=True)
class SpouseSettings:
    enabled: bool = False
    include_own: bool = False
    only_selected_ancestors: bool = False
    generation_limit: int | str = "all"
    include_sibling_lines: bool = False

    def __post_init__(self):
        if self.generation_limit != "all" and self.generation_limit not in range(-1, -16, -1):
            raise ValueError(tr('Gen.-Limit muss Alle oder −1 bis −15 sein'))


@dataclass
class SpouseResult:
    people: set[str] = field(default_factory=set)
    partner_edges: set[PartnerEdge] = field(default_factory=set)
    # Added person -> already-calculated spouse/partner that caused inclusion.
    provenance: dict[str, set[str]] = field(default_factory=lambda: defaultdict(set))
    parent_edges: set[ParentEdge] = field(default_factory=set)
    ancestor_generations: dict[str, dict[str, int]] = field(default_factory=dict)


def _sibling_line_targets(document, selected, visible, partnered, generation_limit,
                          active_ancestors):
    """Use only the displayed biological paths down from selected siblings."""
    edges = [edge for edge in selected.parent_edges
             if edge.parent_xref in visible and edge.child_xref in visible]
    targets = set()
    for sibling, sources in selected.provenance.items():
        generation = max(
            (source.ancestor_generation for source in sources
             if source.selection_range == "own" or active_ancestors is None
             or source.ancestor_xref in active_ancestors),
            default=None,
        )
        if generation is None or sibling not in visible:
            continue
        branch = calculate_descendants(document, sibling, True, parent_edges=edges)
        targets.update(person for person, depth in branch.generations.items()
                       if person in partnered
                       and (generation_limit == "all" or generation + depth >= generation_limit))
    targets.discard(selected.start_xref)
    return targets


def calculate_ancestor_spouses(document, calculation, settings, ancestor_depths=None,
                               visible_people=None, *, siblings=None):
    """Add partners only for eligible people in the result before partner expansion.

    Ancestry supplies generation and scope information for filtering. It never
    contributes additional ancestor people or paths to the displayed result.
    """
    visible = set(calculation.people if visible_people is None else visible_people)
    if visible_people is None and siblings is not None:
        visible.update(siblings.people)
    roots = set(calculation.start_results) & visible if settings.include_own else set()
    ancestor_generations = {}
    ancestor_depths = ancestor_depths or {}
    partnered = {pid for f in document.families.values()
                 if f.husband_xref and f.wife_xref
                 for pid in (f.husband_xref, f.wife_xref)}
    if settings.enabled:
        for start, result in calculation.start_results.items():
            graph = (result.traversals.get("ancestors") if settings.only_selected_ancestors
                     else biological_ancestors(document, [start]))
            if graph is None:
                continue
            limits = [n for n in (ancestor_depths.get(start),
                      None if settings.generation_limit == "all" else -settings.generation_limit)
                      if n is not None]
            depth_limit = min(limits) if limits else None
            targets = {pid for pid, depth in graph.generations.items()
                       if depth > 0 and (depth_limit is None or depth <= depth_limit)
                       and pid in partnered and pid in visible}
            roots.update(targets)
            ancestor_generations[start] = {pid: graph.generations[pid] for pid in targets}
        if settings.include_sibling_lines and siblings is not None:
            for start, selected in siblings.start_results.items():
                active_ancestors = None
                if settings.only_selected_ancestors:
                    traversal = calculation.start_results[start].traversals.get("ancestors")
                    active_ancestors = traversal.generations if traversal else {}
                roots.update(_sibling_line_targets(
                    document, selected, visible, partnered, settings.generation_limit,
                    active_ancestors))
    result = calculate_spouses(document, roots)
    result.ancestor_generations = ancestor_generations
    return result


def _relationship_type(family) -> str:
    marriage = family.raw_record.first("MARR") if family.raw_record else None
    return "marriage" if marriage else "partnership"


def calculate_spouses(document: GedcomDocument,
                      calculated_people: Iterable[str]) -> SpouseResult:
    """Add documented partners of the input people, exactly one relationship hop.

    Newly included spouses are never used as search roots, so their spouses,
    ancestors, descendants, and other family branches are not expanded.
    GEDCOM records are read only.
    """
    roots = set(calculated_people)
    excluded = excluded_person_xrefs(document)
    result = SpouseResult()
    for family in document.families.values():
        first, second = family.husband_xref, family.wife_xref
        if (not first or not second or first == second
                or first not in document.people or second not in document.people
                or first in excluded or second in excluded):
            continue
        if first not in roots and second not in roots:
            continue
        result.people.update((first, second))
        first_id, second_id = sorted((first, second))
        result.partner_edges.add(PartnerEdge(
            first_id, second_id, family.xref, _relationship_type(family)
        ))
        if first in roots and second not in roots:
            result.provenance[second].add(first)
        if second in roots and first not in roots:
            result.provenance[first].add(second)
    return result

