"""Pairwise most-recent-common-ancestor calculation with path provenance."""
from __future__ import annotations
from i18n import tr

from collections import defaultdict, deque
from dataclasses import dataclass, field, replace
from itertools import combinations
from typing import Iterable, Iterator, Literal

from gedcom.model import GedcomDocument

from .relationships import (GenealogyPath, ParentEdge, TraversalResult,
                            biological_ancestors, biological_parent_edges)
from .start_rules import CalculationResult

MRCASelectionMode = Literal["all", "youngest"] | int
MRCA_GENERATIONS = range(-1, -16, -1)


@dataclass(frozen=True)
class MRCAPathSelection:
    """One explicitly adopted relationship, with exact paths rather than a depth query."""
    starts: tuple[str, ...]
    ancestors: tuple[str, ...]
    paths: tuple[tuple[str, ...], ...]
    label: str = ''
    context_starts: tuple[str, ...] = ()

    def __post_init__(self):
        if (any(not isinstance(pid, str) or not pid
                for pid in (*self.starts, *self.ancestors, *self.context_starts))
                or len(self.starts) < 2 or len(set(self.starts)) != len(self.starts)
                or not 1 <= len(self.ancestors) <= 2
                or len(set(self.ancestors)) != len(self.ancestors)
                or len(self.paths) != len(self.starts)
                or not isinstance(self.label, str)):
            raise ValueError(tr('Ungültige übernommene MRCA-Verbindung.'))
        for start, path in zip(self.starts, self.paths):
            if (not path or path[0] != start or path[-1] != self.ancestors[0]
                    or any(not isinstance(pid, str) or not pid for pid in path)
                    or len(path) != len(set(path))
                    or set(path[:-1]) & set(self.ancestors)):
                raise ValueError(tr('Ungültiger Personenpfad in der übernommenen MRCA-Verbindung.'))
            if len(self.ancestors) == 2 and len(path) < 2:
                raise ValueError(tr('Ungültiger Personenpfad in der übernommenen MRCA-Verbindung.'))
        if set.intersection(*(set(path[:-1]) for path in self.paths)):
            raise ValueError(tr('Die übernommene Verbindung enthält eine gemeinsame obere Fortsetzung.'))
        if self.context_starts and (len(set(self.context_starts)) != len(self.context_starts)
                                   or not set(self.starts) <= set(self.context_starts)):
            raise ValueError(tr('Die übernommene Verbindung passt nicht zur Startpersonenauswahl.'))

    @classmethod
    def from_connection(cls, entry, context_starts=()):
        return cls(entry.starts, entry.ancestors, entry.paths, entry.label,
                   tuple(sorted(set(context_starts))))

    def to_dict(self):
        return {'starts': list(self.starts), 'ancestors': list(self.ancestors),
                'paths': [list(path) for path in self.paths], 'label': self.label,
                'context_starts': list(self.context_starts)}

    @classmethod
    def from_dict(cls, data):
        if (not isinstance(data, dict)
                or any(not isinstance(data.get(key), list) for key in ('starts', 'ancestors', 'paths'))
                or any(not isinstance(path, list) for path in data['paths'])
                or not isinstance(data.get('context_starts', []), list)):
            raise ValueError(tr('Ungültige übernommene MRCA-Verbindung.'))
        return cls(tuple(data['starts']), tuple(data['ancestors']),
                   tuple(tuple(path) for path in data['paths']), data.get('label', ''),
                   tuple(data.get('context_starts', [])))

    @property
    def depth(self):
        return max(len(path) - 1 for path in self.paths)

    @property
    def generation_limit(self):
        return -self.depth if -self.depth in MRCA_GENERATIONS else 'all'


@dataclass(frozen=True)
class MRCASettings:
    mode: MRCASelectionMode = "all"
    only_common_to_all: bool = False

    independent_paths: bool = False
    maximum_generation: int | str = "all"
    selected_connection: MRCAPathSelection | None = None

    def __post_init__(self):
        if self.mode not in ("all", "youngest") and self.mode not in MRCA_GENERATIONS:
            raise ValueError(tr('Ungültiger MRCA-Auswahlmodus'))
        if self.maximum_generation != "all" and (
                isinstance(self.maximum_generation, bool)
                or not isinstance(self.maximum_generation, int)
                or self.maximum_generation not in MRCA_GENERATIONS):
            raise ValueError(tr('Maximales Gen.-Limit muss Alle oder −1 bis −15 sein'))
        if self.selected_connection is not None and not isinstance(self.selected_connection, MRCAPathSelection):
            raise ValueError(tr('Ungültige übernommene MRCA-Verbindung.'))


@dataclass(frozen=True, order=True)
class MRCAConnection:
    first_start_xref: str
    second_start_xref: str
    ancestor_xref: str
    first_distance: int
    second_distance: int
    distance_score: tuple[int, int]


@dataclass
class MRCAPairResult:
    first_start_xref: str
    second_start_xref: str
    connections: tuple[MRCAConnection, ...] = ()
    people: set[str] = field(default_factory=set)
    edges: set[ParentEdge] = field(default_factory=set)
    first_hit_graphs: dict[str, TraversalResult] = field(default_factory=dict, repr=False)


@dataclass
class MRCAResult:
    pairs: dict[tuple[str, str], MRCAPairResult]
    people: set[str]
    edges: set[ParentEdge]
    per_start_people: dict[str, set[str]] = field(default_factory=lambda: defaultdict(set))
    per_start_edges: dict[str, set[ParentEdge]] = field(default_factory=lambda: defaultdict(set))
    source_traversals: dict[str, TraversalResult] = field(default_factory=dict)
    common_to_all_ancestor_xrefs: set[str] = field(default_factory=set)
    common_to_all_edges: set[ParentEdge] = field(default_factory=set)
    only_common_to_all: bool = False
    maximum_generation: int | str = "all"
    selected_connection: MRCAPathSelection | None = None

    def iter_paths(self, connection: MRCAConnection, start_xref: str,
                   max_paths: int | None = None) -> Iterator[GenealogyPath]:
        """Lazily enumerate all retained paths from one pair member to an MRCA."""
        if start_xref not in (connection.first_start_xref, connection.second_start_xref):
            return iter(())
        traversal = self.source_traversals.get(start_xref)
        pair = self.pairs.get((connection.first_start_xref, connection.second_start_xref))
        if pair:
            clean = pair.first_hit_graphs.get(start_xref)
            if clean and connection.ancestor_xref in clean.generations:
                traversal = clean
        if traversal is None:
            return iter(())
        def paths():
            count = 0
            for path in traversal.iter_paths_to(connection.ancestor_xref):
                if self.maximum_generation != "all" and path.generations > -self.maximum_generation:
                    continue
                yield path
                count += 1
                if max_paths is not None and count >= max_paths:
                    return
        return paths()


def _edges_on_paths_to_any(traversal: TraversalResult, targets: set[str],
                          max_depth: int | None = None) -> set[ParentEdge]:
    """Return the graph corridor from traversal roots to any requested target."""
    targets = targets & set(traversal.generations)
    if not targets:
        return set()
    if max_depth is not None:
        # Track the depth of each occurrence. This excludes long alternative
        # ancestry paths even when the same ancestor also has a short path.
        outgoing = defaultdict(list)
        for edge in traversal.edges:
            outgoing[edge.child_xref].append(edge)
        layers = [set(traversal.start_xrefs)]
        for _ in range(max_depth):
            layers.append({e.parent_xref for child in layers[-1]
                           for e in outgoing[child]})
        wanted = set()
        corridor = set()
        for depth in range(max_depth, -1, -1):
            wanted.update(layers[depth] & targets)
            if depth == 0:
                break
            previous = set()
            for child in layers[depth - 1]:
                for edge in outgoing[child]:
                    if edge.parent_xref in wanted:
                        corridor.add(edge)
                        previous.add(child)
            wanted = previous
        return corridor
    incoming: dict[str, list[ParentEdge]] = defaultdict(list)
    for edge in traversal.edges:
        incoming[edge.parent_xref].append(edge)
    roots = set(traversal.start_xrefs)
    toward = set(targets)
    queue = deque(sorted(targets))
    corridor: set[ParentEdge] = set()
    while queue:
        current = queue.popleft()
        for edge in incoming.get(current, ()):
            corridor.add(edge)
            child = edge.child_xref
            if child not in toward and child not in roots:
                toward.add(child)
                queue.append(child)
            elif child in roots:
                toward.add(child)
    return corridor


def _first_common_hits(graph: TraversalResult, common: set[str]) -> TraversalResult:
    """Keep routes from a start up to and including their first common ancestor."""
    parents = defaultdict(list)
    for edge in graph.edges:
        parents[edge.child_xref].append(edge)
    depths = {root: 0 for root in graph.start_xrefs}
    queue = deque(depths)
    edges = []
    while queue:
        child = queue.popleft()
        if child in common:
            continue
        for edge in parents[child]:
            edges.append(edge)
            parent = edge.parent_xref
            if parent not in depths:
                depths[parent] = depths[child] + 1
                queue.append(parent)
    return replace(graph, generations=depths, edges=tuple(edges))


def _selected_corridor(graph, targets, clean, max_depth=None):
    if clean is None:
        return _edges_on_paths_to_any(graph, targets, max_depth)
    clean_targets = targets.intersection(clean.generations)
    return (_edges_on_paths_to_any(clean, clean_targets, max_depth)
            | _edges_on_paths_to_any(graph, targets - clean_targets, max_depth))


def _pair_candidates(first: str, second: str,
                     first_graph: TraversalResult | None,
                     second_graph: TraversalResult | None,
                     mode: MRCASelectionMode, max_depth=None) -> tuple[MRCAConnection, ...]:
    if first_graph is None or second_graph is None:
        return ()
    common = set(first_graph.person_xrefs) & set(second_graph.person_xrefs)
    candidates = []
    for xref in common:
        first_distance = first_graph.generations[xref]
        second_distance = second_graph.generations[xref]
        if max_depth is not None and max(first_distance, second_distance) > max_depth:
            continue
        score = (first_distance + second_distance,
                 max(first_distance, second_distance))
        candidates.append(MRCAConnection(first, second, xref,
                                         first_distance, second_distance, score))
    candidates.sort(key=lambda item: (item.distance_score, item.ancestor_xref))
    if isinstance(mode, int):
        return tuple(c for c in candidates if -mode in (c.first_distance, c.second_distance))
    if mode == "all" or not candidates:
        return tuple(candidates)
    best_score = min(candidate.distance_score for candidate in candidates)
    return tuple(candidate for candidate in candidates if candidate.distance_score == best_score)


def calculate_mrca(calculation: CalculationResult,
                    settings: MRCASettings | None = None) -> MRCAResult:
    """Calculate common-ancestor paths independently for every unordered pair.

    Reachability and distances come from each start person's own ancestor
    traversal. In ``youngest`` mode only candidates tied at both score levels
    are returned. Paths to selected candidates remain lazily enumerable.
    """
    traversals = {
        xref: result.traversals["ancestors"]
        for xref, result in calculation.start_results.items()
        if "ancestors" in result.traversals
    }
    return calculate_mrca_from_traversals(traversals, settings)


def calculate_mrca_for_starts(document: GedcomDocument, start_xrefs: Iterable[str],
                              settings: MRCASettings | None = None,
                              existing_traversals: dict[str, TraversalResult] | None = None) -> MRCAResult:
    """Compute MRCA connections independently from ordinary start rules.

    Full ancestor traversals are temporary MRCA input. The result retains
    selected pairwise corridors and, when requested, the youngest corridor
    shared by every selected start. Complete traversals from the ordinary
    result may be reused; incomplete direction/sex-filtered traversals are
    never suitable and must not be passed here.
    """
    starts = tuple(dict.fromkeys(xref for xref in start_xrefs if xref))
    if settings is not None and settings.selected_connection is not None:
        return calculate_selected_mrca(document, starts, settings)
    traversals = dict(existing_traversals or {})
    for xref in starts:
        traversals.setdefault(xref, biological_ancestors(document, [xref]))
    return calculate_mrca_from_traversals(traversals, settings)


def calculate_selected_mrca(document, starts, settings):
    """Use one adopted relationship as the MRCA contribution to normal rules."""
    selected = settings.selected_connection
    if selected is None:
        raise ValueError(tr('Keine MRCA-Verbindung übernommen.'))
    if any(pid not in document.people for pid in (
            set(selected.ancestors) | {pid for path in selected.paths for pid in path})):
        raise ValueError(tr('Eine Person der übernommenen MRCA-Verbindung fehlt in der GEDCOM-Datei.'))
    if len(selected.ancestors) == 2 and not any(
            {family.husband_xref, family.wife_xref} == set(selected.ancestors)
            for family in document.families.values()):
        raise ValueError(tr('Das übernommene gemeinsame Elternpaar ist nicht mehr dokumentiert.'))
    return _selected_mrca_result(selected, tuple(starts), biological_parent_edges(document),
                                 settings.only_common_to_all)


def _selected_mrca_result(selected, starts, allowed_edges, common_to_all):
    current = set(starts)
    if (not set(selected.starts) <= current
            or selected.context_starts and set(selected.context_starts) != current
            or common_to_all and set(selected.starts) != current):
        raise ValueError(tr('Die übernommene Verbindung passt nicht zur Startpersonenauswahl.'))
    by_link = {}
    for edge in sorted(allowed_edges):
        by_link.setdefault((edge.parent_xref, edge.child_xref), edge)
    graphs = {}
    all_people, all_edges = set(), set()
    per_start_people, per_start_edges = defaultdict(set), defaultdict(set)
    for start, stored in zip(selected.starts, selected.paths):
        edges, generations = set(), {}
        for root in selected.ancestors:
            path = stored[:-1] + (root,)
            for depth, pid in enumerate(path):
                generations[pid] = depth
            for child, parent in zip(path, path[1:]):
                edge = by_link.get((parent, child))
                if edge is None:
                    raise ValueError(tr('Eine Eltern-Kind-Verbindung des übernommenen Pfads fehlt: {0} → {1}', parent, child))
                edges.add(edge)
        graph = TraversalResult('ancestors', (start,), generations, tuple(sorted(edges)))
        graphs[start] = graph
        per_start_people[start].update(generations)
        per_start_edges[start].update(edges)
        all_people.update(generations)
        all_edges.update(edges)
    pairs = {}
    for first, second in combinations(sorted(selected.starts), 2):
        connections = []
        for root in selected.ancestors:
            a, b = graphs[first].generations[root], graphs[second].generations[root]
            connections.append(MRCAConnection(first, second, root, a, b, (a + b, max(a, b))))
        pairs[first, second] = MRCAPairResult(first, second, tuple(connections),
            graphs[first].person_xrefs | graphs[second].person_xrefs,
            set(graphs[first].edges) | set(graphs[second].edges))
    return MRCAResult(pairs, all_people, all_edges, per_start_people, per_start_edges,
        graphs, set(selected.ancestors), set(all_edges), common_to_all,
        selected.generation_limit, selected)


def calculate_mrca_from_traversals(
    traversals: dict[str, TraversalResult],
    settings: MRCASettings | None = None,
) -> MRCAResult:
    """Build selected pairwise and optional all-start MRCA corridors."""
    settings = settings or MRCASettings()
    if settings.selected_connection is not None:
        return _selected_mrca_result(settings.selected_connection, tuple(traversals),
            {edge for graph in traversals.values() for edge in graph.edges}, settings.only_common_to_all)
    max_depth = None if settings.maximum_generation == "all" else -settings.maximum_generation
    starts = sorted(traversals)
    pair_results: dict[tuple[str, str], MRCAPairResult] = {}
    all_people: set[str] = set()
    all_edges: set[ParentEdge] = set()
    per_start_people: dict[str, set[str]] = defaultdict(set)
    per_start_edges: dict[str, set[ParentEdge]] = defaultdict(set)
    for first, second in combinations(starts, 2):
        first_graph = traversals.get(first)
        second_graph = traversals.get(second)
        connections = _pair_candidates(first, second, first_graph, second_graph, settings.mode, max_depth)
        clean_graphs = {}
        if settings.independent_paths and connections:
            common = first_graph.person_xrefs & second_graph.person_xrefs
            clean_graphs = {first: _first_common_hits(first_graph, common),
                            second: _first_common_hits(second_graph, common)}
            connections = tuple(c for c in connections if any(
                c.ancestor_xref in g.generations and (
                    max_depth is None or g.generations[c.ancestor_xref] <= max_depth)
                for g in clean_graphs.values()))
        pair = MRCAPairResult(first, second, connections)
        pair.first_hit_graphs = clean_graphs
        for connection in connections:
            pair.people.add(connection.ancestor_xref)
        targets = {connection.ancestor_xref for connection in connections}
        for start, graph in ((first, first_graph), (second, second_graph)):
            if graph is None or not targets:
                continue
            clean = clean_graphs.get(start)
            # A clean path beyond the cap cannot replace an eligible regular
            # route. The candidate must still have a clean side within the cap.
            if clean is not None and max_depth is not None:
                clean = replace(clean, generations={p: d for p, d in clean.generations.items()
                                                   if d <= max_depth})
                pair.first_hit_graphs[start] = clean
            path_edges = _selected_corridor(graph, targets, clean, max_depth)
            pair.edges.update(path_edges)
            pair.people.update(edge.child_xref for edge in path_edges)
            pair.people.update(edge.parent_xref for edge in path_edges)
        if connections:
            pair.people.update((first, second))
        pair_results[(first, second)] = pair
        all_people.update(pair.people)
        all_edges.update(pair.edges)
        for start in (first, second):
            per_start_people[start].update(pair.people)
            per_start_edges[start].update(pair.edges)

    pair_candidate_sets = [
        {connection.ancestor_xref for connection in pair.connections}
        for pair in pair_results.values()
    ]
    common_to_all = (set.intersection(*pair_candidate_sets)
                     if pair_candidate_sets else set())
    global_clean = {}
    if settings.only_common_to_all and len(starts) >= 2:
        # For the global option, do not intersect the *selected pairwise
        # MRCA* lists. Those lists can choose different younger ancestors for
        # different pairs and thereby hide an older ancestor shared by every
        # selected start person. Search each complete ancestor traversal first.
        ancestor_sets = [
            set(traversals[start].generations)
            for start in starts if start in traversals
        ]
        global_common = (set.intersection(*ancestor_sets)
                         if len(ancestor_sets) == len(starts) and ancestor_sets
                         else set())
        if settings.independent_paths:
            global_clean = {s: _first_common_hits(traversals[s], global_common) for s in starts}
            global_common = {x for x in global_common if any(
                x in graph.generations and (max_depth is None or graph.generations[x] <= max_depth)
                for graph in global_clean.values())}
            if max_depth is not None:
                global_clean = {s: replace(g, generations={p: d for p, d in g.generations.items()
                                                          if d <= max_depth})
                                for s, g in global_clean.items()}
        if max_depth is not None:
            global_common = {x for x in global_common
                             if all(traversals[s].generations[x] <= max_depth for s in starts)}
        if settings.mode == "youngest" and global_common:
            def global_score(xref: str) -> tuple[int, int]:
                distances = [traversals[start].generations[xref]
                             for start in starts]
                return sum(distances), max(distances)

            best_score = min(global_score(xref) for xref in global_common)
            common_to_all = {
                xref for xref in global_common
                if global_score(xref) == best_score
            }
        elif isinstance(settings.mode, int):
            common_to_all = {xref for xref in global_common
                             if any(traversals[s].generations[xref] == -settings.mode for s in starts)}
        else:
            common_to_all = global_common
    common_edges: set[ParentEdge] = set()
    if common_to_all:
        for start_xref in starts:
            graph = traversals.get(start_xref)
            if graph is None:
                continue
            if settings.independent_paths and not settings.only_common_to_all:
                # The selected pair corridors already contain all displayed paths.
                # Rebuilding from unrestricted traversals would reintroduce detours.
                continue
            start_edges = _selected_corridor(graph, common_to_all, global_clean.get(start_xref), max_depth)
            common_edges.update(start_edges)
            # Add the global route even when it was not among this pair's
            # independently selected youngest connections. Pairwise routes
            # remain in the result; the adapter can style their unique parts
            # green-blue and give this common route red priority.
            per_start_edges[start_xref].update(start_edges)
            per_start_people[start_xref].update(
                person for edge in start_edges
                for person in (edge.child_xref, edge.parent_xref)
            )
            all_edges.update(start_edges)
            all_people.update(per_start_people[start_xref])

    return MRCAResult(pair_results, all_people, all_edges,
                      per_start_people, per_start_edges, traversals,
                      common_to_all, common_edges, settings.only_common_to_all,
                      settings.maximum_generation)
