"""Exact ancestry path combinations; no shortest-path-only filtering."""
from collections import defaultdict, deque
from graphlib import TopologicalSorter
from heapq import heappop, heappush
from i18n import tr


class AncestralPathFinder:
    """Lazily enumerate valid branch combinations in an ancestry DAG.

    For two starts, branches must be vertex-disjoint below the common ancestor.
    For more starts, subset branches may merge; only a point shared by ALL
    branches makes an upper continuation redundant.
    """

    def __init__(self, parents, starts):
        self.starts = tuple(starts)
        self.parents = {}
        queue = deque(self.starts)
        while queue:
            child = queue.popleft()
            if child in self.parents:
                continue
            self.parents[child] = tuple(sorted(parents.get(child, ())))
            queue.extend(self.parents[child])
        self.order = tuple(TopologicalSorter(self.parents).static_order())
        self.bits = {pid: 1 << number for number, pid in enumerate(self.order)}
        self.children = defaultdict(set)
        for child, values in self.parents.items():
            for parent in values:
                self.children[parent].add(child)

    def _reachable(self, ancestor, blocked=frozenset()):
        reachable = {ancestor}
        stack = [ancestor]
        while stack:
            for child in self.children[stack.pop()]:
                if child not in blocked and child not in reachable:
                    reachable.add(child)
                    stack.append(child)
        return reachable

    def _paths(self, start, ancestor, relevant):
        if start not in relevant:
            return
        stack = [(start,)]
        while stack:
            path = stack.pop()
            if path[-1] == ancestor:
                yield path
            else:
                for parent in reversed(self.parents[path[-1]]):
                    if parent in relevant:
                        stack.append(path + (parent,))

    def combinations(self, ancestor):
        relevant = self._reachable(ancestor)
        if any(start not in relevant for start in self.starts):
            return
        # A younger node mandatory on every start's possible path proves that
        # the candidate is only an upper continuation. Bit sets avoid exploring
        # exponentially many such redundant path combinations.
        mandatory = {ancestor: self.bits[ancestor]}
        for pid in self.order:
            if pid == ancestor or pid not in relevant:
                continue
            values = [mandatory[p] for p in self.parents[pid] if p in relevant]
            shared = values[0]
            for value in values[1:]:
                shared &= value
            mandatory[pid] = shared | self.bits[pid]
        shared = mandatory[self.starts[0]]
        for start in self.starts[1:]:
            shared &= mandatory[start]
        if shared & ~self.bits[ancestor]:
            return
        if len(self.starts) == 2 and disjoint_ancestor_paths(
                self.parents, *self.starts, ancestor) is None:
            return

        def extend(chosen, shared_lower):
            number = len(chosen)
            last = number == len(self.starts) - 1
            allowed = self._reachable(ancestor, shared_lower) if last else relevant
            for path in self._paths(self.starts[number], ancestor, allowed):
                if last:
                    yield chosen + (path,)
                else:
                    lower = frozenset(path[:-1])
                    intersection = shared_lower & lower if number else lower
                    yield from extend(chosen + (path,), intersection)
        yield from extend((), frozenset())

    def best_combinations(self, ancestor, co_parents=()):
        """One exact representative per applicable co-parent group."""
        co_parents=tuple(co_parents)
        if not co_parents:
            best=self.best_combination(ancestor)
            return () if best is None else (best,)
        relevant=self._reachable(ancestor)
        masks={(1<<len(co_parents))-1}
        for start in self.starts:
            available={sum(1<<n for n,p in enumerate(co_parents) if len(path)>1 and path[-2] in self.children[p])
                       for path in self._paths(start,ancestor,relevant)}
            masks={a&b for a in masks for b in available}
        return tuple(best for mask in sorted(masks)
                     if (best:=self.best_combination(ancestor,co_parents,mask)) is not None)

    def best_combination(self, ancestor, co_parents=(), target_mask=None):
        """Exact shortest representative without materializing the path product.

        Every Cartesian neighbour has nondecreasing (sum, maximum, paths) rank.
        The first valid heap entry is therefore the same representative that
        filtering the exhaustive catalogue would choose.
        """
        relevant = self._reachable(ancestor)
        if any(start not in relevant for start in self.starts):
            return None
        mandatory = {ancestor: self.bits[ancestor]}
        for pid in self.order:
            if pid == ancestor or pid not in relevant:
                continue
            values = [mandatory[p] for p in self.parents[pid] if p in relevant]
            shared = values[0]
            for value in values[1:]: shared &= value
            mandatory[pid] = shared | self.bits[pid]
        shared = mandatory[self.starts[0]]
        for start in self.starts[1:]: shared &= mandatory[start]
        if shared & ~self.bits[ancestor]:
            return None
        if len(self.starts) == 2 and disjoint_ancestor_paths(self.parents,*self.starts,ancestor) is None:
            return None
        choices = tuple(tuple(sorted(self._paths(start,ancestor,relevant), key=lambda p:(len(p),p))) for start in self.starts)
        def parent_mask(path):
            return sum(1<<n for n,p in enumerate(co_parents) if len(path)>1 and path[-2] in self.children[p])
        if target_mask is not None:
            choices=tuple(tuple(p for p in paths if parent_mask(p)&target_mask==target_mask) for paths in choices)
            if any(not paths for paths in choices):return None
            mandatory_lower=[]
            for paths in choices:
                mandatory_lower.append(set.intersection(*(set(p[:-1]) for p in paths)))
            if set.intersection(*mandatory_lower):return None
        def entry(indices):
            paths=tuple(choices[n][i] for n,i in enumerate(indices))
            lengths=tuple(len(p)-1 for p in paths)
            return sum(lengths),max(lengths),paths,indices
        first=(0,)*len(self.starts)
        heap=[entry(first)];seen={first}
        while heap:
            _,_,paths,indices=heappop(heap)
            mask=(1<<len(co_parents))-1
            for path in paths:mask &= parent_mask(path)
            if (target_mask is None or mask==target_mask) and not set.intersection(*(set(p[:-1]) for p in paths)):
                return paths
            for n,i in enumerate(indices):
                if i+1<len(choices[n]):
                    following=indices[:n]+(i+1,)+indices[n+1:]
                    if following not in seen:
                        seen.add(following);heappush(heap,entry(following))
        return None


def disjoint_ancestor_paths(parents, first, second, ancestor):
    """Find one pair of paths sharing no person below the common ancestor."""
    children = defaultdict(set)
    for child, values in parents.items():
        for parent in values:
            children[parent].add(child)
    relevant = {ancestor}
    queue = deque([ancestor])
    while queue:
        for child in children[queue.popleft()]:
            if child not in relevant:
                relevant.add(child)
                queue.append(child)
    if first not in relevant or second not in relevant:
        return None
    capacity = defaultdict(dict)
    original = {}
    def add(source, target, amount):
        capacity[source][target] = amount
        capacity[target].setdefault(source, 0)
        original[source, target] = amount
    source, sink = ('source', ''), ('out', ancestor)
    for pid in sorted(relevant):
        add(('in', pid), ('out', pid), 2 if pid == ancestor else 1)
        for parent in parents.get(pid, ()):
            if parent in relevant:
                add(('out', pid), ('in', parent), 2)
    for pid in (first, second):
        add(source, ('in', pid), 1)
    for _ in range(2):
        previous = {source: None}
        queue = deque([source])
        while queue and sink not in previous:
            current = queue.popleft()
            for target, available in capacity[current].items():
                if available and target not in previous:
                    previous[target] = current
                    queue.append(target)
        if sink not in previous:
            return None
        target = sink
        while previous[target] is not None:
            current = previous[target]
            capacity[current][target] -= 1
            capacity[target][current] += 1
            target = current
    paths = []
    for pid in (first, second):
        path = [pid]
        while path[-1] != ancestor:
            current = path[-1]
            parent = next((p for p in parents.get(current, ())
                if original.get((('out', current), ('in', p)), 0)
                > capacity[('out', current)].get(('in', p), 0)), None)
            if parent is None or parent in path:
                raise RuntimeError(tr('Der ermittelte Verbindungsweg ist inkonsistent.'))
            path.append(parent)
        paths.append(tuple(path))
    return tuple(paths)

