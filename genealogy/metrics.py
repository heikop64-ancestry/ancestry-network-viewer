"""Graph metrics for genealogy traversal results."""
from __future__ import annotations
from i18n import tr
from collections import defaultdict, deque
from dataclasses import dataclass
from .relationships import TraversalResult


@dataclass(frozen=True)
class GraphMetrics:
    shortest_distance_max: int
    longest_path_max: int
    total_distinct_paths_to_all_people: int
    max_paths_to_one_person: int
    max_path_person_xrefs: tuple[str, ...]
    topological_order_count: int


def calculate_graph_metrics(result: TraversalResult) -> GraphMetrics:
    """Calculate path-depth and path-count metrics for an acyclic result graph.

    ``generations`` stores the shortest distance from any start person. This
    function separately computes the longest path in the DAG and the number of
    distinct directed paths from all start people to each node.
    """
    nodes = set(result.person_xrefs)
    adjacency: dict[str, list[str]] = defaultdict(list)
    indegree = {node: 0 for node in nodes}
    for edge in result.edges:
        if result.direction == "ancestors":
            source, target = edge.child_xref, edge.parent_xref
        else:
            source, target = edge.parent_xref, edge.child_xref
        if source in nodes and target in nodes:
            adjacency[source].append(target)
            indegree[target] += 1

    queue = deque(sorted(node for node, degree in indegree.items() if degree == 0))
    topo: list[str] = []
    while queue:
        node = queue.popleft()
        topo.append(node)
        for target in adjacency.get(node, ()):
            indegree[target] -= 1
            if indegree[target] == 0:
                queue.append(target)

    if len(topo) != len(nodes):
        raise ValueError(tr('Graph enthält einen Zyklus; DAG-Pfadmetriken nicht berechenbar'))

    longest = {node: -1 for node in nodes}
    path_counts = {node: 0 for node in nodes}
    for start in result.start_xrefs:
        if start in nodes:
            longest[start] = 0
            path_counts[start] += 1

    for node in topo:
        if longest[node] < 0:
            continue
        for target in adjacency.get(node, ()):
            longest[target] = max(longest[target], longest[node] + 1)
            path_counts[target] += path_counts[node]

    longest_max = max(longest.values(), default=0)
    max_nodes = tuple(sorted(node for node, depth in longest.items() if depth == longest_max))
    return GraphMetrics(
        shortest_distance_max=max(result.generations.values(), default=0),
        longest_path_max=longest_max,
        total_distinct_paths_to_all_people=sum(path_counts.values()),
        max_paths_to_one_person=max(path_counts.values(), default=0),
        max_path_person_xrefs=tuple(sorted(node for node, count in path_counts.items()
                                           if count == max(path_counts.values(), default=0))),
        topological_order_count=len(topo),
    )
