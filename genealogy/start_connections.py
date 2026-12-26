"""Find the union of simple paths between selected people."""
from collections import defaultdict, deque

from .exclusions import excluded_person_xrefs
from .relationships import biological_parent_edges
from .side_lines import SideLineResult


def _biconnected_blocks(neighbors):
    """Split an undirected graph into blocks, including individual bridge edges."""
    discovery = {}
    low = {}
    pending = []
    for root in neighbors:
        if root in discovery:
            continue
        discovery[root] = low[root] = len(discovery)
        stack = [(root, None, iter(neighbors[root]))]
        while stack:
            person, parent, outgoing = stack[-1]
            other = next(outgoing, None)
            if other is None:
                stack.pop()
                if parent is not None:
                    low[parent] = min(low[parent], low[person])
                    if low[person] >= discovery[parent]:
                        block = []
                        while pending:
                            edge = pending.pop()
                            block.append(edge)
                            if edge == (parent, person):
                                break
                        yield block
            elif other not in discovery:
                pending.append((person, other))
                discovery[other] = low[other] = len(discovery)
                stack.append((other, person, iter(neighbors[other])))
            elif other != parent and discovery[other] < discovery[person]:
                pending.append((person, other))
                low[person] = min(low[person], discovery[other])


def _adjacency(pairs):
    neighbors = defaultdict(set)
    for first, second in pairs:
        neighbors[first].add(second)
        neighbors[second].add(first)
    return neighbors


def _connecting_edges(neighbors, terminals):
    # The block/person incidence graph is a forest. Pruning its nonterminal
    # leaves removes every branch that cannot connect two distinct starts.
    # Inside a surviving block any edge can lie on a simple path between
    # its two attachment vertices, so individual paths need not be enumerated.
    blocks = list(_biconnected_blocks(neighbors))
    forest = defaultdict(set)
    for index, block in enumerate(blocks):
        vertices = {pid for edge in block for pid in edge}
        forest[index].update(vertices)
        for pid in vertices:
            forest[pid].add(index)
    leaves = deque(node for node, adjacent in forest.items()
                   if node not in terminals and len(adjacent) <= 1)
    while leaves:
        node = leaves.popleft()
        for other in forest.pop(node):
            forest[other].remove(node)
            if other not in terminals and len(forest[other]) == 1:
                leaves.append(other)
    return (edge for index, block in enumerate(blocks) if index in forest for edge in block)


def _bounded_candidates(neighbors, terminals, budget):
    distances = dict.fromkeys(terminals, 0)
    queue = deque(terminals)
    while queue:
        person = queue.popleft()
        if distances[person] < budget:
            for other in neighbors.get(person, ()):
                if other not in distances:
                    distances[other] = distances[person] + 1
                    queue.append(other)

    # Every edge on a qualifying route has two branches whose combined
    # length is at least the sum of the nearest-start distances.
    relevant = _adjacency(
        (a, b) for a, distance in distances.items() for b in neighbors.get(a, ())
        if a < b and distance + distances.get(b, budget + 1) <= budget
    )
    return _connecting_edges(relevant, terminals)


def _shortest_branch(graph, terminals, start, other_endpoint, forbidden, budget):
    if start in forbidden:
        return None
    queue = deque([(start, 0)])
    previous = {start: None}
    while queue:
        state, depth = queue.popleft()
        person, arrived_from_parent = state
        if person in terminals:
            # A route through another selected person can be split there
            # into shorter routes and contributes the same edges.
            states, edges = [state], []
            while previous[state] is not None:
                state, edge = previous[state]
                states.append(state)
                edges.append(edge)
            return states, edges
        if budget is not None and depth >= budget:
            continue
        for target, ascending, edge in graph[person]:
            if (target[0] != other_endpoint and target not in previous and target not in forbidden
                    and not (arrived_from_parent and ascending)):
                previous[target] = state, edge
                queue.append((target, depth + 1))
    return None


def _route_through_edge(graph, terminals, edge, budget):
    """Find a simple allowed route through this edge, if one exists."""
    kind, first, second = edge
    roots = ((first, False), (second, kind == 'parent'))
    initial = (frozenset(), frozenset())
    pending = [initial]
    visited = {initial}
    while pending:
        restrictions = pending.pop()
        left = _shortest_branch(graph, terminals, roots[0], second, restrictions[0], budget)
        if left is None:
            continue
        remaining = budget - len(left[1]) if budget is not None else None
        right = _shortest_branch(graph, terminals, roots[1], first, restrictions[1], remaining)
        if right is None:
            continue
        # A shortest state path may visit a person in two different states.
        # Exclude one occurrence at a time. If the two branches meet, either
        # branch must avoid that person. In both cases every simple solution
        # survives at least one of the alternatives.
        alternatives = []
        for index, (states, _) in enumerate((left, right)):
            seen = {}
            for state in states:
                person = state[0]
                if person in seen:
                    alternatives = [(index, {seen[person]}), (index, {state})]
                    break
                seen[person] = state
            if alternatives:
                break
        if not alternatives:
            left_people = {person for person, _ in left[0]}
            overlap = next((person for person, _ in right[0] if person in left_people), None)
            if overlap is None:
                return (edge, *left[1], *right[1])
            alternatives = [(index, {(overlap, False), (overlap, True)}) for index in range(2)]
        for index, banned in alternatives:
            updated = list(restrictions)
            updated[index] |= banned
            candidate = tuple(updated)
            if candidate not in visited:
                visited.add(candidate)
                pending.append(candidate)
    return ()


def _valid_connections(parents, partners, candidate_pairs, terminals, budget):
    graph = defaultdict(list)
    candidates = []
    for (parent, child) in sorted(parents):
        if tuple(sorted((parent, child))) in candidate_pairs:
            edge = ('parent', parent, child)
            graph[parent].append(((child, True), False, edge))
            graph[child].append(((parent, False), True, edge))
            candidates.append(edge)
    for first, second in sorted(partners):
        if (first, second) in candidate_pairs:
            edge = ('partner', first, second)
            graph[first].append(((second, False), False, edge))
            graph[second].append(((first, False), False, edge))
            candidates.append(edge)
    valid = set()
    candidates.sort(key=lambda edge: sum(person not in terminals for person in edge[1:]))
    for edge in candidates:
        if edge not in valid:
            valid.update(_route_through_edge(graph, terminals, edge, budget))
    return valid


def calculate_start_connections(document, starts, *, partner_bridges=False, maximum_route_points=1):
    result = SideLineResult(start_connections=True, partner_bridges=partner_bridges,
                            maximum_route_points=maximum_route_points)
    available = document.people.keys() - excluded_person_xrefs(document)
    terminals = set(starts) & available
    if len(terminals) < 2:
        return result
    parents = defaultdict(list)
    for edge in biological_parent_edges(document):
        if edge.parent_xref != edge.child_xref:
            parents[edge.parent_xref, edge.child_xref].append(edge)
    partners = defaultdict(set)
    if partner_bridges:
        for family in document.families.values():
            first, second = family.husband_xref, family.wife_xref
            if first != second and first in available and second in available:
                partners[tuple(sorted((first, second)))].add(family.xref)
    neighbors = _adjacency(parents.keys() | partners.keys())
    possible = (_connecting_edges(neighbors, terminals) if maximum_route_points is None
                else _bounded_candidates(neighbors, terminals, maximum_route_points))
    candidate_pairs = {tuple(sorted(pair)) for pair in possible}
    valid = _valid_connections(parents, partners, candidate_pairs, terminals, maximum_route_points)
    retained = defaultdict(set)
    for kind, first, second in valid:
        if kind == 'parent':
            result.edges.update(parents[first, second])
        else:
            result.bridge_families.update(partners[first, second])
        retained[first].add(second)
        retained[second].add(first)

    visited = set()
    for start in terminals:
        if start in visited or start not in retained:
            continue
        component = {start}
        pending = [start]
        while pending:
            node = pending.pop()
            adjacent = retained[node] - component
            pending.extend(adjacent)
            component.update(adjacent)
        visited.update(component)
        result.people.update(component)
        for pid in terminals & component:
            result.per_start_people[pid] = component
    return result
