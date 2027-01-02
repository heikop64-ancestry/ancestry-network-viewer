"""Kinship terms from the perspective of a selected person."""
from i18n import tr, language
from collections import defaultdict, deque
from dataclasses import dataclass, replace
from graphlib import CycleError, TopologicalSorter

from .relationships import biological_parent_edges
from .ancestor_connections import AncestralPathFinder


def _connection_letter(number):
    result = ''
    while number >= 0:
        number, remainder = divmod(number, 26)
        result = chr(65 + remainder) + result
        number -= 1
    return result


@dataclass(frozen=True)
class KinshipConnection:
    offset: int
    position: int
    count_at_level: int
    number: int
    ancestors: tuple[str, ...]
    starts: tuple[str, ...] = ()
    paths: tuple[tuple[str, ...], ...] = ()

    @property
    def label(self):
        base = f'MRCA−{self.offset}' if self.offset else 'MRCA'
        suffix = (('-' if not self.offset else '') + _connection_letter(self.position)
                  if self.count_at_level > 1 else '')
        return base + suffix


def select_connection_catalog(catalog, *, complete=False, maximum_degree=None,
                              paths_per_degree=3, maximum_per_level=None):
    """Readable view of a complete catalogue; never modifies search results.

    Keep the shortest valid representative for each ancestor group before
    applying a per-cousin-degree budget. Multi-start views use the greatest
    pairwise cousin degree across the entire selection, not the visible filter.
    """
    if complete:
        return (tuple(catalog) if maximum_per_level is None
                else _limit_connection_levels(catalog, maximum_per_level))
    representatives = {}
    def rank(entry):
        distances = tuple(len(path) - 1 for path in entry.paths)
        return sum(distances), max(distances, default=0), entry.paths, entry.ancestors
    for entry in catalog:
        old = representatives.get(entry.ancestors)
        if old is None or rank(entry) < rank(old):
            representatives[entry.ancestors] = entry
    counts = defaultdict(int)
    accepted = set()
    for entry in sorted(representatives.values(), key=rank):
        degree = 0
        for number, left in enumerate(entry.paths):
            for right in entry.paths[number + 1:]:
                shared = set(left) & set(right)
                meeting = next(pid for pid in left if pid in shared)
                degree = max(degree, max(0, min(left.index(meeting), right.index(meeting)) - 1))
        if maximum_degree is not None and degree > maximum_degree:
            continue
        if paths_per_degree is not None and counts[degree] >= paths_per_degree:
            continue
        counts[degree] += 1
        accepted.add(entry)
    # Preserve stable generation order and give the visible view its own counts.
    levels = defaultdict(list)
    for entry in catalog:
        if entry in accepted:
            levels[entry.offset].append(entry)
    return _limit_connection_levels(
        tuple(entry for entries in levels.values() for entry in entries), maximum_per_level)


def _limit_connection_levels(catalog, maximum):
    """Cap each relative MRCA level, preferring distinct ancestor groups.

    A round of one path per group precedes a second variant of any group.
    Keep the catalogue's original deterministic ordering in the displayed list.
    """
    levels = defaultdict(list)
    for entry in catalog:
        levels[entry.offset].append(entry)
    selected = []
    for entries in levels.values():
        if maximum is not None and len(entries) > maximum:
            groups = defaultdict(list)
            for entry in entries:
                groups[entry.ancestors].append(entry)
            pending = deque(iter(group) for group in groups.values())
            chosen = set()
            while pending and len(chosen) < maximum:
                group = pending.popleft()
                entry = next(group, None)
                if entry is not None:
                    chosen.add(entry.number)
                    pending.append(group)
            entries = [entry for entry in entries if entry.number in chosen]
        for position, entry in enumerate(entries):
            selected.append(replace(entry, position=position, count_at_level=len(entries),
                                    number=len(selected) + 1))
    return tuple(selected)


def german_ur(base, count):
    """Format the German generation prefix for a kinship term."""
    if count == 0:
        return base
    if count == 1:
        return 'Ur' + base[0].lower() + base[1:]
    if count == 2:
        return 'Urur-' + base
    return f'{count}x ur-{base}'


def _term(up, down, sex, *, half_sibling=False, half_cousin=False):
    def word(male, female, neutral):
        return {"M": male, "F": female}.get(sex, neutral)

    if up == down == 1 and half_sibling:
        return tr(word('Halbbruder', 'Halbschwester', 'Halbgeschwister'))

    if language() == 'en':
        if not up or not down:
            depth = up or down
            if depth == 1:
                return word('Father', 'Mother', 'Parent') if up else word('Son', 'Daughter', 'Child')
            base = word('grandfather', 'grandmother', 'grandparent') if up else word('grandson', 'granddaughter', 'grandchild')
            return ('great-' * (depth - 2) + base).capitalize()
        if up == down == 1:
            return word('Brother', 'Sister', 'Sibling')
        if min(up, down) == 1:
            base = word('uncle', 'aunt', 'uncle/aunt') if up > down else word('nephew', 'niece', 'nephew/niece')
            return ('great-' * (abs(up - down) - 1) + base).capitalize()
        degree = min(up, down) - 1
        suffix = 'th' if 10 <= degree % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(degree % 10, 'th')
        term = ('half ' if half_cousin else '') + f'{degree}{suffix} cousin'
        if up != down:
            removed = abs(up - down)
            term += (' once removed' if removed == 1 else ' twice removed' if removed == 2
                     else f' {removed} times removed')
        return term

    if not up or not down:
        depth = up or down
        if depth == 1:
            return (word("Vater", "Mutter", "Elternteil") if up
                    else word("Sohn", "Tochter", "Kind"))
        base = (word("Großvater", "Großmutter", "Großelternteil") if up
                else word("Enkel", "Enkelin", "Enkelkind"))
        return german_ur(base, depth - 2)
    if up == down == 1:
        return word("Bruder", "Schwester", "Geschwister")
    if up != down:
        difference = abs(up - down)
        def prefix(base):
            if difference == 1:
                return 'Halb' + base.lower() if half_cousin else base
            base = 'Groß' + base.lower()
            count = difference - 2
            if half_cousin and count >= 3:
                return german_ur('Halb' + base.lower(), count)
            term = german_ur(base, count)
            return 'Halb' + term[0].lower() + term[1:] if half_cousin else term
        male, female = ('Onkel', 'Tante') if up > down else ('Neffe', 'Nichte')
        term = word(prefix(male), prefix(female), prefix(male) + '/' + prefix(female))
        # German avuncular ordinals are one greater than the corresponding
        # English cousin degree: first cousin once removed = Onkel/Neffe 2.
        degree = min(up, down)
        return term + (f' {degree}. Grades' if degree > 1 else '')
    if half_cousin:
        return f"{word('Halb-Cousin', 'Halb-Cousine', 'Halb-Cousin/Halb-Cousine')} {up - 1}. Grades"
    return f"{word('Cousin', 'Cousine', 'Cousin/Cousine')} {up - 1}. Grades"


def _share_one_of_two_parents(parents, a, b):
    first, second = parents.get(a, ()), parents.get(b, ())
    return len(first) == len(second) == 2 and len(set(first).intersection(second)) == 1


def is_half_cousin_path(parents, left, right, up, down):
    """Classify the two branches at the actual meeting point of these paths."""
    return min(up, down) >= 2 and _share_one_of_two_parents(
        parents, left[up - 1], right[down - 1])


class KinshipIndex:
    def __init__(self, doc):
        self.parents = defaultdict(set)
        for edge in biological_parent_edges(doc):
            self.parents[edge.child_xref].add(edge.parent_xref)
        self.partners = {frozenset((f.husband_xref, f.wife_xref))
                         for f in doc.families.values() if f.husband_xref and f.wife_xref}
        self.partner_people = defaultdict(set)
        for pair in self.partners:
            if len(pair) == 2:
                first, second = pair
                self.partner_people[first].add(second)
                self.partner_people[second].add(first)
        self.other_relations = defaultdict(set)
        for family in doc.families.values():
            for child, rel in family.child_relationships.items():
                for parent, kind in ((family.husband_xref, rel.father_relationship),
                                     (family.wife_xref, rel.mother_relationship)):
                    kind = kind.strip().lower()
                    if not parent or kind in ("", "birth"):
                        continue
                    labels = {'adopted': ('Adoptivelternteil', 'Adoptivkind'),
                              'foster': ('Pflegeelternteil', 'Pflegekind')}.get(kind)
                    self.other_relations[child, parent].add(
                        tr(labels[0]) if labels else tr('Elternteil ({0})', f'{kind}'))
                    self.other_relations[parent, child].add(
                        tr(labels[1]) if labels else tr('Kind ({0})', f'{kind}'))
        sorter = TopologicalSorter(self.parents)
        try:
            sorter.prepare()
        except CycleError:
            pass
        self.order = {}
        while sorter.is_active():
            ready = sorter.get_ready()
            for person in ready:
                self.order[person] = len(self.order)
            sorter.done(*ready)
        self.ancestry = {}
        self.common_groups = {}
        self.independent_groups = {}
        self.connection_roots = {}
        self.connection_history = {}
        self.catalogs = {}
        self.catalog_work = {}

    def _ancestors(self, start):
        if start not in self.ancestry:
            depths = {start: 0}
            children = {}
            queue = deque([start])
            while queue:
                child = queue.popleft()
                for parent in sorted(self.parents.get(child, ())):
                    if parent not in depths:
                        depths[parent] = depths[child] + 1
                        children[parent] = child
                        queue.append(parent)
            self.ancestry[start] = depths, children
        return self.ancestry[start]

    def nearest(self, a, b):
        return self.nearest_all((a, b))

    def common_all(self, starts):
        """Use complete ancestry sets, never just previously selected pairwise MRCAs."""
        starts = tuple(sorted(set(starts)))
        if len(starts) < 2 or any(pid in self.parents and pid not in self.order for pid in starts):
            return frozenset()
        if starts not in self.common_groups:
            sets = [set(self._ancestors(pid)[0]) for pid in starts]
            self.common_groups[starts] = frozenset(set.intersection(*sets))
        return self.common_groups[starts]

    def nearest_all(self, starts):
        starts = tuple(dict.fromkeys(starts))
        common = self.common_all(starts)
        if not common:
            return ()
        # Same distance ordering as the "youngest" MRCA selection.
        depths = [self._ancestors(pid)[0] for pid in starts]
        def score(pid):
            distances = [depth[pid] for depth in depths]
            return sum(distances), max(distances)
        best = min(map(score, common))
        return tuple(sorted(pid for pid in common if score(pid) == best))

    def path(self, start, ancestor):
        _, children = self._ancestors(start)
        branch = [ancestor]
        while branch[-1] != start:
            branch.append(children[branch[-1]])
        return branch[::-1]

    def generation_ancestors(self, a, b, offset=0):
        return self.generation_ancestors_all((a, b), offset)

    def generation_ancestors_all(self, starts, offset=0):
        """Select a layer relative to the nearest common ancestor's greater distance."""
        starts = tuple(dict.fromkeys(starts))
        nearest = self.nearest_all(starts)
        if offset == 0 or not nearest:
            return nearest
        depths = [self._ancestors(pid)[0] for pid in starts]
        baseline = max(depth[nearest[0]] for depth in depths)
        return tuple(sorted(pid for pid in self.common_all(starts)
                            if max(depth[pid] for depth in depths) == baseline + offset))

    def maximum_generation_offset(self, a, b):
        return self.maximum_generation_offset_all((a, b))

    def maximum_generation_offset_all(self, starts):
        starts = tuple(dict.fromkeys(starts))
        nearest = self.nearest_all(starts)
        if not nearest:
            return 0
        depths = [self._ancestors(pid)[0] for pid in starts]
        baseline = max(depth[nearest[0]] for depth in depths)
        furthest = max(max(depth[p] for depth in depths) for p in self.common_all(starts))
        return furthest - baseline

    def ancestor_groups(self, starts, candidates):
        """Group documented co-parents only if all displayed ancestral branches agree."""
        starts = tuple(starts)
        branches = defaultdict(list)
        for ancestor in candidates:
            paths = tuple(tuple(self.path(start, ancestor)[:-1]) for start in starts)
            branches[paths].append(ancestor)
        for ancestors in branches.values():
            pending = list(ancestors)
            while pending:
                ancestor = pending.pop(0)
                partner = next((p for p in pending
                                if frozenset((ancestor, p)) in self.partners), None)
                if partner is None:
                    yield (ancestor,)
                else:
                    pending.remove(partner)
                    yield (ancestor, partner)

    def connection_root(self, starts, ancestor):
        """Stop the displayed branches at their first shared GEDCOM person.

        A selected older ancestor can be a continuation of an already joined
        path. Its extra parent steps do not create a new relationship. Inspect
        the actual displayed paths, not all common ancestors of the two people:
        a different, genuinely separate older branch must remain available.
        """
        starts = tuple(sorted(set(starts)))
        key = starts, ancestor
        if key not in self.connection_roots:
            paths = [self.path(start, ancestor) for start in starts]
            shared = set.intersection(*(set(path) for path in paths))
            self.connection_roots[key] = next(pid for pid in paths[0] if pid in shared)
        return self.connection_roots[key]

    def connection_groups(self, starts, candidates):
        """Trim common upper continuations, deduplicate, then group co-parents."""
        starts = tuple(dict.fromkeys(starts))
        roots = {self.connection_root(starts, ancestor) for ancestor in candidates}
        common = self.common_all(starts)
        # Keep a documented common parent couple together even when the older
        # layer was reached through just one of them. Both must have identical
        # lower branches for every start; unrelated partner context is excluded.
        for root in tuple(roots):
            branches = tuple(tuple(self.path(start, root)[:-1]) for start in starts)
            for partner in self.partner_people.get(root, frozenset()) & common:
                if branches == tuple(tuple(self.path(start, partner)[:-1]) for start in starts):
                    roots.add(partner)
        return tuple(self.ancestor_groups(starts, sorted(roots)))

    def generation_connection_groups(self, starts, offset=0):
        """Show only connections first encountered at this layer.

        Replaying layers, rather than tracking UI clicks, makes forward/backward
        navigation, direct jumps and checkbox changes deterministic. Hidden
        equivalent connections count as encountered too. A nonempty layer with
        only shared upper continuations keeps the last layer that added paths;
        a genuinely empty ancestor layer retains its explicit empty result.
        """
        starts = tuple(sorted(set(starts)))
        history = self.connection_history.setdefault(starts, {
            'layers': [], 'fresh_layers': [], 'seen': set(), 'last': (),
        })
        while len(history['layers']) <= offset:
            candidates = self.generation_ancestors_all(starts, len(history['layers']))
            groups = self.connection_groups(starts, candidates)
            fresh = []
            for group in groups:
                # Identity includes the complete lower paths and GEDCOM IDs,
                # not just equal relationship degrees or displayed names.
                key = (tuple(sorted(group)), tuple(
                    tuple(self.path(start, group[0])[:-1]) for start in starts))
                if key not in history['seen']:
                    fresh.append(group)
                history['seen'].add(key)
            if fresh:
                history['last'] = tuple(fresh)
            history['fresh_layers'].append(tuple(fresh))
            history['layers'].append(history['last'] if candidates else ())
        return history['layers'][offset]

    def connection_catalog(self, starts, *, representatives_only=False):
        """All distinct valid path combinations, grouped only for common parents.

        Pairwise paths share no person below the common ancestor. With several
        starts, subsets may merge earlier; only an intersection of ALL lower
        branches would make the candidate an upper continuation.
        """
        starts = tuple(sorted(set(starts)))
        cache_key = (starts, 'representatives') if representatives_only else starts
        if cache_key in self.catalogs:
            return self.catalogs[cache_key]
        nearest = self.nearest_all(starts)
        if not nearest:
            self.catalogs[cache_key] = ()
            return ()
        baseline = max(self._ancestors(pid)[0][nearest[0]] for pid in starts)
        finder = AncestralPathFinder(self.parents, starts)
        branches = defaultdict(set)
        common = self.common_all(starts)
        for ancestor in sorted(common):
            co_parents = sorted(self.partner_people.get(ancestor, frozenset()) & common)
            combinations = (finder.best_combinations(ancestor,co_parents) if representatives_only
                            else finder.combinations(ancestor))
            for paths in combinations:
                branches[tuple(path[:-1] for path in paths)].add(ancestor)
        rows = []
        for lower, ancestors in branches.items():
            pending = sorted(ancestors)
            while pending:
                root = pending.pop(0)
                partner = next((p for p in pending if frozenset((root, p)) in self.partners), None)
                roots = (root,) if partner is None else (root, partner)
                if partner is not None:
                    pending.remove(partner)
                paths = tuple(branch + (root,) for branch in lower)
                distances = tuple(len(path) - 1 for path in paths)
                offset = max(0, max(distances) - baseline)
                rows.append((offset, sum(distances), max(distances), roots, paths))
        rows.sort()
        levels = defaultdict(list)
        for offset, _sum, _max, roots, paths in rows:
            levels[offset].append((roots, paths))
        entries = []
        for offset, groups in sorted(levels.items()):
            for position, (roots, paths) in enumerate(groups):
                entries.append(KinshipConnection(offset, position, len(groups),
                    len(entries) + 1, roots, starts, paths))
        self.catalogs[cache_key] = tuple(entries)
        return self.catalogs[cache_key]

    def estimate_catalog_work(self, starts, ceiling=1001):
        """Saturated path-product bound for deciding when to use a subprocess."""
        starts = tuple(sorted(set(starts)))
        cache_key = starts, ceiling
        if cache_key not in self.catalog_work:
            common = self.common_all(starts)
            totals = []
            for start in starts:
                counts = defaultdict(int, {start: 1})
                reachable = self._ancestors(start)[0]
                for child in sorted(reachable, key=lambda pid: self.order.get(pid, -1), reverse=True):
                    for parent in self.parents.get(child, ()):
                        counts[parent] = min(ceiling, counts[parent] + counts[child])
                totals.append(counts)
            estimate = 0
            for ancestor in common:
                count = 1
                for counts in totals:
                    count = min(ceiling, count * counts[ancestor])
                estimate = min(ceiling, estimate + count)
                if estimate >= ceiling:
                    break
            self.catalog_work[cache_key] = estimate
        return self.catalog_work[cache_key]

    def path_for_connection(self, start, connection):
        if connection.paths:
            return connection.paths[connection.starts.index(start)]
        return tuple(self.path(start, connection.ancestors[0]))

    def paths_for_connections(self, first, second, connections):
        for connection in connections:
            left = self.path_for_connection(first, connection)[:-1]
            right = tuple(reversed(self.path_for_connection(second, connection)[:-1]))
            yield left, connection.ancestors, right

    def describe_path_connection(self, a, b, sex, connection):
        left = self.path_for_connection(a, connection)
        right = self.path_for_connection(b, connection)
        return self._describe_paths(left, right, sex)

    def _describe_paths(self, left, right, sex):
        shared = set(left) & set(right)
        meeting = next(pid for pid in left if pid in shared)
        up, down = left.index(meeting), right.index(meeting)
        return _term(up, down, sex,
                     half_sibling=up == down == 1 and self.are_half_siblings(left[0], right[0]),
                     half_cousin=is_half_cousin_path(self.parents, left, right, up, down))

    def paths_for_groups(self, first, second, groups):
        for ancestors in groups:
            left = tuple(self.path(first, ancestors[0])[:-1])
            right = tuple(reversed(self.path(second, ancestors[0])[:-1]))
            yield left, ancestors, right

    def connection_paths(self, first, second, candidates):
        """Return each effective connection once, without repeated upper people."""
        return self.paths_for_groups(first, second,
            self.connection_groups((first, second), candidates))

    def generation_connection_paths(self, first, second, offset=0):
        return self.paths_for_groups(first, second,
            self.generation_connection_groups((first, second), offset))

    def independent_ancestor_groups(self, starts):
        """First common-ancestor hits on any side, without enumerating all paths."""
        starts = tuple(sorted(set(starts)))
        if starts not in self.independent_groups:
            common = self.common_all(starts)
            hits = set()
            if common:
                for start in starts:
                    visited = {start}
                    queue = deque([start])
                    while queue:
                        child = queue.popleft()
                        if child in common:
                            hits.add(child)
                            continue
                        for parent in self.parents.get(child, ()):
                            if parent not in visited:
                                visited.add(parent)
                                queue.append(parent)
            self.independent_groups[starts] = tuple(self.ancestor_groups(starts, sorted(hits)))
        return self.independent_groups[starts]

    def describe_connection(self, a, b, sex, ancestor):
        """Describe the biological relationship along this specific displayed connection."""
        ancestor = self.connection_root((a, b), ancestor)
        return self._describe_paths(self.path(a, ancestor), self.path(b, ancestor), sex)

    def are_half_siblings(self, a, b):
        return _share_one_of_two_parents(self.parents, a, b)

    def describe(self, a, b, sex, nearest=None, *, connection=None):
        terms = sorted(self.other_relations.get((a, b), ()))
        if frozenset((a, b)) in self.partners:
            terms.append({"M": "Partner", "F": tr('Partnerin')}.get(sex, tr('Partnerschaft')))
        if any(pid in self.parents and pid not in self.order for pid in (a, b)):
            terms.append(tr('Abstammung wegen eines Zyklus in den GEDCOM-Daten unklar'))
        elif connection is not None:
            terms.append(self.describe_path_connection(a, b, sex, connection))
        else:
            nearest = self.nearest(a, b) if nearest is None else nearest
            if nearest:
                terms.append(self.describe_connection(a, b, sex, nearest[0]))
        return ", ".join(terms) or tr('Keine biologische Verwandtschaft oder Partnerschaft ermittelt')
