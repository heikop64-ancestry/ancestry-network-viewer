"""Connection-only ancestral side lines between selected start persons."""
from __future__ import annotations
from i18n import tr

from collections import defaultdict, deque
from dataclasses import dataclass, field

from gedcom.model import GedcomDocument
from .relationships import ParentEdge, TraversalResult, biological_ancestors
from .start_rules import CalculationResult


@dataclass(frozen=True)
class SideLineSettings:
    generation_boundary: int | str = -3

    def __post_init__(self):
        if self.generation_boundary not in {*range(-1, -16, -1), "all"}:
            raise ValueError(tr("Grenze 2 muss -1 bis -15 oder 'all' sein"))


@dataclass(frozen=True, order=True)
class SideLineProvenance:
    start_xref: str
    connected_start_xref: str
    branchpoint_xref: str
    common_ancestor_xref: str
    branchpoint_generation: int


@dataclass
class SideLineResult:
    people: set[str] = field(default_factory=set)
    edges: set[ParentEdge] = field(default_factory=set)
    provenance: set[SideLineProvenance] = field(default_factory=set)
    per_start_people: dict[str, set[str]] = field(default_factory=lambda: defaultdict(set))
    per_start_edges: dict[str, set[ParentEdge]] = field(default_factory=lambda: defaultdict(set))
    # Signed generation hints for every person on each visible side-line path.
    # The layout uses these to keep side-line-only people on their genealogical
    # rows instead of inferring their level from unrelated branches.
    per_start_generations: dict[str, dict[str, int]] = field(
        default_factory=lambda: defaultdict(dict)
    )


def _corridor(traversal: TraversalResult, target: str,
              max_depth: int | None = None) -> set[ParentEdge]:
    """Edges on root-to-target paths, optionally bounded by path depth."""
    if target not in traversal.generations:
        return set()
    if max_depth is not None:
        if max_depth < 0:
            return set()
        forward: dict[str, list[tuple[str, ParentEdge]]] = defaultdict(list)
        reverse: dict[str, list[tuple[str, ParentEdge]]] = defaultdict(list)
        for edge in traversal.edges:
            if traversal.direction == "ancestors":
                source, destination = edge.child_xref, edge.parent_xref
            else:
                source, destination = edge.parent_xref, edge.child_xref
            forward[source].append((destination, edge))
            reverse[destination].append((source, edge))

        def distances(seeds, adjacency):
            result = {seed: 0 for seed in seeds}
            queue = deque(sorted(result))
            while queue:
                current = queue.popleft()
                depth = result[current]
                if depth >= max_depth:
                    continue
                for neighbor, _edge in adjacency.get(current, ()):
                    if neighbor not in result:
                        result[neighbor] = depth + 1
                        queue.append(neighbor)
            return result

        from_root = distances(traversal.start_xrefs, forward)
        to_target = distances((target,), reverse)
        return {
            edge
            for source, outgoing in forward.items()
            for destination, edge in outgoing
            if source in from_root and destination in to_target
            and from_root[source] + 1 + to_target[destination] <= max_depth
        }

    # In ancestor traversals edges are directed child -> parent. Walk backward
    # from target to collect every reachable child that can lead to it.
    incoming: dict[str, list[ParentEdge]] = defaultdict(list)
    for edge in traversal.edges:
        incoming[edge.parent_xref].append(edge)
    toward = {target}
    queue = deque([target])
    result: set[ParentEdge] = set()
    roots = set(traversal.start_xrefs)
    while queue:
        current = queue.popleft()
        for edge in incoming.get(current, ()):
            child = edge.child_xref
            result.add(edge)
            if child not in toward and child not in roots:
                toward.add(child)
                queue.append(child)
            elif child in roots:
                toward.add(child)
    return result


def calculate_side_lines(document: GedcomDocument, calculation: CalculationResult,
                         enabled_starts: set[str] | None = None,
                         settings: SideLineSettings | None = None) -> SideLineResult:
    """Include only ancestor routes that connect enabled starts.

    Boundary 2 limits the complete connection path from each start to its
    common-ancestor connector. The full biological ancestor graph is searched
    independently of ordinary per-start inclusion rules.
    """
    settings = settings or SideLineSettings()
    starts = sorted(calculation.start_results)
    enabled = set(starts) if enabled_starts is None else set(starts) & set(enabled_starts)
    if len(starts) < 2 or not enabled:
        return SideLineResult()
    full = {xref: biological_ancestors(document, [xref]) for xref in starts}
    result = SideLineResult()

    def add_generation(start: str, person: str, generation: int) -> None:
        current = result.per_start_generations[start].get(person)
        # Traversals retain the shortest path depth. If pedigree collapse
        # reaches the same person more than once, use the closest occurrence,
        # consistent with the ordinary start-person generation metadata.
        if current is None or generation > current:
            result.per_start_generations[start][person] = generation

    for first in sorted(enabled):
        first_graph = full[first]
        first_depths = first_graph.path_depth_bounds()
        for second in starts:
            if second == first:
                continue
            second_graph = full[second]
            common = set(first_graph.person_xrefs) & set(second_graph.person_xrefs)
            common.discard(first)
            common.discard(second)
            if not common:
                continue
            for branchpoint, (shortest, _longest) in first_depths.items():
                if shortest <= 0:
                    continue
                if settings.generation_boundary != "all" and shortest > abs(settings.generation_boundary):
                    continue
                # A connector must be an ancestor of the branchpoint and of
                # the other selected start. Restrict to that branchpoint's
                # ancestor graph so unrelated common ancestors are excluded.
                branch_graph = biological_ancestors(document, [branchpoint])
                connectors = common & branch_graph.person_xrefs
                for connector in sorted(connectors):
                    max_depth = (None if settings.generation_boundary == "all"
                                 else abs(settings.generation_boundary))
                    branch_to_connector = branch_graph.generations[connector]
                    if (max_depth is not None
                            and (shortest + branch_to_connector > max_depth
                                 or second_graph.generations[connector] > max_depth)):
                        continue
                    first_corridor = _corridor(
                        first_graph, branchpoint,
                        None if max_depth is None else
                        max_depth - branch_to_connector,
                    )
                    branch_corridor = _corridor(
                        branch_graph, connector,
                        None if max_depth is None else max_depth - shortest,
                    )
                    second_corridor = _corridor(second_graph, connector, max_depth)
                    pair_edges = first_corridor | branch_corridor | second_corridor
                    result.edges.update(pair_edges)
                    result.people.update(edge.parent_xref for edge in result.edges)
                    result.people.update(edge.child_xref for edge in result.edges)
                    result.people.update((first, second, branchpoint, connector))
                    pair_people = {first, second, branchpoint, connector}
                    pair_people.update(edge.parent_xref for edge in pair_edges)
                    pair_people.update(edge.child_xref for edge in pair_edges)
                    for start in (first, second):
                        result.per_start_edges[start].update(pair_edges)
                        result.per_start_people[start].update(pair_people)
                    first_people = {first, branchpoint}
                    second_people = {second, connector}
                    for edge in first_corridor:
                        first_people.update((edge.parent_xref, edge.child_xref))
                    for edge in branch_corridor:
                        first_people.update((edge.parent_xref, edge.child_xref))
                    for edge in second_corridor:
                        second_people.update((edge.parent_xref, edge.child_xref))
                    for person in first_people:
                        if person in first_graph.generations:
                            add_generation(first, person,
                                           -first_graph.generations[person])
                    for person in first_people - set(first_graph.generations):
                        if person in branch_graph.generations:
                            add_generation(
                                first, person,
                                -(shortest + branch_graph.generations[person]),
                            )
                    for person in second_people:
                        if person in second_graph.generations:
                            add_generation(second, person,
                                           -second_graph.generations[person])
                    result.provenance.add(SideLineProvenance(
                        first, second, branchpoint, connector, -shortest
                    ))
    return result
