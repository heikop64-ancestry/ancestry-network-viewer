"""Additive per-start-person ancestor/descendant rule engine.

Generation depths are retained per start person and person. The engine merges
identities and edges only after each start person's rules have been evaluated.
"""
from __future__ import annotations
from i18n import tr
from collections import defaultdict, deque
from dataclasses import dataclass, field
from typing import Iterator, Literal

from gedcom.model import GedcomDocument
from .relationships import (Direction, GenealogyPath, ParentEdge,
                            TraversalResult, biological_parent_edges)
from .exclusions import excluded_person_xrefs

Scope = bool | Literal["X", "Y"]

@dataclass(frozen=True)
class StartPersonRules:
    person_xref: str
    ancestors: Scope = False
    descendants: Scope = False
    # Maximum ancestor generations to calculate (1 = parents); None means all.
    ancestor_depth: int | None = None
    hide_siblings: bool = False
    descendant_depth: int | None = None

    def __post_init__(self) -> None:
        if (self.ancestor_depth is not None
                and (isinstance(self.ancestor_depth, bool)
                     or not isinstance(self.ancestor_depth, int)
                     or not 1 <= self.ancestor_depth <= 15)):
            raise ValueError(tr("Vorfahrentiefe muss 'Alle' oder 1 bis 15 sein"))
        if self.descendant_depth is not None and (
            type(self.descendant_depth) is not int or not 1 <= self.descendant_depth <= 15
        ):
            raise ValueError(tr("Nachfahrentiefe muss 'Alle' oder 1 bis 15 sein"))

@dataclass
class StartPersonResult:
    person_xref: str
    people: set[str] = field(default_factory=set)
    edges: set[ParentEdge] = field(default_factory=set)
    # Minimum path depth for this start person; other path depths remain
    # recoverable from the merged graph and are not collapsed across starts.
    generations: dict[str, int] = field(default_factory=dict)
    missing_references: list[str] = field(default_factory=list)
    excluded_references: list[str] = field(default_factory=list)
    # Separate direction graphs retain path-level generation information.
    # The combined people/edges sets remain the stable, deduplicated view.
    traversals: dict[Direction, TraversalResult] = field(default_factory=dict)
    # Retain the requested scope even when the start has no children itself.
    # Own siblings inherit this rule; it cannot be inferred from visited edges.
    descendant_scope: Scope = False
    hide_siblings: bool = False
    descendant_depth: int | None = None

    def iter_paths_to(self, direction: Direction, xref: str,
                      max_paths: int | None = None) -> Iterator[GenealogyPath]:
        """Yield distinct simple paths for this start and one direction."""
        traversal = self.traversals.get(direction)
        if traversal is None:
            return iter(())
        return traversal.iter_paths_to(xref, max_paths=max_paths)

    @staticmethod
    def path_generation(direction: Direction, path: GenealogyPath) -> int:
        """Return signed generations relative to the start person."""
        return -path.generations if direction == "ancestors" else path.generations

@dataclass
class CalculationResult:
    start_results: dict[str, StartPersonResult]
    people: set[str]
    edges: set[ParentEdge]

    @property
    def generation_depths(self) -> dict[tuple[str, str], int]:
        return {(start, person): depth
                for start, result in self.start_results.items()
                for person, depth in result.generations.items()}


def _traverse_direction(document: GedcomDocument, root: str, direction: Direction,
                        scope: Scope, edges: list[ParentEdge],
                        max_depth: int | None = None) -> StartPersonResult:
    result = StartPersonResult(root, descendant_scope=scope if direction == "descendants" else False)

    def store_traversal() -> None:
        starts = (root,) if root in result.people else ()
        result.traversals[direction] = TraversalResult(
            direction=direction,
            start_xrefs=starts,
            generations=dict(result.generations),
            edges=tuple(sorted(result.edges)),
            missing_references=list(result.missing_references),
            excluded_references=list(result.excluded_references),
        )

    excluded = excluded_person_xrefs(document)
    if root not in document.people:
        result.missing_references.append(root)
        store_traversal()
        return result
    if root in excluded:
        result.excluded_references.append(root)
        store_traversal()
        return result
    result.people.add(root)
    result.generations[root] = 0
    if scope is False:
        store_traversal()
        return result

    # adjacency entries retain the original edge and direction-specific next node
    adjacency: dict[str, list[tuple[str, ParentEdge]]] = defaultdict(list)
    for edge in edges:
        if direction == "ancestors":
            adjacency[edge.child_xref].append((edge.parent_xref, edge))
        else:
            adjacency[edge.parent_xref].append((edge.child_xref, edge))
    for values in adjacency.values():
        values.sort(key=lambda item: (item[0], item[1].family_xref, item[1].parent_role))

    queue = deque([(root, 0, True)])
    best_depth = {root: 0}
    while queue:
        current, depth, first_step = queue.popleft()
        if max_depth is not None and depth >= max_depth:
            continue
        for nxt, edge in adjacency.get(current, ()):
            if first_step and scope in ("X", "Y"):
                if direction == "ancestors":
                    wanted = "mother" if scope == "X" else "father"
                    if edge.parent_role != wanted:
                        continue
                else:
                    person = document.people.get(nxt)
                    wanted = "F" if scope == "X" else "M"
                    if not person or person.sex.upper() != wanted:
                        continue
            result.edges.add(edge)
            result.people.add(nxt)
            candidate = depth + 1
            if candidate < best_depth.get(nxt, 10**9):
                best_depth[nxt] = candidate
                queue.append((nxt, candidate, False))
            elif nxt not in best_depth:
                best_depth[nxt] = candidate
                queue.append((nxt, candidate, False))
    result.generations = best_depth
    store_traversal()
    return result


def calculate_descendants(document: GedcomDocument, root: str, scope: Scope = False,
                          *, parent_edges: list[ParentEdge] | None = None,
                          max_depth: int | None = None,
                          ) -> StartPersonResult:
    """Use the same first-step sex filter and full continuation as start rules."""
    return _traverse_direction(document, root, "descendants", scope,
        biological_parent_edges(document) if parent_edges is None else parent_edges,
        max_depth=max_depth)


def calculate_start_person(document: GedcomDocument, rules: StartPersonRules) -> StartPersonResult:
    """Evaluate one person's independent ancestor and descendant rule set."""
    all_edges = biological_parent_edges(document)
    combined = StartPersonResult(rules.person_xref, descendant_scope=rules.descendants,
                                 hide_siblings=rules.hide_siblings,
                                 descendant_depth=rules.descendant_depth)
    for direction, scope in (("ancestors", rules.ancestors),
                             ("descendants", rules.descendants)):
        # Even a "none" scope must validate the start xref. The traversal
        # returns the valid root at generation zero, or a missing/excluded
        # reference without adding it to the calculated graph.
        max_depth = rules.ancestor_depth if direction == "ancestors" else rules.descendant_depth
        part = _traverse_direction(document, rules.person_xref, direction, scope,
                                   all_edges, max_depth=max_depth)
        combined.people.update(part.people)
        combined.edges.update(part.edges)
        combined.traversals.update(part.traversals)
        for person, depth in part.generations.items():
            combined.generations[person] = min(combined.generations.get(person, depth), depth)
        combined.missing_references.extend(part.missing_references)
        combined.excluded_references.extend(part.excluded_references)
    # Both directions validate the same start ID; report it only once.
    combined.missing_references = sorted(set(combined.missing_references))
    combined.excluded_references = sorted(set(combined.excluded_references))
    return combined


def calculate_multiple_start_persons(document: GedcomDocument,
                                     rule_sets: list[StartPersonRules]) -> CalculationResult:
    """Calculate independently, then merge additively and order-independently."""
    per_start: dict[str, StartPersonResult] = {}
    for rules in rule_sets:
        # Duplicate start-person declarations are invalid rather than order-dependent.
        if rules.person_xref in per_start:
            raise ValueError(tr('Startperson doppelt angegeben: {0}', f'{rules.person_xref}'))
        per_start[rules.person_xref] = calculate_start_person(document, rules)
    people: set[str] = set()
    edges: set[ParentEdge] = set()
    for result in per_start.values():
        people.update(result.people)
        edges.update(result.edges)
    return CalculationResult(per_start, people, edges)
