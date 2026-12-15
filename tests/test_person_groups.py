from copy import deepcopy
from dataclasses import replace
from itertools import combinations
import random

import pytest
from gedcom.model import GedcomDocument, Person, ChildRelationship
from genealogy.person_groups import (PersonGroupSettings, cohort_birth_year,
                                    find_person_groups, groups_from_adjacency)
from test_relative_search import family


def cohort(doc, people, year=1900):
    for pid in people:
        doc.people.setdefault(pid, Person(pid, name=pid))
        doc.people[pid].birth_date=str(year)
    return doc


def sets(result):
    return {frozenset(g) for g in result.groups}


def cousin_chain():
    doc=GedcomDocument()
    family(doc,'g1','G1',None,['P1','P2'])
    family(doc,'g2','G2',None,['P3','P4'])
    family(doc,'a','P1',None,['a'])
    family(doc,'b','P2','P3',['b'])
    family(doc,'c','P4',None,['c'])
    return cohort(doc,['a','b','c','unrelated'])


def test_connected_chain_and_pairwise_groups_are_different_and_can_overlap():
    doc=cousin_chain(); before=deepcopy(doc)
    settings=PersonGroupSettings(1900,1900,'cousins')
    result=find_person_groups(doc,settings)
    assert sets(result)=={frozenset(('a','b','c'))}
    assert result.ungrouped==('unrelated',)
    result=find_person_groups(doc,replace(settings,common_relationship=True))
    assert sets(result)=={frozenset(('a','b')),frozenset(('b','c'))}
    assert doc==before


def test_maximal_groups_match_brute_force_on_small_random_graphs():
    rng=random.Random(741)
    for n in range(1,9):
        for _ in range(20):
            adj=[0]*n
            for a,b in combinations(range(n),2):
                if rng.random()<.5:
                    adj[a]|=1<<b; adj[b]|=1<<a
            cliques=[frozenset(group) for size in range(2,n+1)
                     for group in combinations(range(n),size)
                     if all(adj[a] & (1<<b) for a,b in combinations(group,2))]
            maximal={g for g in cliques if not any(g<h for h in cliques)}
            assert {frozenset(g) for g in groups_from_adjacency(adj,True)}==maximal
    n=1100
    assert groups_from_adjacency([((1<<n)-1) ^ (1<<i) for i in range(n)],True)==(tuple(range(n)),)


def test_group_explosion_is_an_explicit_error_not_a_partial_result():
    # Complete multipartite graph: 3**9 maximal groups.
    n=27
    adj=[sum(1<<j for j in range(n) if j//3 != i//3) for i in range(n)]
    with pytest.raises(ValueError,match='10.000'):
        groups_from_adjacency(adj,True)


def test_all_with_or_without_blood_and_no_false_blood_through_a_shared_child():
    doc=GedcomDocument()
    family(doc,'shared-child','father','mother',['child'])
    cohort(doc,['father','mother','unrelated'])
    settings=PersonGroupSettings(1900,1900)
    assert find_person_groups(doc,settings).groups==()
    result=find_person_groups(doc,replace(settings,only_blood=False))
    assert sets(result)=={frozenset(('father','mother','unrelated'))}
    assert result.ungrouped==()
    doc.people['child'].birth_date='1900'
    result=find_person_groups(doc,settings)
    assert sets(result)=={frozenset(('father','mother','child'))}
    result=find_person_groups(doc,replace(settings,common_relationship=True))
    assert sets(result)=={frozenset(('father','child')),frozenset(('mother','child'))}


def test_birth_endpoints_missing_dates_and_date_bounds():
    dates={'a':'1 JAN 1900','b':'31 DEC 1910','older':'1899','later':'1911',
           'unknown':'','range':'BET 1900 AND 1910','open':'BEF 1905',
           'after':'AFT 1905','dual':'1900/01','approximate':'ABT 1905'}
    doc=GedcomDocument(people={pid:Person(pid,name=pid,birth_date=date) for pid,date in dates.items()})
    result=find_person_groups(doc,PersonGroupSettings(1900,1910,only_blood=False))
    assert set(result.candidates)=={'a','b','approximate'}
    assert cohort_birth_year('FROM 1900')==''
    assert cohort_birth_year('1900/1901')==''
    assert find_person_groups(doc,PersonGroupSettings(2000,2001)).candidates==()


def degree_pair(doc, prefix, degree, target):
    first,second='a',target
    for depth in range(degree):
        p,q=f'{prefix}a{depth}',f'{prefix}b{depth}'
        family(doc,f'{prefix}fa{depth}',p,None,[first])
        family(doc,f'{prefix}fb{depth}',q,None,[second])
        first,second=p,q
    family(doc,f'{prefix}top',f'{prefix}ancestor',None,[first,second])


def test_cousin_range_3_to_5_and_old_continuations_are_not_extra_relationships():
    doc=GedcomDocument()
    for degree in (2,3,4,5,6):degree_pair(doc,f'd{degree}',degree,f'b{degree}')
    cohort(doc,['a','b2','b3','b4','b5','b6'])
    settings=PersonGroupSettings(1900,1900,'cousins',3,5)
    result=find_person_groups(doc,settings)
    assert sets(result)=={frozenset(('a','b3','b4','b5'))}
    assert set(result.ungrouped)=={'b2','b6'}
    simple=GedcomDocument()
    degree_pair(simple,'first',1,'b')
    family(simple,'older','older',None,['firstancestor'])
    cohort(simple,['a','b'])
    assert not find_person_groups(simple,PersonGroupSettings(1900,1900,'cousins',2,2)).groups


def test_uncle_nephew_range_includes_both_sexes_and_unknown_sex():
    doc=GedcomDocument()
    degree_pair(doc,'d1',1,'parent1')
    degree_pair(doc,'d2',2,'parent2')
    family(doc,'child1','parent1',None,['n1'])
    family(doc,'child2','parent2',None,['n2'])
    cohort(doc,['a','n1','n2'])
    doc.people['n1'].sex='F';doc.people['n2'].sex='U'
    result=find_person_groups(doc,PersonGroupSettings(1900,1900,'avuncular',2,3))
    assert sets(result)=={frozenset(('a','n1','n2'))}
    result=find_person_groups(doc,PersonGroupSettings(1900,1900,'avuncular',3,3))
    assert sets(result)=={frozenset(('a','n2'))}


def test_adoption_is_not_a_blood_relationship_and_cycles_raise():
    doc=GedcomDocument()
    family(doc,'adopt','a',None,['b'])
    doc.families['adopt'].child_relationships['b']=ChildRelationship('b','adopt','adopted','birth')
    cohort(doc,['a','b'])
    assert not find_person_groups(doc,PersonGroupSettings(1900,1900)).groups
    doc.families['adopt'].child_relationships.clear()
    family(doc,'cycle','b',None,['a'])
    with pytest.raises(ValueError,match='Abstammungskreis'):
        find_person_groups(doc,PersonGroupSettings(1900,1900))


@pytest.mark.parametrize('kwargs',[
    {'first_year':1910,'last_year':1900},{'first_year':0},
    {'first_year':True},{'kind':'bad'},
    {'first_degree':4,'last_degree':3},{'last_degree':31},
])
def test_invalid_settings_are_rejected(kwargs):
    with pytest.raises(ValueError):PersonGroupSettings(**kwargs)


def sibling_cousins(branches=2, siblings=4):
    doc=GedcomDocument()
    parents=[f'parent{i}' for i in range(branches)]
    family(doc,'grandparents','grandfather','grandmother',parents)
    members=[]
    for branch,parent in enumerate(parents):
        children=[f'c{branch}-{i}' for i in range(siblings)]
        family(doc,f'branch{branch}',parent,f'partner{branch}',children)
        members.extend(children)
    return cohort(doc,members),members


def test_eight_sibling_cousins_are_one_group_instead_of_sixteen_pairings():
    doc,members=sibling_cousins()
    doc.people[members[-1]].sex='F'
    before=deepcopy(doc)
    settings=PersonGroupSettings(1900,1900,'cousins',common_relationship=True)
    separate=find_person_groups(doc,settings)
    assert len(separate.groups)==16
    assert all(len(group)==2 for group in separate.groups)
    together=find_person_groups(doc,replace(settings,siblings_as_group=True))
    assert sets(together)=={frozenset(members)}
    assert not together.ungrouped
    assert doc==before
    assert find_person_groups(doc,settings)==separate  # switching off restores exactly


def test_sibling_units_prevent_combinatorial_explosion_before_group_enumeration():
    doc,members=sibling_cousins(branches=9,siblings=3)
    result=find_person_groups(doc,PersonGroupSettings(1900,1900,'cousins',
        common_relationship=True,siblings_as_group=True))
    assert sets(result)=={frozenset(members)}  # no 3**9 maximal pair permutations


def test_sibling_grouping_respects_cohort_half_siblings_and_adoption():
    doc,members=sibling_cousins()
    doc.people[members[-1]].birth_date='1901'
    family(doc,'half','parent0','another-mother',['half-sibling'])
    family(doc,'adoption','parent0','partner0',['adopted'])
    doc.families['adoption'].child_relationships['adopted']=ChildRelationship(
        'adopted','adoption','adopted','adopted')
    cohort(doc,['half-sibling','adopted','unknown1','unknown2'])
    settings=PersonGroupSettings(1900,1900,'cousins',common_relationship=True,siblings_as_group=True)
    result=find_person_groups(doc,settings)
    assert sets(result)=={frozenset(members[:-1]),frozenset((*members[4:-1],'half-sibling'))}
    assert set(result.ungrouped)=={'adopted','unknown1','unknown2'}
    assert members[-1] not in result.candidates


def test_no_false_connection_is_inherited_from_a_single_sibling():
    doc=GedcomDocument()
    family(doc,'siblings','parent','other-parent',['a','b'])
    family(doc,'child','a',None,['n'])
    cohort(doc,['a','b','n'])
    result=find_person_groups(doc,PersonGroupSettings(1900,1900,'avuncular',
        common_relationship=True,siblings_as_group=True))
    assert sets(result)=={frozenset(('b','n'))}
    assert result.ungrouped==('a',)


def test_sibling_unit_alone_is_not_a_cousin_group_but_is_a_blood_group():
    doc=GedcomDocument()
    family(doc,'siblings','parent','other-parent',['a','b','c'])
    cohort(doc,['a','b','c'])
    settings=PersonGroupSettings(1900,1900,'cousins',
        common_relationship=True,siblings_as_group=True)
    result=find_person_groups(doc,settings)
    assert result.groups==() and set(result.ungrouped)=={'a','b','c'}
    result=find_person_groups(doc,replace(settings,kind='all'))
    assert sets(result)=={frozenset(('a','b','c'))}
