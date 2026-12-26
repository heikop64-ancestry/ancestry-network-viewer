from copy import deepcopy

import pytest
from gedcom.model import Family, Person, GedcomDocument, ChildRelationship
from gedcom.model import GedcomNode
from genealogy.ancestry_analysis import (analyze_ancestry, analyze_circles,
    ancestor_paths, parent_graph, disjoint_ancestor_paths, marriage_loop_details)
from genealogy.pedigree_relatedness import pedigree_inbreeding
from genealogy.analysis_graph import build_analysis_layout
from genealogy.layout_model import LayoutOptions
from test_kinship_navigation import relatives_document


def collapsed_document():
    doc = relatives_document()
    doc.people['s'] = Person('s', name='Start', sex='M')
    doc.families['couple'] = Family('couple', husband_xref='a', wife_xref='b', child_xrefs=['s'])
    return doc


def test_statistics_distinguish_positions_people_repeats_and_research_gaps():
    doc = collapsed_document()
    before = deepcopy(doc)
    summary = analyze_ancestry(doc, 's')
    row = summary.generations[2]
    assert (row.depth, row.possible, row.known, row.unique) == (3, 8, 8, 4)
    row = summary.generations[3]
    assert (row.possible, row.known, row.unique) == (16, 2, 1)
    repeats = {row.person: row.total for row in summary.repeated}
    assert repeats['P1'] == 2 and repeats['Grand'] == 2
    assert len(summary.partnerships) == 1
    assert summary.partnerships[0].families == ('couple',)  # No marriage event needed.
    assert doc == before


def test_depth_limit_is_independent_of_rules_and_reports_unknown_positions():
    summary = analyze_ancestry(collapsed_document(), 's', 2)
    assert len(summary.generations) == 2
    assert not summary.repeated and not summary.partnerships
    empty = analyze_ancestry(GedcomDocument(people={'s': Person('s')}), 's', 3)
    assert [(r.possible, r.known, r.unique) for r in empty.generations] == [(2, 0, 0), (4, 0, 0), (8, 0, 0)]


def test_ancestor_appearing_at_different_depths_is_a_repeat():
    doc = GedcomDocument(people={pid: Person(pid) for pid in ('s', 'p', 'b')}, families={
        'f': Family('f', husband_xref='p', wife_xref='b', child_xrefs=['s']),
        'g': Family('g', husband_xref='p', child_xrefs=['b'])})
    summary = analyze_ancestry(doc, 's')
    assert summary.repeated[0].person == 'p'
    assert summary.repeated[0].positions == ((1, 1), (2, 1))


def test_duplicate_family_records_do_not_inflate_ancestor_counts_or_partner_rows():
    doc = collapsed_document()
    doc.families['duplicate'] = Family('duplicate', husband_xref='a', wife_xref='b', child_xrefs=['s'])
    result = analyze_ancestry(doc, 's')
    assert result.generations[0].known == 2
    assert len(result.partnerships) == 1
    assert result.partnerships[0].families == ('couple', 'duplicate')


def test_adoptive_edge_does_not_count_as_biological_ancestry():
    doc = collapsed_document()
    doc.families['couple'].child_relationships['s'] = ChildRelationship('s', 'couple', 'adopted', 'birth')
    result = analyze_ancestry(doc, 's')
    assert 'a' not in result.people and 'b' in result.people
    assert not result.repeated


def test_cycles_are_reported_instead_of_counted_forever():
    doc = collapsed_document()
    doc.families['bad'] = Family('bad', husband_xref='s', child_xrefs=['P1'])
    with pytest.raises(ValueError, match='Zyklus'):
        analyze_ancestry(doc, 's')


def test_circle_parent_pairs_are_grouped_and_upper_continuations_are_not_new_circles():
    doc = collapsed_document()
    circles = analyze_circles(doc, 's', None, ('a', 'b'))
    assert [row.ancestors for row in circles] == [('P1', 'P2'), ('Q1', 'Q2')]
    for circle in circles:
        assert not set(circle.paths[0][:-1]) & set(circle.paths[1][:-1])
    assert all('Grand' not in circle.ancestors for circle in circles)


def test_circle_dna_uses_all_parental_lines_beyond_display_depth():
    doc = collapsed_document()
    doc.families['Grand:None'].child_xrefs.append('P2')

    summary = analyze_ancestry(doc, 's', 3)
    pair, = summary.partnerships
    assert 'Grand' not in summary.people
    assert pair.relatedness.coefficient == 0.28125
    assert pedigree_inbreeding(doc, ['s'])['s'].coefficient == pair.relatedness.coefficient / 2

    details = marriage_loop_details(doc, 's', 3, ('a', 'b'))
    assert details.relatedness['P1', 'P2'].coefficient == 0.25
    assert details.relatedness['Q1', 'Q2'].coefficient == 0


def test_flow_finds_a_real_alternative_that_shortest_paths_would_hide():
    parents = {'a': ('j', 'x'), 'b': ('j', 'y'), 'j': ('older',),
               'x': ('left',), 'y': ('right',), 'left': ('older',), 'right': ('older',)}
    paths = disjoint_ancestor_paths(parents, 'a', 'b', 'older')
    assert paths is not None
    assert paths[0][-1] == paths[1][-1] == 'older'
    assert not set(paths[0][:-1]) & set(paths[1][:-1])
    assert disjoint_ancestor_paths({'a': ('j',), 'b': ('j',), 'j': ('older',)}, 'a', 'b', 'older') is None


def test_own_related_partner_is_included_even_without_common_children():
    doc = relatives_document()
    doc.families['own'] = Family('own', husband_xref='a', wife_xref='b')
    summary = analyze_ancestry(doc, 'a')
    assert len(summary.partnerships) == 1
    assert summary.partnerships[0].families == ('own',)
    assert len(analyze_circles(doc, 'a', None, ('a', 'b'))) == 2


def test_large_pedigree_counts_are_exact_but_path_samples_are_bounded():
    doc = GedcomDocument(people={'s': Person('s')})
    children = ['s']
    for depth in range(1, 31):
        father, mother = f'f{depth}', f'm{depth}'
        doc.people[father], doc.people[mother] = Person(father), Person(mother)
        doc.families[str(depth)] = Family(str(depth), husband_xref=father,
                                           wife_xref=mother, child_xrefs=children)
        children = [father, mother]
    summary = analyze_ancestry(doc, 's')
    assert summary.generations[-1].known == 2 ** 30
    assert summary.generations[-1].unique == 2
    sample = ancestor_paths(doc, 's', None, 'f30', maximum=20)
    assert len(sample.paths) == 20 and sample.truncated
    assert all(len(path) == 31 for path in sample.paths)


def test_detail_graph_only_contains_verified_paths_and_documented_relationships():
    doc = collapsed_document()
    doc.people['outside'] = Person('outside')
    circle = analyze_circles(doc, 's', None, ('a', 'b'))[0]
    layout = build_analysis_layout(doc, circle.paths, LayoutOptions(), 's',
                                    pair=circle.pair, ancestors=circle.ancestors)
    assert 'outside' not in {node.xref for node in layout.nodes}
    assert {node.xref for node in layout.nodes} == {'a', 'b', 'L', 'R', 'P1', 'P2'}
    assert any(edge.family_xref == 'couple' and edge.relationship_type == 'partnership' for edge in layout.edges)
    biological = {(p, child) for child, values in parent_graph(doc).items() for p in values}
    assert all((edge.source_xref, edge.target_xref) in biological for edge in layout.edges
               if edge.relationship_type == 'biological_parent_child')


def test_related_partnerships_are_sorted_youngest_first_with_baptism_and_unknown_last():
    doc = GedcomDocument(people={pid: Person(pid) for pid in
        ('s', 'z1', 'z2', 'a1', 'a2', 'm1', 'm2', 'u', 'v')})
    doc.families = {
        'young': Family('young', husband_xref='z1', wife_xref='z2', child_xrefs=['s']),
        'middle': Family('middle', husband_xref='a1', wife_xref='a2', child_xrefs=['z1', 'z2']),
        'unknown': Family('unknown', husband_xref='m1', wife_xref='m2', child_xrefs=['a1', 'a2']),
        'upper': Family('upper', husband_xref='u', wife_xref='v', child_xrefs=['m1', 'm2']),
    }
    doc.people['z1'].birth_date = '1978'
    doc.people['z2'].birth_date = '1979'
    doc.people['a2'].raw_record = GedcomNode(0, 'INDI', children=[
        GedcomNode(1, 'BAPM', children=[GedcomNode(2, 'DATE', '1952')])])
    result = analyze_ancestry(doc, 's')
    assert [row.families for row in result.partnerships] == [('young',), ('middle',), ('unknown',)]
    doc.people['m2'].birth_date = '2000'
    result = analyze_ancestry(doc, 's')
    assert [row.families for row in result.partnerships] == [('unknown',), ('young',), ('middle',)]
