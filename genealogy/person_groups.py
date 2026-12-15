"""Read-only global birth-cohort grouping, independent of starting people."""
from collections import defaultdict, deque
from dataclasses import dataclass
from functools import cache
from graphlib import CycleError, TopologicalSorter
import re

from i18n import tr
from search_filters import birth_year
from .exclusions import excluded_person_xrefs
from .relative_search import MAX_DEGREE, _Witnesses
from .relationships import biological_parent_edges


@dataclass(frozen=True)
class PersonGroupSettings:
    first_year: int = 1800
    last_year: int = 1900
    kind: str = 'all'
    first_degree: int = 1
    last_degree: int = 1
    common_relationship: bool = False
    only_blood: bool = True
    siblings_as_group: bool = False

    def __post_init__(self):
        if (type(self.first_year) is not int or type(self.last_year) is not int
                or not 1 <= self.first_year <= self.last_year <= 9999):
            raise ValueError(tr('Der Geburtsjahrbereich ist ungültig.'))
        if self.kind not in {'all','cousins','avuncular'}:
            raise ValueError(tr('Ungültige Auswahl für die Gruppensuche.'))
        if (type(self.first_degree) is not int or type(self.last_degree) is not int
                or not 1 <= self.first_degree <= self.last_degree <= MAX_DEGREE):
            raise ValueError(tr('Der Gradbereich ist ungültig.'))


@dataclass(frozen=True)
class PersonGroupResult:
    candidates: tuple[str, ...]
    groups: tuple[tuple[str, ...], ...]
    ungrouped: tuple[str, ...]


def cohort_birth_year(date):
    # Open bounds and dual years are not a single known cohort year.
    if re.search(r'\b(BEF|AFT|BET|AND|FROM|TO|BEFORE|AFTER)\b|(?<=\d)/(?=\d)', date or '', re.I):
        return ''
    return birth_year(date)


def _bits(mask):
    while mask:
        bit = mask & -mask
        yield bit.bit_length()-1
        mask ^= bit


def groups_from_adjacency(adjacency, common=False):
    """Connected groups or every maximal clique; singleton results stay separate."""
    groups = []
    pending = (1 << len(adjacency))-1
    components = []
    while pending:
        seed = pending & -pending
        frontier, component = seed, 0
        while frontier:
            component |= frontier
            neighbors = 0
            for i in _bits(frontier): neighbors |= adjacency[i]
            frontier = neighbors & ~component
        pending &= ~component
        if component.bit_count() >= 2: components.append(component)
    if not common:
        return tuple(tuple(_bits(c)) for c in components)
    # Iterative Bron–Kerbosch avoids recursion depth problems for large cliques.
    for component in components:
        stack = [(0,component,0)]
        while stack:
            members,possible,excluded = stack.pop()
            if not (possible|excluded):
                if members.bit_count() >= 2:
                    groups.append(tuple(_bits(members)))
                    if len(groups)>10000:
                        raise ValueError(tr('Mehr als 10.000 vollständig verwandte Gruppen gefunden. Bitte den Geburtsjahr- oder Gradbereich enger wählen. Es wurde kein unvollständiges Ergebnis ausgegeben.'))
                continue
            pivot = None; best = -1
            maximum = possible.bit_count()-(0 if excluded else 1)
            for candidate in _bits(possible|excluded):
                count = (possible & adjacency[candidate]).bit_count()
                if count>best:
                    best,pivot=count,candidate
                    if best>=maximum: break
            choices = possible & ~adjacency[pivot] if pivot is not None else possible
            branches=[]
            for node in _bits(choices):
                bit=1<<node
                branches.append((members|bit,possible & adjacency[node],excluded & adjacency[node]))
                possible &= ~bit
                excluded |= bit
            stack.extend(reversed(branches))
    return tuple(groups)


def _groups_with_sibling_units(candidates, parents, adjacency, common):
    """Collapse equivalent biological siblings before enumerating groups.

    The outside matching profile must agree, so a connection unique to one
    sibling is never silently attributed to all the others. Empty parent sets
    are not evidence of siblinghood. Members remain subject to the birth range.
    """
    families=defaultdict(list)
    units=[]
    for i,pid in enumerate(candidates):
        parent_set=parents.get(pid,())
        if parent_set:families[parent_set].append(i)
        else:units.append((i,))
    for members in families.values():
        family_mask=sum(1<<i for i in members)
        profiles=defaultdict(list)
        for i in members:
            profiles[adjacency[i] & ~family_mask].append(i)
        units.extend(tuple(group) for group in profiles.values())
    units.sort(key=lambda group:group[0])
    masks=[sum(1<<i for i in unit) for unit in units]
    unit_adjacency=[0]*len(units)
    for a,unit in enumerate(units):
        shared=adjacency[unit[0]]
        for i in unit[1:]:shared &= adjacency[i]
        for b in range(a+1,len(units)):
            if shared & masks[b]==masks[b]:
                unit_adjacency[a] |= 1<<b
                unit_adjacency[b] |= 1<<a
    groups=[tuple(sorted(i for u in group for i in units[u]))
            for group in groups_from_adjacency(unit_adjacency,common)]
    # In All/blood mode a sibling unit can itself already be a valid group.
    assigned={i for group in groups for i in group}
    for unit,mask in zip(units,masks):
        if not any(i in assigned for i in unit) and any(adjacency[i] & mask for i in unit):
            groups.append(unit)
    return tuple(groups)


def find_person_groups(doc, settings):
    excluded = excluded_person_xrefs(doc)
    candidates = tuple(sorted((pid for pid,p in doc.people.items()
        if pid not in excluded and (year:=cohort_birth_year(p.birth_date))
        and settings.first_year <= int(year) <= settings.last_year),
        key=lambda pid:(int(birth_year(doc.people[pid].birth_date)),
                        doc.people[pid].name.casefold(),pid)))
    if settings.kind=='all' and not settings.only_blood:
        return PersonGroupResult(candidates,(candidates,) if candidates else (),())
    if len(candidates)<2:
        return PersonGroupResult(candidates,(),candidates)
    parents=defaultdict(set)
    for edge in biological_parent_edges(doc):
        if edge.parent_xref in doc.people and edge.child_xref in doc.people:
            parents[edge.child_xref].add(edge.parent_xref)
    parents={p:tuple(sorted(values)) for p,values in parents.items()}
    try:
        tuple(TopologicalSorter(parents).static_order())
    except CycleError as exc:
        raise ValueError(tr('Die GEDCOM-Datei enthält einen biologischen Abstammungskreis. Bitte die Elternverbindungen prüfen.')) from exc
    adjacency=[0]*len(candidates)
    if settings.kind=='all':
        buckets=defaultdict(int)
        for i,pid in enumerate(candidates):
            seen=set(); queue=deque((pid,))
            while queue:
                person=queue.popleft()
                if person in seen: continue
                seen.add(person)
                buckets[person] |= 1<<i
                queue.extend(parents.get(person,()))
        for bucket in buckets.values():
            if bucket.bit_count()<2: continue
            for i in _bits(bucket): adjacency[i] |= bucket & ~(1<<i)
    else:
        @cache
        def ancestors(pid,depth):
            if depth==0: return frozenset((pid,))
            return frozenset(a for p in parents.get(pid,()) for a in ancestors(p,depth-1))
        bits={pid:1<<i for i,pid in enumerate(sorted(doc.people))}
        witnesses={}
        for degree in range(settings.first_degree,settings.last_degree+1):
            depth=degree+1
            left=defaultdict(int)
            right=left if settings.kind=='cousins' else defaultdict(int)
            for i,pid in enumerate(candidates):
                for a in ancestors(pid,depth): left[a] |= 1<<i
                if right is not left:
                    for a in ancestors(pid,degree): right[a] |= 1<<i
            for ancestor in sorted(left.keys() & right.keys()):
                witness=witnesses.setdefault(ancestor,_Witnesses(parents,bits,ancestor))
                for i in _bits(left[ancestor]):
                    possible=right[ancestor] & ~adjacency[i] & ~(1<<i)
                    if right is left: possible &= ~((1<<(i+1))-1)
                    for j in _bits(possible):
                        paths=witness.pair(candidates[i],depth,candidates[j],
                                           depth if settings.kind=='cousins' else degree)
                        if paths is not None:
                            adjacency[i] |= 1<<j
                            adjacency[j] |= 1<<i
    indexed=(_groups_with_sibling_units(candidates,parents,adjacency,settings.common_relationship)
             if settings.siblings_as_group else
             groups_from_adjacency(adjacency,settings.common_relationship))
    groups=tuple(sorted((tuple(candidates[i] for i in group) for group in indexed),
                        key=lambda group:(-len(group),group)))
    assigned={pid for group in groups for pid in group}
    return PersonGroupResult(candidates,groups,tuple(p for p in candidates if p not in assigned))
