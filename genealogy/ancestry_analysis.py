"""Read-only ancestry statistics and focused consanguinity analysis.

Counts use dynamic programming, never an expansion of the binary pedigree.
Circle discovery uses two units of vertex-capacitated flow: displayed partner
paths may meet only at the selected common ancestor. One representative per
common-ancestor group is retained; all possible path combinations are not listed.
"""
from __future__ import annotations

from collections import Counter, defaultdict, deque
from dataclasses import dataclass, replace
from graphlib import TopologicalSorter, CycleError

from i18n import tr
from .relationships import biological_parent_edges
from .layout_adapter import _birth_year_for_layout
from .ancestor_connections import disjoint_ancestor_paths
from .pedigree_relatedness import PedigreeRelatedness, pedigree_pair_relatedness


@dataclass(frozen=True)
class GenerationStatistics:
    depth: int
    possible: int
    known: int
    unique: int


@dataclass(frozen=True)
class RepeatedAncestor:
    person: str
    positions: tuple[tuple[int, int], ...]

    @property
    def total(self):
        return sum(count for depth, count in self.positions)


@dataclass(frozen=True)
class RelatedPartnership:
    first: str
    second: str
    families: tuple[str, ...]
    distances: tuple[int, int]
    common_count: int
    relatedness: PedigreeRelatedness | None = None


@dataclass(frozen=True)
class AncestrySummary:
    start: str
    limit: int | None
    generations: tuple[GenerationStatistics, ...]
    repeated: tuple[RepeatedAncestor, ...]
    partnerships: tuple[RelatedPartnership, ...]
    people: tuple[str, ...]
    unusual_parent_count: bool = False


@dataclass(frozen=True)
class AncestryCircle:
    pair: tuple[str, str]
    ancestors: tuple[str, ...]
    paths: tuple[tuple[str, ...], tuple[str, ...]]


@dataclass(frozen=True)
class MarriageLoopDetails:
    circles: tuple[AncestryCircle, ...]
    relatedness: dict[tuple[str, str], PedigreeRelatedness | None]


@dataclass(frozen=True)
class AncestorPaths:
    ancestor: str
    paths: tuple[tuple[str, ...], ...]
    truncated: bool


def parent_graph(doc):
    parents = defaultdict(set)
    for edge in biological_parent_edges(doc):
        parents[edge.child_xref].add(edge.parent_xref)
    return {child: tuple(sorted(values)) for child, values in parents.items()}


def ancestry_scope(parents, starts, limit):
    depths = {pid: 0 for pid in starts}
    queue = deque(sorted(depths))
    graph = {}
    while queue:
        child = queue.popleft()
        values = parents.get(child, ()) if limit is None or depths[child] < limit else ()
        graph[child] = values
        for parent in values:
            if parent not in depths:
                depths[parent] = depths[child] + 1
                queue.append(parent)
    try:
        tuple(TopologicalSorter(graph).static_order())
    except CycleError as exc:
        raise ValueError(tr('Die untersuchte Abstammung enthält einen Zyklus. Bitte die GEDCOM-Elternverbindungen prüfen.')) from exc
    return graph, depths


def _depths(parents, start):
    depths = {start: 0}
    queue = deque([start])
    while queue:
        child = queue.popleft()
        for parent in parents.get(child, ()):
            if parent not in depths:
                depths[parent] = depths[child] + 1
                queue.append(parent)
    return depths


def _pair_graph(parents, graph, start, pair, limit):
    if start in pair:
        return ancestry_scope(parents, pair, limit)[0]
    return graph


def analyze_ancestry(doc, start, limit=None):
    if start not in doc.people:
        raise ValueError(tr('Startperson fehlt in der GEDCOM-Datei.'))
    parents = parent_graph(doc)
    graph, depths = ancestry_scope(parents, (start,), limit)
    counts = Counter({start: 1})
    positions = defaultdict(list)
    rows = []
    depth = 0
    while (bool(counts) if limit is None else depth <= limit):
        if depth:
            rows.append(GenerationStatistics(depth, 2 ** depth, sum(counts.values()), len(counts)))
            for person, count in counts.items():
                positions[person].append((depth, count))
        following = Counter()
        for child, count in counts.items():
            for parent in graph.get(child, ()):
                following[parent] += count
        counts = following
        depth += 1
    repeated = tuple(sorted((RepeatedAncestor(pid, tuple(values))
        for pid, values in positions.items() if sum(count for _, count in values) > 1),
        key=lambda item: (-item.total, item.person)))
    families = defaultdict(list)
    for family in doc.families.values():
        first, second = family.husband_xref, family.wife_xref
        if first and second and first != second and first in doc.people and second in doc.people:
            pair = tuple(sorted((first, second)))
            if set(pair) <= set(depths) or start in pair:
                families[pair].append(family.xref)
    cache = {}
    related = []
    for pair, family_ids in sorted(families.items()):
        scoped = _pair_graph(parents, graph, start, pair, limit)
        distances = []
        for pid in pair:
            key = (pid, pair if start in pair else ())
            if key not in cache:
                cache[key] = _depths(scoped, pid)
            distances.append(cache[key])
        common = set(distances[0]) & set(distances[1])
        if common:
            nearest = min(common, key=lambda pid: (
                distances[0][pid] + distances[1][pid],
                max(distances[0][pid], distances[1][pid]), pid))
            related.append(RelatedPartnership(*pair, tuple(sorted(family_ids)),
                (distances[0][nearest], distances[1][nearest]), len(common)))
    def chronology(partnership):
        years = [_birth_year_for_layout(doc, pid) for pid in (partnership.first, partnership.second)]
        known = [year for year in years if year is not None]
        names = tuple(doc.people[pid].name.casefold() for pid in (partnership.first, partnership.second))
        return (not bool(known), -max(known) if known else 0, names,
                partnership.first, partnership.second)
    related.sort(key=chronology)
    coefficients = pedigree_pair_relatedness(doc, ((pair.first, pair.second) for pair in related))
    partnerships = tuple(replace(pair, relatedness=coefficients[pair.first, pair.second])
                         for pair in related)
    return AncestrySummary(start, limit, tuple(rows), repeated, partnerships,
                           tuple(sorted(depths)), any(len(values) > 2 for values in graph.values()))


def analyze_circles(doc, start, limit, pair):
    pair = tuple(sorted(pair))
    parents = parent_graph(doc)
    graph, _ = ancestry_scope(parents, (start,), limit)
    graph = _pair_graph(parents, graph, start, pair, limit)
    first, second = (_depths(graph, pid) for pid in pair)
    candidates = sorted(set(first) & set(second),
        key=lambda pid: (max(first[pid], second[pid]), first[pid] + second[pid], pid))
    branches = defaultdict(list)
    for ancestor in candidates:
        paths = disjoint_ancestor_paths(graph, *pair, ancestor)
        if paths is not None:
            branches[(paths[0][:-1], paths[1][:-1])].append(ancestor)
    partner_pairs = {frozenset((f.husband_xref, f.wife_xref)) for f in doc.families.values()
                     if f.husband_xref and f.wife_xref}
    circles = []
    for (left, right), values in branches.items():
        pending = sorted(values)
        while pending:
            ancestor = pending.pop(0)
            partner = next((p for p in pending if frozenset((ancestor, p)) in partner_pairs), None)
            roots = (ancestor,) if partner is None else (ancestor, partner)
            if partner is not None:
                pending.remove(partner)
            circles.append(AncestryCircle(pair, roots, (left + (ancestor,), right + (ancestor,))))
    return tuple(circles)


def marriage_loop_details(doc, start, limit, pair):
    circles = analyze_circles(doc, start, limit, pair)
    pairs = (circle.ancestors for circle in circles if len(circle.ancestors) == 2)
    return MarriageLoopDetails(circles, pedigree_pair_relatedness(doc, pairs))


def ancestor_paths(doc, start, limit, ancestor, maximum=100):
    graph, _ = ancestry_scope(parent_graph(doc), (start,), limit)
    children = defaultdict(set)
    for child, values in graph.items():
        for parent in values:
            children[parent].add(child)
    remaining = {ancestor: 0}
    queue = deque([ancestor])
    while queue:
        current = queue.popleft()
        for child in children[current]:
            if child not in remaining:
                remaining[child] = remaining[current] + 1
                queue.append(child)
    paths = []
    stack = [(start,)]
    while stack:
        path = stack.pop()
        if path[-1] == ancestor:
            paths.append(path)
            if len(paths) > maximum:
                return AncestorPaths(ancestor, tuple(paths[:maximum]), True)
        elif limit is None or len(path) - 1 < limit:
            for parent in reversed(graph.get(path[-1], ())):
                if parent in remaining and (limit is None or len(path) + remaining[parent] <= limit):
                    stack.append(path + (parent,))
    return AncestorPaths(ancestor, tuple(paths), False)
