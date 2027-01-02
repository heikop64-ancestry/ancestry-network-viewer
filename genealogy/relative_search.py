"""Exact biological relationship search with one witness per person and distance pair.

No complete relationship matrix is enumerated. Shared upper continuations do
not qualify: both branches must be disjoint below their common ancestor.
"""
from collections import defaultdict
from dataclasses import dataclass, replace
from functools import cache
from graphlib import CycleError, TopologicalSorter
from unicodedata import combining, normalize

from i18n import tr
from search_filters import name_parts
from .exclusions import excluded_person_xrefs
from .kinship import KinshipConnection, KinshipIndex, is_half_cousin_path
from .pedigree_relatedness import PedigreeRelatedness, pedigree_pair_relatedness, pedigree_relatedness
from .relationships import biological_parent_edges

MAX_DEGREE = 30
MAX_GENERATION = 15
MAX_STEPS = MAX_DEGREE + MAX_GENERATION + 2
RELATIONS = (
    ('grandfather', 'Opa', 'M'), ('grandmother', 'Oma', 'F'),
    ('father', 'Vater', 'M'), ('mother', 'Mutter', 'F'),
    ('son', 'Sohn', 'M'), ('daughter', 'Tochter', 'F'),
    ('uncle', 'Onkel', 'M'), ('aunt', 'Tante', 'F'),
    ('niece', 'Nichte', 'F'), ('nephew', 'Neffe', 'M'),
    ('cousin_m', 'Cousin', 'M'), ('cousin_f', 'Cousine', 'F'),
)
DIRECT = frozenset(('grandfather','grandmother','father','mother','son','daughter'))
COUSINS = frozenset(('cousin_m','cousin_f'))
RELATIVE_SORT_ORDERS = (
    ('degree', 'Jüngster Grad'), ('surname', 'Nachname'),
    ('given', 'Vorname'), ('birth', 'Geburtsjahr'), ('dna', 'DNA-Gleichheit'),
    ('inbreeding', 'F-Coeff.'),
)


def relative_name_key(person, pid):
    given, surname = (
        ''.join(char for char in normalize('NFKD', name.casefold()) if not combining(char))
        for name in name_parts(person)
    )
    return not surname, surname, given, pid


def sort_relative_people(people, name_key, value_key, *, descending=False):
    """Keep missing values last and break ties by surname and given name."""
    known, missing = [], []
    for pid in sorted(people, key=name_key):
        value = value_key(pid)
        if value is None:
            missing.append(pid)
        else:
            known.append((value, pid))
    known.sort(key=lambda result: result[0], reverse=descending)
    return [pid for _, pid in known] + missing


def relationship_steps(kind, degree, generation):
    if kind in {'grandfather','grandmother'}: return generation+2, 0
    if kind in {'father','mother'}: return generation+1, 0
    if kind in {'son','daughter'}: return 0, generation+1
    if kind in {'uncle','aunt'}: return degree+generation+1, degree
    if kind in {'nephew','niece'}: return degree, degree+generation+1
    if kind in COUSINS: return degree+1, degree+1
    raise ValueError(tr('Ungültige Verwandtschaftsart.'))


@dataclass(frozen=True)
class RelativeSearchSettings:
    kind: str = 'grandfather'
    first_degree: int = 1
    last_degree: int = 1
    generation: int = 0
    both: bool = False
    calculate_dna: bool = False
    last_generation: int | None = None

    def __post_init__(self):
        if self.kind not in {r[0] for r in RELATIONS}:
            raise ValueError(tr('Ungültige Verwandtschaftsart.'))
        if not 1 <= self.first_degree <= self.last_degree <= MAX_DEGREE:
            raise ValueError(tr('Ungültiger Gradbereich für die Verwandtensuche.'))
        last_generation = self.generation if self.last_generation is None else self.last_generation
        if not 0 <= self.generation <= last_generation <= MAX_GENERATION:
            raise ValueError(tr('Ungültiger Generationenbereich für die Verwandtensuche.'))


def search_relatives(doc, start, settings):
    sex = next(r[2] for r in RELATIONS if r[0] == settings.kind)
    degrees = (1,) if settings.kind in DIRECT else range(settings.first_degree,settings.last_degree+1)
    last_generation = settings.generation if settings.last_generation is None else settings.last_generation
    generations = (0,) if settings.kind in COUSINS else range(settings.generation, last_generation + 1)
    targets = tuple((degree, *relationship_steps(settings.kind, degree, generation))
                    for degree in degrees for generation in generations)
    hits = search_relationship_paths(doc, start, targets, ('M', 'F') if settings.both else (sex,))
    return with_pedigree_relatedness(doc, start, hits) if settings.calculate_dna else hits


def with_pedigree_relatedness(doc, start, hits):
    coefficients = pedigree_relatedness(doc, start, (hit.person_xref for hit in hits))
    return tuple(replace(hit, dna_relatedness=coefficients[hit.person_xref]) for hit in hits)


@dataclass(frozen=True)
class RelativeSearchHit:
    person_xref: str
    degree: int
    up: int
    down: int
    connection: KinshipConnection
    dna_relatedness: PedigreeRelatedness | None = None
    half_cousin: bool = False


@dataclass(frozen=True)
class RelativeSearchPartner:
    person_xref: str
    connection: KinshipConnection | None = None
    half_sibling: bool = False
    dna_relatedness: PedigreeRelatedness | None = None
    couple_relatedness: PedigreeRelatedness | None = None
    half_cousin: bool = False


def reference_relatedness(doc, start, people):
    """Return pedigree coefficients relative to the reference person."""
    pairs = pedigree_pair_relatedness(doc, ((start, pid) for pid in people if pid != start))
    return {pid: value for (_, pid), value in pairs.items()}


def search_relative_partners(doc, start, people, calculate_dna=False, *, index=None):
    """Find recorded partners and one nearest biological path per partner."""
    if index is None:
        index = KinshipIndex(doc)
    available = doc.people.keys() - excluded_person_xrefs(doc)
    by_person = {
        pid: sorted(index.partner_people.get(pid, set()) & available,
                    key=lambda partner: (doc.people[partner].name.casefold(), partner))
        for pid in dict.fromkeys(people)
    }
    partners = set().union(*by_person.values())
    coefficients = reference_relatedness(doc, start, sorted(partners)) if calculate_dna else {}
    pair_keys = {(pid, partner): tuple(sorted((pid, partner)))
                 for pid, ids in by_person.items() for partner in ids}
    couple_coefficients = (pedigree_pair_relatedness(doc, pair_keys.values())
                           if calculate_dna else {})
    details = {}
    for pid in sorted(partners):
        nearest = index.nearest(start, pid) if pid != start else ()
        connection = None
        half_cousin = False
        if nearest:
            starts = (start, pid)
            ancestors = next(index.ancestor_groups(starts, nearest))
            paths = tuple(tuple(index.path(person, ancestors[0])) for person in starts)
            connection = KinshipConnection(0, 0, 1, 1, ancestors, starts, paths)
            left, right = paths
            half_cousin = is_half_cousin_path(
                index.parents, left, right, len(left) - 1, len(right) - 1)
        details[pid] = RelativeSearchPartner(pid, connection, index.are_half_siblings(start, pid),
                                             coefficients.get(pid), half_cousin=half_cousin)
    return {
        pid: tuple(replace(details[partner], couple_relatedness=couple_coefficients.get(pair_keys[pid, partner]))
                   for partner in ids)
        for pid, ids in by_person.items()
    }


def describe_relative_partner(index, start, partner, sex):
    """Describe a partner's biological relationship to the search origin."""
    pid = partner.person_xref
    if pid == start:
        return tr('Bezugsperson selbst')
    if partner.connection is None:
        return tr('Keine biologische Verwandtschaft zur Bezugsperson ermittelt')
    return index.describe_path_connection(start, pid, sex, partner.connection)


class _Witnesses:
    def __init__(self, parents, bits, ancestor):
        self.parents, self.bits, self.ancestor = parents, bits, ancestor
        self.mandatory = cache(self._mandatory)
        self.count = cache(self._count)

    def _mandatory(self, pid, remaining):
        if remaining == 0:
            return self.bits[pid] if pid == self.ancestor else None
        values = [self.mandatory(p, remaining-1) for p in self.parents.get(pid, ())]
        values = [v for v in values if v is not None]
        if not values:
            return None
        mask = values[0]
        for value in values[1:]:
            mask &= value
        return mask | self.bits[pid]

    def _count(self, pid, remaining):
        if remaining == 0:
            return int(pid == self.ancestor)
        return min(1000000, sum(self.count(p, remaining-1)
                               for p in self.parents.get(pid, ())))

    def paths(self, start, depth):
        stack = [(start,)]
        while stack:
            path = stack.pop()
            remaining = depth-len(path)+1
            if remaining == 0:
                if path[-1] == self.ancestor:
                    yield path
                continue
            for parent in reversed(self.parents.get(path[-1], ())):
                if self.mandatory(parent, remaining-1) is not None:
                    stack.append(path+(parent,))

    def avoiding(self, start, depth, blocked):
        @cache
        def find(pid, remaining):
            if pid in blocked:
                return None
            if remaining == 0:
                return (pid,) if pid == self.ancestor else None
            for parent in self.parents.get(pid, ()):
                if self.mandatory(parent, remaining-1) is not None:
                    tail = find(parent, remaining-1)
                    if tail is not None:
                        return (pid,)+tail
            return None
        return find(start, depth)

    def pair(self, first, up, second, down):
        left, right = self.mandatory(first, up), self.mandatory(second, down)
        if left is None or right is None:
            return None
        if left & right & ~self.bits[self.ancestor]:
            return None
        reverse = self.count(first, up) > self.count(second, down)
        a, da, b, db = (second, down, first, up) if reverse else (first, up, second, down)
        for path in self.paths(a, da):
            other = self.avoiding(b, db, frozenset(path[:-1]))
            if other is not None:
                return (other, path) if reverse else (path, other)
        return None


def search_relationship_paths(doc, start, targets, sexes):
    """targets contains (display degree, steps up, steps down) triples.

    Retain one valid witness per person and requested combination of distances.
    The document and normal network selection are never changed.
    """
    if start not in doc.people or start in excluded_person_xrefs(doc):
        raise ValueError(tr('Bitte eine gültige Startperson markieren.'))
    targets = tuple(targets)
    if any(not (1 <= degree <= MAX_DEGREE and 0 <= up <= MAX_STEPS
                and 0 <= down <= MAX_STEPS and up+down > 0)
           for degree, up, down in targets):
        raise ValueError(tr('Ungültiger Gradbereich für die Verwandtensuche.'))
    parents = defaultdict(set)
    children = defaultdict(set)
    for edge in biological_parent_edges(doc):
        if edge.child_xref in doc.people and edge.parent_xref in doc.people:
            parents[edge.child_xref].add(edge.parent_xref)
            children[edge.parent_xref].add(edge.child_xref)
    parents = {p: tuple(sorted(values)) for p, values in parents.items()}
    try:
        tuple(TopologicalSorter(parents).static_order())
    except CycleError as exc:
        raise ValueError(tr('Die GEDCOM-Datei enthält einen biologischen Abstammungskreis. Bitte die Elternverbindungen prüfen.')) from exc
    bits = {p: 1 << i for i,p in enumerate(sorted(doc.people))}
    partners = {frozenset((f.husband_xref, f.wife_xref)) for f in doc.families.values()
                if f.husband_xref and f.wife_xref}

    @cache
    def ancestors(pid, depth):
        if depth == 0:
            return frozenset((pid,))
        return frozenset(a for p in parents.get(pid, ()) for a in ancestors(p, depth-1))

    @cache
    def descendants(pid, depth):
        if depth == 0:
            return frozenset((pid,))
        return frozenset(a for c in children.get(pid, ()) for a in descendants(c, depth-1))

    @cache
    def witnesses(ancestor):
        return _Witnesses(parents, bits, ancestor)

    found = {}
    for degree, up, down in targets:
        for ancestor in sorted(ancestors(start, up)):
            witness = witnesses(ancestor)
            for target in sorted(descendants(ancestor, down)):
                key = (target, degree, up, down)
                if target == start or doc.people[target].sex.upper() not in sexes or key in found:
                    continue
                paths = witness.pair(start, up, target, down)
                if paths is None:
                    continue
                ancestor_group = (ancestor,)
                if up and down:
                    co = (set(parents.get(paths[0][-2], ()))
                          & set(parents.get(paths[1][-2], ()))) - {ancestor}
                    lower = set(paths[0][:-1]) | set(paths[1][:-1])
                    mate = next((p for p in sorted(co) if p not in lower
                                 and frozenset((ancestor,p)) in partners), None)
                    if mate is not None:
                        ancestor_group += (mate,)
                connection = KinshipConnection(0,0,1,1,ancestor_group,(start,target),paths)
                found[key] = RelativeSearchHit(
                    target, degree, up, down, connection,
                    half_cousin=is_half_cousin_path(parents, *paths, up, down))
    return tuple(sorted(found.values(), key=lambda h:(
        h.degree, doc.people[h.person_xref].name.casefold(), h.person_xref, h.up + h.down)))
