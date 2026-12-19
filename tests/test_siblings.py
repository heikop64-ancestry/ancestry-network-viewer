import pytest

from gedcom.model import (ChildRelationship, Family, GedcomDocument, GedcomNode,
                          Person)
from genealogy.siblings import SiblingSettings, calculate_siblings
from genealogy.start_rules import StartPersonRules, calculate_multiple_start_persons


def make_document(xrefs):
    return GedcomDocument(people={xref: Person(xref=xref) for xref in xrefs})


def add_family(document, xref, father, mother, children=(), *, relations=None, marriage=False):
    children = list(children)
    family = Family(
        xref=xref,
        husband_xref=father,
        wife_xref=mother,
        child_xrefs=children,
        raw_record=GedcomNode(0, "FAM", xref=xref,
                              children=[GedcomNode(1, "MARR")] if marriage else []),
    )
    for child in children:
        father_rel, mother_rel = (relations or {}).get(child, ("birth", "birth"))
        family.child_relationships[child] = ChildRelationship(
            child, xref, father_rel, mother_rel
        )
    document.families[xref] = family
    return family


def calculate_for(document, start="@ROOT@", settings=None):
    base = calculate_multiple_start_persons(
        document, [StartPersonRules(start, ancestors=True)]
    )
    return base, calculate_siblings(document, base, settings)


def test_boundary_one_splits_ranges_without_cutting_direct_ancestry():
    doc = make_document([
        "@ROOT@", "@P@", "@M@", "@GP@", "@GM@", "@GGP@", "@GGM@",
        "@GGGP@", "@GGGM@", "@P_SIB@", "@GP_SIB@", "@GGP_SIB@",
    ])
    add_family(doc, "@F0@", "@P@", "@M@", ["@ROOT@"])
    add_family(doc, "@F1@", "@GP@", "@GM@", ["@P@", "@P_SIB@"])
    add_family(doc, "@F2@", "@GGP@", "@GGM@", ["@GP@", "@GP_SIB@"])
    add_family(doc, "@F3@", "@GGGP@", "@GGGM@", ["@GGP@", "@GGP_SIB@"])

    base, before = calculate_for(doc, settings=SiblingSettings(-2, after_mode="all"))
    _, after = calculate_for(doc, settings=SiblingSettings(-2, before_mode="all"))

    assert {"@P_SIB@", "@GP_SIB@"} <= before.people
    assert "@GGP_SIB@" not in before.people
    assert before.start_results["@ROOT@"].provenance["@GP_SIB@"]
    assert "@GGP_SIB@" in after.people
    assert "@P_SIB@" not in after.people
    assert "@GP_SIB@" not in after.people
    # Grenze 1 never truncates the direct ancestry result.
    assert {"@GGP@", "@GGGP@"} <= base.people


def test_sibling_filters_add_only_the_immediate_family_unit():
    doc = make_document([
        "@ROOT@", "@P@", "@M@", "@GP@", "@GM@", "@PARTNERED_SIB@",
        "@PARTNER@", "@SIB_CHILD@", "@GRANDCHILD@", "@CHILD_SIB@",
        "@BIO_CHILD@", "@ADOPTED_SIB@", "@ADOPTED_CHILD@", "@ADOPTIVE_PARTNER@",
    ])
    add_family(doc, "@F0@", "@P@", "@M@", ["@ROOT@"])
    add_family(doc, "@F1@", "@GP@", "@GM@", [
        "@P@", "@PARTNERED_SIB@", "@CHILD_SIB@", "@ADOPTED_SIB@",
    ])
    add_family(doc, "@FPART@", "@PARTNERED_SIB@", "@PARTNER@", marriage=True)
    add_family(doc, "@FCHILD@", "@PARTNERED_SIB@", "@PARTNER@", ["@SIB_CHILD@"])
    add_family(doc, "@FGRAND@", "@SIB_CHILD@", "@PARTNER@", ["@GRANDCHILD@"])
    add_family(doc, "@FCHILDSIB@", "@CHILD_SIB@", None, ["@BIO_CHILD@"])
    add_family(
        doc, "@FADOPT@", "@ADOPTED_SIB@", "@ADOPTIVE_PARTNER@", ["@ADOPTED_CHILD@"],
        relations={"@ADOPTED_CHILD@": ("adopted", "adopted")},
    )

    _, partnered = calculate_for(doc, settings=SiblingSettings(-2, after_mode="partnered"))
    _, biological_children = calculate_for(
        doc, settings=SiblingSettings(-2, after_mode="biological_children")
    )

    assert "@PARTNERED_SIB@" in partnered.people
    assert "@PARTNER@" in partnered.people
    assert "@SIB_CHILD@" in partnered.people
    assert "@GRANDCHILD@" not in partnered.people
    assert "@CHILD_SIB@" not in partnered.people
    assert any(edge.relationship_type == "marriage" for edge in partnered.partner_edges)
    assert "@ADOPTED_SIB@" in partnered.people  # HUSB/WIFE documents partnership without MARR.
    assert any(edge.relationship_type == "partnership" for edge in partnered.partner_edges)

    assert {"@PARTNERED_SIB@", "@CHILD_SIB@"} <= biological_children.people
    assert "@BIO_CHILD@" not in biological_children.people
    assert "@SIB_CHILD@" in biological_children.people
    assert "@ADOPTED_SIB@" not in biological_children.people
    assert "@ADOPTED_CHILD@" not in biological_children.people
    assert "@GRANDCHILD@" not in biological_children.people


def test_only_biological_shared_parents_count_and_duplicate_discovery_is_preserved():
    doc = make_document([
        "@ROOT@", "@P@", "@M@", "@GP@", "@GM@", "@GM2@", "@GM3@",
        "@FULL_SIB@", "@HALF_SIB@", "@HALF_SIB_MOTHER@", "@SOCIAL_SIB@",
        "@OTHER_FATHER@",
    ])
    add_family(doc, "@FROOT@", "@P@", "@M@", ["@ROOT@"])
    add_family(doc, "@FFULL@", "@GP@", "@GM@", ["@P@", "@FULL_SIB@"])
    add_family(doc, "@FHALF@", "@GP@", "@GM2@", ["@HALF_SIB@"])
    add_family(doc, "@FHALFMOTHER@", "@OTHER_FATHER@", "@GM@", ["@HALF_SIB_MOTHER@"])
    add_family(
        doc, "@FSOCIAL@", "@GP@", "@GM3@", ["@SOCIAL_SIB@"],
        relations={"@SOCIAL_SIB@": ("adopted", "adopted")},
    )

    _, result = calculate_for(doc, settings=SiblingSettings(-2, after_mode="all"))

    assert {"@FULL_SIB@", "@HALF_SIB@", "@HALF_SIB_MOTHER@"} <= result.people
    assert "@SOCIAL_SIB@" not in result.people
    assert len(result.start_results["@ROOT@"].provenance["@FULL_SIB@"]) == 2
    assert len({edge.parent_xref for edge in result.start_results["@ROOT@"].parent_edges
                if edge.child_xref == "@FULL_SIB@"}) == 2


def test_sibling_union_is_independent_of_start_person_order():
    doc = make_document([
        "@ROOT1@", "@ROOT2@", "@P1@", "@P2@", "@GP@", "@GM@", "@AUNT@",
    ])
    add_family(doc, "@FROOT1@", "@P1@", "@GP@", ["@ROOT1@"])
    add_family(doc, "@FROOT2@", "@P2@", "@GM@", ["@ROOT2@"])
    add_family(doc, "@FPARENTS@", "@GP@", "@GM@", ["@P1@", "@P2@", "@AUNT@"])
    settings = SiblingSettings(-2, after_mode="all")

    forward_base = calculate_multiple_start_persons(doc, [
        StartPersonRules("@ROOT1@", ancestors=True),
        StartPersonRules("@ROOT2@", ancestors=True),
    ])
    reverse_base = calculate_multiple_start_persons(doc, [
        StartPersonRules("@ROOT2@", ancestors=True),
        StartPersonRules("@ROOT1@", ancestors=True),
    ])
    forward = calculate_siblings(doc, forward_base, settings)
    reverse = calculate_siblings(doc, reverse_base, settings)

    assert forward.people == reverse.people
    assert forward.parent_edges == reverse.parent_edges
    assert forward.partner_edges == reverse.partner_edges
    assert forward.people == {
        "@ROOT1@", "@ROOT2@", "@P1@", "@P2@", "@GP@", "@GM@", "@AUNT@"
    }


def test_sibling_rules_are_independent_from_ordinary_ancestor_scope():
    doc = make_document(["@ROOT@", "@P@", "@M@", "@GP@", "@GM@", "@AUNT@"])
    add_family(doc, "@F0@", "@P@", "@M@", ["@ROOT@"])
    add_family(doc, "@F1@", "@GP@", "@GM@", ["@P@", "@AUNT@"])
    base = calculate_multiple_start_persons(doc, [StartPersonRules("@ROOT@")])

    result = calculate_siblings(doc, base, SiblingSettings(-2, after_mode="all"))

    assert "@AUNT@" not in base.people
    assert {"@ROOT@", "@P@", "@GP@", "@AUNT@"} <= result.people
    assert any(edge.child_xref == "@ROOT@" and edge.parent_xref == "@P@"
               for edge in result.parent_edges)


def test_before_and_after_modes_apply_to_distinct_paths_to_same_ancestor():
    doc = make_document([
        "@ROOT@", "@P@", "@M@", "@GP@", "@GM@", "@GGP@", "@GGM@",
        "@DIRECT_OTHER_PARENT@", "@U@", "@UM@", "@GGP_SIB@",
    ])
    add_family(doc, "@F0@", "@P@", "@M@", ["@ROOT@"])
    add_family(doc, "@F1@", "@GP@", "@GM@", ["@P@"])
    add_family(doc, "@F2@", "@GGP@", "@GGM@", ["@GP@"])
    # Multiple documented parentage gives @GGP@ paths at generations -1 and -3.
    add_family(doc, "@FDIRECT@", "@GGP@", "@DIRECT_OTHER_PARENT@", ["@ROOT@"])
    add_family(doc, "@FSIB@", "@U@", "@UM@", ["@GGP@", "@GGP_SIB@"])

    base, siblings = calculate_for(doc, settings=SiblingSettings(-2, before_mode="all"))
    selected = siblings.start_results["@ROOT@"]
    paths = list(selected.iter_paths_to_branchpoint("@GGP_SIB@"))

    assert "@GGP_SIB@" in selected.people
    assert {path.generations for path in paths} == {1, 3}
    assert {p.selection_range for p in selected.provenance["@GGP_SIB@"]} == {"after"}
    assert {p.ancestor_generation for p in selected.provenance["@GGP_SIB@"]} == {-3}
    assert "@GGP@" in base.people


def deep_sibling_document():
    doc = make_document([f'p{i}' for i in range(13)] +
                        [f's{i}' for i in range(1, 12)])
    for i in range(12):
        add_family(doc, f'f{i}', f'p{i+1}', None,
                   [f'p{i}'] + ([f's{i}'] if i else []))
    return doc


@pytest.mark.parametrize('limit', range(-1, -11, -1))
def test_finite_limits_select_near_generations_even_with_lower_ancestor_depth(limit):
    doc = deep_sibling_document()
    base = calculate_multiple_start_persons(doc, [StartPersonRules('p0')])
    result = calculate_siblings(doc, base, SiblingSettings(limit, after_mode='all'),
                                ancestor_depths={'p0': 1})
    expected = {f's{i}' for i in range(1, abs(limit)+1)}
    assert {p for p in result.people if p.startswith('s')} == expected


def test_all_uses_only_after_filter_and_ignores_separate_ancestor_depth_cap():
    doc = deep_sibling_document()
    base = calculate_multiple_start_persons(doc, [StartPersonRules('p0')])
    result = calculate_siblings(doc, base, SiblingSettings('all', after_mode='all'),
                                ancestor_depths={'p0': 1})
    assert {p for p in result.people if p.startswith('s')} == {f's{i}' for i in range(1, 12)}
    ignored = calculate_siblings(doc, base, SiblingSettings('all', before_mode='all'),
                                 ancestor_depths={'p0': 1})
    assert not ignored.people


def test_all_respects_explicit_selected_ancestor_scope():
    doc = deep_sibling_document()
    base = calculate_multiple_start_persons(doc, [StartPersonRules('p0', ancestors=True, ancestor_depth=2)])
    result = calculate_siblings(doc, base, SiblingSettings('all', after_mode='all', only_selected_ancestors=True))
    assert {p for p in result.people if p.startswith('s')} == {'s1', 's2'}


@pytest.mark.parametrize('mode, expected_partners', [
    ('biological_children', {'@CHILD_PARTNER@', '@SECOND_PARTNER@'}),
    ('biological_descendants', {'@CHILD_PARTNER@', '@SECOND_PARTNER@', '@GRAND_PARTNER@'}),
])
def test_descendant_partners_are_optional_one_hop_and_have_layout_edges(mode, expected_partners):
    from genealogy.layout_adapter import build_layout_input
    doc = make_document(['@ROOT@','@P@','@GP@','@GM@','@SIB@','@SIB_PARTNER@',
                         '@CHILD@','@CHILD_PARTNER@','@SECOND_PARTNER@','@GRAND@',
                         '@GRAND_PARTNER@','@OUTSIDE_PARTNER@','@OUTSIDE_CHILD@',
                         '@OUTSIDE_PARENT@','@ADOPTED@'])
    add_family(doc,'@F0@','@P@',None,['@ROOT@'])
    add_family(doc,'@F1@','@GP@','@GM@',['@P@','@SIB@'])
    add_family(doc,'@F2@','@SIB@','@SIB_PARTNER@',['@CHILD@'])
    add_family(doc,'@F3@','@CHILD@','@CHILD_PARTNER@',['@GRAND@'],marriage=True)
    add_family(doc,'@F4@','@CHILD@','@SECOND_PARTNER@',[])
    add_family(doc,'@F5@','@GRAND@','@GRAND_PARTNER@',['@ADOPTED@'],relations={'@ADOPTED@':('adopted','adopted')})
    add_family(doc,'@F6@','@OUTSIDE_PARTNER@','@CHILD_PARTNER@',['@OUTSIDE_CHILD@'])
    add_family(doc,'@F7@','@OUTSIDE_PARENT@',None,['@CHILD_PARTNER@'])
    base, off = calculate_for(doc,settings=SiblingSettings(-2,after_mode=mode))
    _, on = calculate_for(doc,settings=SiblingSettings(-2,after_mode=mode,include_descendant_partners=True))
    assert on.people - off.people == expected_partners
    assert '@SIB_PARTNER@' in off.people
    assert not {'@OUTSIDE_PARTNER@','@OUTSIDE_CHILD@','@OUTSIDE_PARENT@','@ADOPTED@'} & on.people
    assert on.parent_edges == off.parent_edges
    start = on.start_results['@ROOT@']
    assert start.additional_partner_xrefs == expected_partners
    assert len(start.descendant_partner_edges) == len(expected_partners)
    graph = build_layout_input(doc, base, siblings=on)
    assert {node.xref for node in graph.nodes if node.additional_partner} == expected_partners
    for spouse in expected_partners:
        assert any(spouse in (edge.source_xref,edge.target_xref)
                   and edge.relationship_type in {'marriage','partnership'}
                   and 'sibling_descendant_partner:@ROOT@' in edge.provenance for edge in graph.edges)
    if mode == 'biological_descendants':
        # A visible co-parent gets the existing documented family context edge.
        assert any(edge.source_xref == '@CHILD_PARTNER@' and edge.target_xref == '@GRAND@' for edge in graph.edges)


def test_descendant_partner_checkbox_without_sibling_selection_does_not_expand():
    doc = make_document(['@ROOT@','@P@','@GP@','@SIB@','@CHILD@','@PARTNER@'])
    add_family(doc,'@F0@','@P@',None,['@ROOT@'])
    add_family(doc,'@F1@','@GP@',None,['@P@','@SIB@'])
    add_family(doc,'@F2@','@SIB@',None,['@CHILD@'])
    add_family(doc,'@F3@','@CHILD@','@PARTNER@',[])
    _, result = calculate_for(doc,settings=SiblingSettings(include_descendant_partners=True))
    assert not result.people and not result.partner_edges


def test_always_children_from_year_applies_to_parent_not_child_and_continues():
    from genealogy.layout_adapter import build_layout_input
    doc = make_document(['@ROOT@','@P@','@GP@','@SIB@','@CHILD@','@OLD_CHILD@',
                         '@GRAND@','@GREAT@','@NOT_ADMITTED@','@PARTNER@',
                         '@OTHER_PARENT@','@OTHER_CHILD@','@ADOPTED@'])
    add_family(doc,'root','@P@',None,['@ROOT@'])
    add_family(doc,'parents','@GP@',None,['@P@','@SIB@'])
    add_family(doc,'siblings','@SIB@',None,['@CHILD@','@OLD_CHILD@'])
    add_family(doc,'child','@CHILD@','@PARTNER@',['@GRAND@','@ADOPTED@'],
               relations={'@ADOPTED@':('adopted','adopted')})
    add_family(doc,'grand','@GRAND@',None,['@GREAT@'])
    add_family(doc,'older','@OLD_CHILD@',None,['@NOT_ADMITTED@'])
    add_family(doc,'outside','@PARTNER@','@OTHER_PARENT@',['@OTHER_CHILD@'])
    for who, year in (('@GP@',1890),('@P@',1920),('@SIB@',1920),
                      ('@CHILD@',1950),('@OLD_CHILD@',1949),('@NOT_ADMITTED@',1980),
                      ('@GRAND@',1980),('@GREAT@',2010),('@PARTNER@',1951)):
        doc.people[who].birth_date = str(year)
    base, off = calculate_for(doc, settings=SiblingSettings(-2, after_mode='biological_children'))
    _, on = calculate_for(doc, settings=SiblingSettings(-2, after_mode='biological_children',
                            always_children_from_year=1950, include_descendant_partners=True))
    assert '@GRAND@' in off.people
    assert on.people - off.people == {'@GREAT@','@PARTNER@'}
    assert not {'@NOT_ADMITTED@','@ADOPTED@','@OTHER_CHILD@','@OTHER_PARENT@'} & on.people
    graph = build_layout_input(doc, base, siblings=on)
    assert any(e.source_xref == '@GRAND@' and e.target_xref == '@GREAT@' for e in graph.edges)
    assert any(e.source_xref == '@CHILD@' and e.target_xref == '@GRAND@' for e in graph.edges)


def test_always_children_missing_birth_year_uses_last_ancestor_no_dates_no_extension():
    doc = make_document(['@ROOT@','@P@','@GP@','@SIB@','@CHILD@','@GRAND@','@GREAT@'])
    add_family(doc,'root','@P@',None,['@ROOT@'])
    add_family(doc,'parents','@GP@',None,['@P@','@SIB@'])
    add_family(doc,'sibling','@SIB@',None,['@CHILD@'])
    add_family(doc,'child','@CHILD@',None,['@GRAND@'])
    add_family(doc,'grand','@GRAND@',None,['@GREAT@'])
    settings = SiblingSettings(-2, after_mode='biological_children', always_children_from_year=1950)
    _, undated = calculate_for(doc, settings=settings)
    assert '@GRAND@' in undated.people and '@GREAT@' not in undated.people
    doc.people['@SIB@'].birth_date = 'ABT 1920'
    _, dated = calculate_for(doc, settings=settings)
    assert {'@GRAND@','@GREAT@'} <= dated.people
    assert doc.people['@CHILD@'].birth_date == ''
    # An actual documented date wins over the estimate.
    doc.people['@GRAND@'].birth_date = '31 DEC 1949'
    _, actual = calculate_for(doc, settings=settings)
    assert '@GRAND@' in actual.people and '@GREAT@' not in actual.people


def test_always_children_does_not_select_unselected_siblings():
    doc = make_document(['@ROOT@','@P@','@GP@','@SIB@','@CHILD@'])
    add_family(doc,'root','@P@',None,['@ROOT@'])
    add_family(doc,'parents','@GP@',None,['@P@','@SIB@'])
    add_family(doc,'sibling','@SIB@',None,['@CHILD@'])
    doc.people['@SIB@'].birth_date = '1970'
    _, result = calculate_for(doc, settings=SiblingSettings(always_children_from_year=1800))
    assert not result.people


@pytest.mark.parametrize('bad', [True, 1799, 2026, 1999, '1950'])
def test_always_children_year_validation(bad):
    with pytest.raises(ValueError):
        SiblingSettings(always_children_from_year=bad)


def test_always_children_estimates_from_nearest_dated_biological_relative_without_ancestor_date():
    from genealogy.siblings import _estimated_birth_years
    from genealogy.relationships import biological_parent_edges
    doc = make_document(['a', 'b', 'c', 'd', 'spouse'])
    add_family(doc, 'parents', 'a', None, ['b', 'c'])
    add_family(doc, 'child', 'b', 'spouse', ['d'])
    doc.people['c'].birth_date = '1950'
    doc.people['spouse'].birth_date = '1900'
    estimates = _estimated_birth_years(doc, biological_parent_edges(doc))
    assert estimates['a'] == 1920
    assert estimates['b'] == 1925  # two equally close biological relatives via a or d
    assert estimates['d'] == 1930  # known parent, not the unrelated sibling line


def test_year_rule_extends_direct_ancestors_and_all_visibly_selected_parents():
    from genealogy.siblings import extend_visible_children
    doc = make_document(['root','p','gp','sibling','childless_sibling','old_child',
                         'extra','grandchild','partner','partner_child','hidden','hidden_child'])
    add_family(doc,'root','p',None,['root','extra'])
    add_family(doc,'parents','gp',None,['p','sibling','childless_sibling'])
    add_family(doc,'children','sibling',None,['old_child'])
    add_family(doc,'extra','extra',None,['grandchild'])
    add_family(doc,'partnerchild','partner',None,['partner_child'])
    add_family(doc,'hidden','hidden',None,['hidden_child'])
    doc.people['p'].birth_date = '1950'
    doc.people['gp'].birth_date = '1920'
    doc.people['sibling'].birth_date = '1947'
    doc.people['extra'].birth_date = '1975'
    doc.people['partner'].birth_date = '1951'
    doc.people['hidden'].birth_date = '1970'
    # With gen limit -1, p's siblings are filtered; root's siblings are not
    # directly selected. The year rule must add extra via p even if extra has no children.
    settings = SiblingSettings(-1, after_mode='biological_children', always_children_from_year=1950)
    base, result = calculate_for(doc, start='root', settings=settings)
    assert 'sibling' in result.people and 'old_child' not in result.people
    assert 'childless_sibling' not in result.people and 'extra' not in result.people
    extend_visible_children(doc, base, result, settings, extra_visible_by_start={'root': {'partner'}})
    assert {'extra','grandchild','partner_child'} <= result.people
    assert not {'childless_sibling','hidden','hidden_child'} & result.people
    edges = result.start_results['root'].year_child_edges
    assert {(e.parent_xref,e.child_xref) for e in edges} >= {('p','extra'),('extra','grandchild'),('partner','partner_child')}
    from genealogy.layout_adapter import build_layout_input
    graph = build_layout_input(doc, base, siblings=result)
    assert any(e.source_xref == 'p' and e.target_xref == 'extra'
               and 'children_year_rule:root' in e.provenance for e in graph.edges)


def test_year_rule_is_applied_by_calculation_worker_and_logged():
    from main import CalculationWorker
    doc = make_document(['root','p','sibling','childless_sibling','grandchild'])
    for p in doc.people.values():
        p.name = p.xref
    add_family(doc,'parents','p',None,['root','sibling','childless_sibling'])
    add_family(doc,'children','sibling',None,['grandchild'])
    doc.people['p'].birth_date = '1950'
    doc.people['sibling'].birth_date = '1975'
    settings = SiblingSettings(-1,after_mode='biological_children',always_children_from_year=1950)
    worker = CalculationWorker(1,doc,[StartPersonRules('root',ancestors=True)],settings)
    output, errors = [], []
    worker.signals.completed.connect(lambda _, data: output.append(data))
    worker.signals.failed.connect(lambda _, error: errors.append(error))
    worker.run()
    assert not errors and output
    _, siblings, _, _, _, report = output[0]
    assert {'sibling','childless_sibling','grandchild'} <= siblings.people
    assert 'Kinder-Jahresregel: p (1950)' in report
    # Childless person was not directly selected by the sibling filter:
    assert 'childless_sibling' not in siblings.start_results['root'].provenance


@pytest.mark.parametrize('cutoff, admitted', [(None, False), (1950, False), (1925, True)])
def test_biological_child_mode_filters_immediate_childless_children_except_by_parent_year(cutoff, admitted):
    doc = make_document(['@ROOT@','p','gp','sibling','leaf','parent','grandchild','adoptive_only','adopted'])
    add_family(doc,'root','p',None,['@ROOT@'])
    add_family(doc,'grandparents','gp',None,['p','sibling'])
    add_family(doc,'siblings','sibling',None,['leaf','parent','adoptive_only'])
    add_family(doc,'parent','parent',None,['grandchild'])
    add_family(doc,'adoption','adoptive_only',None,['adopted'],
               relations={'adopted':('adopted','adopted')})
    doc.people['sibling'].birth_date = '1925'
    doc.people['parent'].birth_date = '1955'
    doc.people['leaf'].birth_date = '1955'
    doc.people['adoptive_only'].birth_date = '1955'
    settings = SiblingSettings(-1, after_mode='biological_children', always_children_from_year=cutoff)
    _, result = calculate_for(doc, settings=settings)
    assert {'sibling','parent'} <= result.people
    assert ('leaf' in result.people) is admitted
    assert ('adoptive_only' in result.people) is admitted
    assert 'adopted' not in result.people
    assert ('grandchild' in result.people) is (cutoff is not None)
    if admitted:
        assert any(e.child_xref == 'leaf' for e in result.start_results['@ROOT@'].year_child_edges)


@pytest.mark.parametrize('mode, expected', [
    ('all', {'sibling', 'child', 'leaf1'}),
    ('biological_children', {'sibling', 'child', 'grandchild', 'greatgrandchild'}),
    ('biological_descendants', {'sibling', 'child', 'grandchild', 'greatgrandchild', 'leaf1', 'leaf2', 'leaf3', 'leaf4'}),
])
def test_recursive_biological_child_mode_filters_every_generation(mode, expected):
    doc = make_document(['@ROOT@','p','gp','sibling','child','grandchild','greatgrandchild',
                         'leaf1','leaf2','leaf3','leaf4'])
    add_family(doc,'root','p',None,['@ROOT@'])
    add_family(doc,'parents','gp',None,['p','sibling'])
    add_family(doc,'siblings','sibling',None,['child','leaf1'])
    add_family(doc,'child','child',None,['grandchild','leaf2'])
    add_family(doc,'grandchild','grandchild',None,['greatgrandchild','leaf3'])
    add_family(doc,'greatgrandchild','greatgrandchild',None,['leaf4'])
    _, result = calculate_for(doc,settings=SiblingSettings(-1, after_mode=mode))
    assert result.people - {'@ROOT@','p','gp'} == expected
    for edge in result.parent_edges:
        assert edge.parent_xref in result.people and edge.child_xref in result.people
