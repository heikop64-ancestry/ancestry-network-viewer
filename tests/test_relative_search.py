from copy import deepcopy
import pytest
from gedcom.model import GedcomDocument, Person, Family, ChildRelationship
from genealogy.relative_search import (search_relationship_paths, search_relatives,
    RelativeSearchSettings, relationship_steps)


def family(doc, fid, father, mother, children):
    for pid, sex in [(father,'M'),(mother,'F'),*((p,'M') for p in children)]:
        if pid is not None:
            doc.people.setdefault(pid, Person(pid, name=pid, sex=sex))
    doc.families[fid] = Family(fid,husband_xref=father,wife_xref=mother,child_xrefs=list(children))


def document():
    d=GedcomDocument()
    family(d,'grand','G','H',['P','uncle','aunt'])
    d.people['aunt'].sex='F'
    family(d,'parents','P','Q',['s','brother','sister'])
    d.people['sister'].sex='F'
    family(d,'uncle-family','uncle','wife',['cousin','female-cousin'])
    d.people['female-cousin'].sex='F'
    family(d,'own-family','s','partner',['son','daughter'])
    d.people['daughter'].sex='F'
    family(d,'sibling-family','brother','sibling-partner',['nephew','niece'])
    d.people['niece'].sex='F'
    family(d,'old','Older',None,['G'])
    return d


@pytest.mark.parametrize('up,down,sexes,expected',[
    (1,0,('M',),{'P'}),(1,0,('M','F'),{'P','Q'}),
    (2,0,('M','F'),{'G','H'}),(3,0,('M',),{'Older'}),
    (0,1,('F',),{'daughter'}),(2,1,('M',),{'uncle'}),
    (2,1,('M','F'),{'uncle','aunt'}),(1,2,('M','F'),{'nephew','niece'}),
    (2,2,('M','F'),{'cousin','female-cousin'}),
])
def test_exact_relationships_and_sex_scope(up,down,sexes,expected):
    d=document(); before=deepcopy(d)
    hits=search_relationship_paths(d,'s',[(1,up,down)],sexes)
    assert {h.person_xref for h in hits}==expected
    assert d==before
    for h in hits:
        left,right=h.connection.paths
        assert len(left)-1==up and len(right)-1==down
        assert not set(left[:-1]) & set(right[:-1])


def test_alternate_paths_qualify_but_common_upper_continuations_do_not():
    d=GedcomDocument()
    family(d,'sx','X',None,['s'])
    family(d,'sy','Y',None,['s'])
    family(d,'tx','X',None,['t'])
    family(d,'tz','Z',None,['t'])
    family(d,'a','A',None,['X','Y','Z'])
    family(d,'old','Older',None,['A'])
    hits=search_relationship_paths(d,'s',[(1,2,2),(2,3,3)],('M','F'))
    matched=[h for h in hits if h.person_xref=='t']
    assert len(matched)==1 and matched[0].degree==1
    assert not set(matched[0].connection.paths[0][:-1]) & set(matched[0].connection.paths[1][:-1])


def test_same_person_can_have_multiple_independent_requested_degrees():
    d=GedcomDocument()
    family(d,'s1','S1',None,['s']); family(d,'t1','T1',None,['t'])
    family(d,'a','A',None,['S1','T1'])
    family(d,'s2','S2',None,['s']); family(d,'t2','T2',None,['t'])
    family(d,'s3','S3',None,['S2']); family(d,'t3','T3',None,['T2'])
    family(d,'b','B',None,['S3','T3'])
    hits=search_relationship_paths(d,'s',[(1,2,2),(2,3,3)],('M',))
    assert {h.degree for h in hits if h.person_xref=='t'}=={1,2}


def test_adoptive_edges_and_spouses_do_not_create_biological_matches():
    d=document()
    family(d,'adoption','s',None,['adopted'])
    d.families['adoption'].child_relationships['adopted']=ChildRelationship('adopted','adoption','adopted','birth')
    hits=search_relationship_paths(d,'s',[(1,0,1)],('M','F'))
    assert {h.person_xref for h in hits}=={'son','daughter'}


def test_bad_input_and_biological_cycle_are_explicit_errors():
    d=document()
    with pytest.raises(ValueError): search_relationship_paths(d,'missing',[(1,1,0)],('M',))
    with pytest.raises(ValueError): search_relationship_paths(d,'s',[(0,1,0)],('M',))
    family(d,'cycle','s',None,['Older'])
    with pytest.raises(ValueError): search_relationship_paths(d,'s',[(1,1,0)],('M',))


def test_common_parent_pair_is_one_graph_connection():
    hits=search_relationship_paths(document(),'s',[(1,2,2)],('M',))
    target=next(h for h in hits if h.person_xref=='cousin')
    assert set(target.connection.ancestors)=={'G','H'}


def test_generation_and_degree_are_separate_and_direct_degree_is_ignored():
    assert relationship_steps('uncle',2,0)==(3,2)
    assert relationship_steps('uncle',1,1)==(3,1)
    assert relationship_steps('niece',2,1)==(2,4)
    assert relationship_steps('grandmother',1,2)==(4,0)
    assert relationship_steps('cousin_f',4,0)==(5,5)
    hits=search_relatives(document(),'s',RelativeSearchSettings('grandfather',4,6,0,True))
    assert {h.person_xref for h in hits}=={'G','H'}
    assert {h.degree for h in hits}=={1}
    with pytest.raises(ValueError): RelativeSearchSettings('cousin_m',6,4)
