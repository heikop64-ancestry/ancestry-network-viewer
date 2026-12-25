from copy import deepcopy
import pytest
from gedcom.model import GedcomDocument, Person, Family, ChildRelationship
from genealogy.pedigree_relatedness import PedigreeRelatedness, pedigree_relatedness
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


def test_generation_range_includes_both_bounds_and_intermediate_ancestors():
    doc = document()
    family(doc, 'older', 'Oldest', None, ['Older'])
    family(doc, 'beyond', 'Beyond', None, ['Oldest'])
    settings = RelativeSearchSettings('grandfather', generation=0, last_generation=2, both=True)
    hits = search_relatives(doc, 's', settings)
    assert {(hit.person_xref, hit.up) for hit in hits} == {('G', 2), ('H', 2), ('Older', 3), ('Oldest', 4)}
    with pytest.raises(ValueError):
        RelativeSearchSettings('grandfather', generation=2, last_generation=1)


def test_two_generation_levels_can_match_the_same_person_at_the_same_degree():
    doc = GedcomDocument()
    family(doc, 'start', 'P', 'Q', ['s'])
    family(doc, 'p', 'X', None, ['P'])
    family(doc, 'q', 'OlderQ', None, ['Q'])
    family(doc, 'y', None, 'Y', ['OlderQ'])
    family(doc, 'target', 'X', 'Y', ['target'])
    family(doc, 'other-target', None, 'Y', ['intermediate'])
    family(doc, 'more-remote', 'intermediate', None, ['remote'])
    settings = RelativeSearchSettings('uncle', 1, 2, generation=0, last_generation=1)
    hits = search_relatives(doc, 's', settings)
    assert {(hit.degree, hit.up, hit.down) for hit in hits if hit.person_xref == 'target'} == {(1, 2, 1), (1, 3, 1)}
    assert any(hit.person_xref == 'remote' and (hit.degree, hit.up, hit.down) == (2, 3, 2)
               for hit in hits)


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


def _cousin_line(doc, line, degree, mother=False):
    """Connect s and t through a founder couple on one side of their pedigree."""
    for leaf in ('s', 't'):
        start = f'{line}-{leaf}-1'
        family(doc, f'{line}-{leaf}-origin', None if mother else start,
               start if mother else None, [leaf])
        for generation in range(2, degree + 1):
            parent = f'{line}-{leaf}-{generation}'
            family(doc, parent, parent, None, [f'{line}-{leaf}-{generation - 1}'])
    family(doc, f'{line}-founders', f'{line}-father', f'{line}-mother',
           [f'{line}-s-{degree}', f'{line}-t-{degree}'])


@pytest.mark.parametrize(('other_degree', 'expected'), [(2, 0.0625), (3, 0.0390625)])
def test_dna_counts_parallel_and_older_lines_outside_requested_degrees(other_degree, expected):
    doc = GedcomDocument()
    _cousin_line(doc, 'paternal', 2)
    _cousin_line(doc, 'maternal', other_degree, mother=True)
    family(doc, 'upper-link', 'older-founder', None, ['paternal-father'])
    # This duplicate family record must not add another biological parent slot.
    family(doc, 'duplicate', 'paternal-t-1', None, ['t'])
    settings = RelativeSearchSettings('cousin_m', 2, 2, calculate_dna=True)
    hits = search_relatives(doc, 's', settings)
    matched = [hit for hit in hits if hit.person_xref == 't']
    assert len(matched) == 1
    assert matched[0].dna_relatedness == PedigreeRelatedness(expected)
    assert pedigree_relatedness(doc, 't', ['s']) == {'s': PedigreeRelatedness(expected)}
    unscored = search_relatives(doc, 's', RelativeSearchSettings('cousin_m', 2, 2))
    assert all(hit.dna_relatedness is None for hit in unscored)


def test_dna_includes_the_relatedness_of_a_common_ancestors_parents():
    doc = GedcomDocument()
    family(doc, 'founders', 'grandfather', 'grandmother', ['father', 'mother'])
    family(doc, 'inbred', 'father', 'mother', ['common'])
    family(doc, 'half-siblings', 'common', None, ['left', 'right'])
    family(doc, 'left-family', 'left', None, ['s'])
    family(doc, 'right-family', 'right', None, ['t'])
    # One shared grandparent with F=1/4 contributes (1 + F) times 1/16.
    assert pedigree_relatedness(doc, 's', ['t']) == {'t': PedigreeRelatedness(0.078125)}


def test_conflicting_parent_slots_are_excluded_and_remaining_scores_marked_partial():
    doc = document()
    family(doc, 'other-record', 'conflicting-father', None, ['cousin'])
    scores = pedigree_relatedness(doc, 's', ['cousin', 'female-cousin', 'brother'])
    assert scores == {
        'cousin': PedigreeRelatedness(0.0, partial=True),
        'female-cousin': PedigreeRelatedness(0.125),
        'brother': PedigreeRelatedness(0.5),
    }

    doc = GedcomDocument()
    _cousin_line(doc, 'paternal', 2)
    _cousin_line(doc, 'maternal', 2, mother=True)
    family(doc, 'disputed-record', 'other-father', None, ['t'])
    assert pedigree_relatedness(doc, 's', ['t']) == {'t': PedigreeRelatedness(0.03125, partial=True)}
