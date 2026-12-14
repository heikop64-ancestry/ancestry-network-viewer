"""Biological ancestor/descendant graph calculations for GEDCOM data.

The engine stores the reachable relationship graph rather than eagerly
expanding every possible path. This is important for pedigree collapse: a
moderate number of people can imply an enormous number of distinct paths.
All relationship edges and their family provenance are retained; individual
paths can be enumerated lazily when a caller actually needs them.
"""
from __future__ import annotations
from i18n import tr

from collections import defaultdict, deque
from dataclasses import dataclass, field
from typing import Iterable, Iterator, Literal

from gedcom.model import GedcomDocument
from .exclusions import excluded_person_xrefs

Direction = Literal["ancestors", "descendants"]


@dataclass(frozen=True, order=True)
class ParentEdge:
    parent_xref: str
    child_xref: str
    family_xref: str
    parent_role: str  # "father" or "mother"


@dataclass(frozen=True)
class GenealogyPath:
    """One distinct, cycle-free path. Xrefs are ordered from root to endpoint."""
    root_xref: str
    endpoint_xref: str
    person_xrefs: tuple[str, ...]
    family_xrefs: tuple[str, ...]

    @property
    def generations(self) -> int:
        return len(self.person_xrefs) - 1


@dataclass
class TraversalResult:
    direction: Direction
    start_xrefs: tuple[str, ...]
    generations: dict[str, int]
    edges: tuple[ParentEdge, ...]
    cycles: list[tuple[str, ...]] = field(default_factory=list)
    missing_references: list[str] = field(default_factory=list)
    excluded_references: list[str] = field(default_factory=list)

    @property
    def person_xrefs(self) -> set[str]:
        """Unique people reached, including all valid start people."""
        return set(self.generations)

    def iter_paths_to(self, xref: str, max_paths: int | None = None) -> Iterator[GenealogyPath]:
        """Lazily enumerate cycle-free paths to ``xref``.

        ``max_paths`` is an optional caller-controlled safety limit. No limit is
        applied by default, and no path is expanded during the graph traversal.
        """
        if xref not in self.generations:
            return
        adjacency: dict[str, list[tuple[str, str]]] = defaultdict(list)
        for edge in self.edges:
            if self.direction == "ancestors":
                adjacency[edge.child_xref].append((edge.parent_xref, edge.family_xref))
            else:
                adjacency[edge.parent_xref].append((edge.child_xref, edge.family_xref))
        yielded = 0
        for root in self.start_xrefs:
            if root not in self.generations:
                continue
            stack: list[tuple[str, tuple[str, ...], tuple[str, ...]]] = [(root, (root,), ())]
            while stack:
                current, people_path, family_path = stack.pop()
                if current == xref:
                    yield GenealogyPath(root, xref, people_path, family_path)
                    yielded += 1
                    if max_paths is not None and yielded >= max_paths:
                        return
                    continue
                # Reverse for stable traversal order with a LIFO stack.
                for nxt, family_id in reversed(adjacency.get(current, ())):
                    if nxt not in people_path:
                        stack.append((nxt, people_path + (nxt,), family_path + (family_id,)))

    def paths_to(self, xref: str, max_paths: int | None = None) -> list[GenealogyPath]:
        """Convenience wrapper; use ``iter_paths_to`` for large pedigrees."""
        return list(self.iter_paths_to(xref, max_paths=max_paths))

    def path_depth_bounds(self, targets: Iterable[str] | None = None,
                          max_depth: int | None = None) -> dict[str, tuple[int, int]]:
        """Return shortest and longest simple path depths for requested nodes.

        A DAG is handled with linear-time dynamic programming. Cyclic graphs
        fall back to the existing lazy simple-path iterator for requested
        targets so cyclic walks are never mistaken for valid ancestry paths.
        When ``max_depth`` is set, report only paths within that depth.
        """
        if max_depth is not None and max_depth < 0:
            raise ValueError(tr('max_depth darf nicht negativ sein'))
        nodes = set(self.person_xrefs)
        wanted = nodes if targets is None else set(targets) & nodes
        adjacency: dict[str, list[str]] = defaultdict(list)
        indegree = {node: 0 for node in nodes}
        for edge in self.edges:
            if self.direction == "ancestors":
                source, target = edge.child_xref, edge.parent_xref
            else:
                source, target = edge.parent_xref, edge.child_xref
            if source in nodes and target in nodes:
                adjacency[source].append(target)
                indegree[target] += 1

        queue = deque(sorted(node for node, count in indegree.items() if count == 0))
        topological: list[str] = []
        while queue:
            node = queue.popleft()
            topological.append(node)
            for target in adjacency.get(node, ()):
                indegree[target] -= 1
                if indegree[target] == 0:
                    queue.append(target)

        if len(topological) == len(nodes) and max_depth is not None:
            depths: dict[str, set[int]] = {node: set() for node in nodes}
            for start in self.start_xrefs:
                if start in nodes:
                    depths[start].add(0)
            for node in topological:
                for target in adjacency.get(node, ()):
                    depths[target].update(
                        depth + 1 for depth in depths[node] if depth < max_depth
                    )
            return {
                node: (min(depths[node]), max(depths[node]))
                for node in wanted if depths.get(node)
            }

        if len(topological) == len(nodes):
            longest = {node: -1 for node in nodes}
            for start in self.start_xrefs:
                if start in nodes:
                    longest[start] = max(longest[start], 0)
            for node in topological:
                if longest[node] < 0:
                    continue
                for target in adjacency.get(node, ()):
                    longest[target] = max(longest[target], longest[node] + 1)
            return {
                node: (self.generations[node], longest[node])
                for node in wanted
                if node in self.generations and longest.get(node, -1) >= 0
            }

        bounds: dict[str, tuple[int, int]] = {}
        for node in wanted:
            depths = [path.generations for path in self.iter_paths_to(node)
                      if max_depth is None or path.generations <= max_depth]
            if depths:
                bounds[node] = (min(depths), max(depths))
        return bounds


def biological_parent_edges(document: GedcomDocument) -> list[ParentEdge]:
    """Return each documented biological parent-child edge exactly once.

    Father and mother relationship classifications are evaluated independently:
    an adopted relationship to one parent does not suppress a birth relationship
    to the other parent. Family records are authoritative for the connection.
    """
    edges: set[ParentEdge] = set()
    excluded = excluded_person_xrefs(document)
    for family in document.families.values():
        for child_xref in family.child_xrefs:
            rel = family.child_relationships.get(child_xref)
            father_rel = (rel.father_relationship if rel else "birth").strip().lower()
            mother_rel = (rel.mother_relationship if rel else "birth").strip().lower()
            if family.husband_xref and father_rel == "birth":
                if family.husband_xref in document.people and child_xref in document.people and family.husband_xref not in excluded and child_xref not in excluded:
                    edges.add(ParentEdge(family.husband_xref, child_xref, family.xref, "father"))
            if family.wife_xref and mother_rel == "birth":
                if family.wife_xref in document.people and child_xref in document.people and family.wife_xref not in excluded and child_xref not in excluded:
                    edges.add(ParentEdge(family.wife_xref, child_xref, family.xref, "mother"))
    return sorted(edges)


def _find_cycles(adjacency: dict[str, list[tuple[str, str]]], nodes: set[str]) -> list[tuple[str, ...]]:
    """Detect directed back-edges without enumerating all simple paths."""
    color: dict[str, int] = {}  # 0/unseen, 1/active, 2/finished
    stack: list[str] = []
    cycles: set[tuple[str, ...]] = set()

    def visit(node: str) -> None:
        color[node] = 1
        stack.append(node)
        for nxt, _family in adjacency.get(node, ()):
            if nxt not in nodes:
                continue
            state = color.get(nxt, 0)
            if state == 0:
                visit(nxt)
            elif state == 1:
                try:
                    idx = stack.index(nxt)
                    cycles.add(tuple(stack[idx:] + [nxt]))
                except ValueError:
                    pass
        stack.pop()
        color[node] = 2

    for node in sorted(nodes):
        if color.get(node, 0) == 0:
            visit(node)
    return sorted(cycles)


def _traverse(document: GedcomDocument, starts: Iterable[str], direction: Direction) -> TraversalResult:
    start_xrefs = tuple(dict.fromkeys(x.strip() for x in starts if x and x.strip()))
    excluded = excluded_person_xrefs(document)
    excluded_starts = [xref for xref in start_xrefs if xref in excluded]
    missing = [xref for xref in start_xrefs if xref not in document.people]
    valid_starts = tuple(xref for xref in start_xrefs if xref in document.people and xref not in excluded)

    adjacency: dict[str, list[tuple[str, str]]] = defaultdict(list)
    edge_lookup: dict[tuple[str, str, str], ParentEdge] = {}
    all_edges = biological_parent_edges(document)
    for edge in all_edges:
        if direction == "ancestors":
            adjacency[edge.child_xref].append((edge.parent_xref, edge.family_xref))
            edge_lookup[(edge.child_xref, edge.parent_xref, edge.family_xref)] = edge
        else:
            adjacency[edge.parent_xref].append((edge.child_xref, edge.family_xref))
            edge_lookup[(edge.parent_xref, edge.child_xref, edge.family_xref)] = edge
    for values in adjacency.values():
        values.sort()

    generations: dict[str, int] = {}
    reachable_edges: set[ParentEdge] = set()
    reachable_nodes: set[str] = set()
    for root in valid_starts:
        queue = deque([(root, 0)])
        root_seen: set[str] = {root}
        generations[root] = min(generations.get(root, 0), 0)
        reachable_nodes.add(root)
        while queue:
            current, generation = queue.popleft()
            for nxt, family_id in adjacency.get(current, ()):
                # Retain every edge leaving a reachable node, even when the
                # target was already seen by another route.
                edge = edge_lookup.get((current, nxt, family_id))
                if edge is not None:
                    reachable_edges.add(edge)
                reachable_nodes.add(nxt)
                candidate = generation + 1
                generations[nxt] = min(generations.get(nxt, candidate), candidate)
                if nxt not in root_seen:
                    root_seen.add(nxt)
                    queue.append((nxt, candidate))

    edge_tuple = tuple(sorted(reachable_edges))
    cycles = _find_cycles(adjacency, reachable_nodes)
    return TraversalResult(direction, valid_starts, generations, edge_tuple, cycles, missing, excluded_starts)


def biological_ancestors(document: GedcomDocument, start_xrefs: Iterable[str]) -> TraversalResult:
    """Find all biological ancestors; preserve the full reachable graph."""
    return _traverse(document, start_xrefs, "ancestors")


def biological_descendants(document: GedcomDocument, start_xrefs: Iterable[str]) -> TraversalResult:
    """Find all biological descendants; preserve the full reachable graph."""
    return _traverse(document, start_xrefs, "descendants")
