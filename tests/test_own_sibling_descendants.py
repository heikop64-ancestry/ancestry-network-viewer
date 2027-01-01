from copy import deepcopy

import pytest

from gedcom.model import ChildRelationship, Family, GedcomDocument, Person
from genealogy.siblings import SiblingSettings, calculate_siblings
from genealogy.start_rules import StartPersonRules, calculate_multiple_start_persons
from test_relationship_view import window


def sibling_family():
    sexes = {'a': 'M', 'sib': 'M', 'half': 'F', 'p': 'M', 'm': 'F',
             'm2': 'F', 'partner': 'F', 'daughter': 'F', 'son': 'M',
             'unknown': '', 'adopted': 'F', 'd_son': 'M', 'd_granddaughter': 'F',
             's_daughter': 'F', 's_grandson': 'M', 'half_daughter': 'F'}
    doc = GedcomDocument(people={pid: Person(pid, name=pid, sex=sex)
                                 for pid, sex in sexes.items()})
    def family(key, father, mother, children):
        doc.families[key] = Family(key, husband_xref=father,
                                   wife_xref=mother, child_xrefs=children)
    family('parents', 'p', 'm', ['a', 'sib'])
    family('half-parents', 'p', 'm2', ['half'])
    family('own', 'sib', 'partner', ['daughter', 'son', 'unknown', 'adopted'])
    doc.families['own'].child_relationships['adopted'] = ChildRelationship(
        'adopted', 'own', 'adopted', 'adopted')
    family('d1', None, 'daughter', ['d_son'])
    family('d2', 'd_son', None, ['d_granddaughter'])
    family('s1', 'son', None, ['s_daughter'])
    family('s2', None, 's_daughter', ['s_grandson'])
    family('h', None, 'half', ['half_daughter'])
    return doc


ALL_DESCENDANTS = {'daughter', 'son', 'unknown', 'd_son', 'd_granddaughter',
                   's_daughter', 's_grandson', 'half_daughter'}


@pytest.mark.parametrize(('scope', 'expected'), [
    (False, set()),
    (True, ALL_DESCENDANTS),
    ('X', {'daughter', 'd_son', 'd_granddaughter', 'half_daughter'}),
    ('Y', {'son', 's_daughter', 's_grandson'}),
])
def test_own_siblings_inherit_start_descendants_even_if_start_has_no_children(scope, expected):
    doc = sibling_family()
    before = deepcopy(doc)
    base = calculate_multiple_start_persons(doc, [StartPersonRules('a', descendants=scope)])
    assert base.people == {'a'}  # Scope must not be inferred from visited children.
    assert base.start_results['a'].descendant_scope == scope
    result = calculate_siblings(doc, base, SiblingSettings(include_own_siblings=True))
    assert {'sib', 'half'} <= result.people
    assert 'partner' not in result.people
    assert result.people & ALL_DESCENDANTS == expected
    assert 'adopted' not in result.people
    assert {edge.child_xref for edge in result.parent_edges} & ALL_DESCENDANTS == expected
    assert len(result.start_results['a'].provenance['sib']) == 2  # Both parents preserved.
    assert doc == before


def test_switching_own_siblings_off_does_not_add_their_descendants():
    doc = sibling_family()
    base = calculate_multiple_start_persons(doc, [StartPersonRules('a', descendants=True)])
    result = calculate_siblings(doc, base, SiblingSettings(include_own_sibling_partners=True))
    assert not result.people and not result.parent_edges


def test_generation_zero_applies_after_limit_only_to_own_siblings():
    doc = sibling_family()
    doc.people.update({pid: Person(pid, name=pid) for pid in ('grandparent', 'uncle')})
    doc.families['grandparent'] = Family('grandparent', husband_xref='grandparent',
                                        child_xrefs=['p', 'uncle'])
    base = calculate_multiple_start_persons(doc, [StartPersonRules('a')])
    siblings = calculate_siblings(doc, base, SiblingSettings(0, 'all', 'all'))
    assert siblings.people == {'a', 'sib', 'half', 'p', 'm'}
    descendants = calculate_siblings(doc, base, SiblingSettings(0, 'all', 'biological_descendants'))
    assert descendants.people == siblings.people | ALL_DESCENDANTS


def test_descendant_depth_caps_direct_and_inherited_sibling_rules():
    doc = sibling_family()
    base = calculate_multiple_start_persons(doc, [
        StartPersonRules('sib', descendants='X', descendant_depth=2),
        StartPersonRules('a', descendants='Y', descendant_depth=1),
    ])
    assert base.start_results['sib'].people == {'sib', 'daughter', 'd_son'}
    siblings = calculate_siblings(doc, base, SiblingSettings(include_own_siblings=True))
    assert siblings.start_results['a'].people & ALL_DESCENDANTS == {'son'}


def test_individual_sibling_override_is_additive_and_survives_project_reload(window, monkeypatch):
    from types import SimpleNamespace
    from test_mrca_adoption import normal_calculation

    doc = sibling_family()
    for pid in ('grandparent', 'uncle', 'b', 'b_sibling', 'b_parent'):
        doc.people[pid] = Person(pid, name=pid)
    doc.families['grandparent'] = Family('grandparent', husband_xref='grandparent', child_xrefs=['p', 'uncle'])
    doc.families['b_parent'] = Family('b_parent', husband_xref='b_parent', child_xrefs=['b', 'b_sibling'])
    window._apply_document(doc, None, ['a', 'b'], global_settings={
        'siblings': {'include_own_siblings': True, 'after_mode': 'all'}})
    checkbox = window.hide_siblings_checkbox
    assert checkbox.isEnabled() and not checkbox.isChecked()
    original, _, _ = normal_calculation(window, monkeypatch)
    assert {'sib', 'half', 'uncle', 'b_sibling'} <= {node.xref for node in original.nodes}

    checkbox.setChecked(True)
    window.selected_list.setCurrentRow(1)
    assert not checkbox.isChecked()
    filtered, _, report = normal_calculation(window, monkeypatch)
    assert {node.xref for node in filtered.nodes} == {'a', 'b', 'b_sibling', 'b_parent'}
    assert 'Geschwister nie anzeigen' in report

    saved = {}
    window.project_manager = SimpleNamespace(project_name='Test', manifest={}, update_state=lambda **state: saved.update(state))
    window.save_project(show_message=False, check_daily_backup=False)
    window._apply_document(doc, None, saved['start_person_ids'], saved['start_person_rules'], saved['global_settings'])
    assert checkbox.isChecked()
    window.selected_list.setCurrentRow(1)
    assert not checkbox.isChecked()
    window.project_manager = None
    window._project_dirty = False


def test_own_sibling_partner_option_controls_layout_and_project(window, monkeypatch):
    from types import SimpleNamespace
    from test_mrca_adoption import normal_calculation

    doc = sibling_family()
    window._apply_document(doc, None, ['a'])
    own = window.sibling_own_checkbox
    partners = window.own_sibling_partners_checkbox
    assert not partners.isEnabled() and not partners.isChecked()
    own.setChecked(True)
    assert partners.isEnabled()
    without, _, _ = normal_calculation(window, monkeypatch)
    partners.setChecked(True)
    with_partners, _, report = normal_calculation(window, monkeypatch)
    assert {node.xref for node in with_partners.nodes} - {node.xref for node in without.nodes} == {'partner'}
    assert any(edge.family_xref == 'own' and edge.relationship_type == 'partnership'
               for edge in with_partners.edges)
    assert 'Partner eigener Geschwister: an' in report

    saved = {}
    window.project_manager = SimpleNamespace(project_name='Test', manifest={}, update_state=lambda **state: saved.update(state))
    window.save_project(show_message=False, check_daily_backup=False)
    settings = saved['global_settings']
    assert settings['siblings']['include_own_sibling_partners']
    window._apply_document(doc, None, ['a'], saved['start_person_rules'], settings)
    assert partners.isEnabled() and partners.isChecked()
    own.setChecked(False)
    assert not partners.isEnabled()
    del settings['siblings']['include_own_sibling_partners']
    window._apply_document(doc, None, ['a'], saved['start_person_rules'], settings)
    assert partners.isEnabled() and not partners.isChecked()
    window.project_manager = None
    window._project_dirty = False


def test_scopes_are_per_start_and_combined_additively_in_either_start_order():
    doc = sibling_family()
    rules = [StartPersonRules('a', descendants='X'), StartPersonRules('sib', descendants='Y')]
    settings = SiblingSettings(include_own_siblings=True)
    first_base = calculate_multiple_start_persons(doc, rules)
    first = calculate_siblings(doc, first_base, settings)
    second_base = calculate_multiple_start_persons(doc, list(reversed(rules)))
    second = calculate_siblings(doc, second_base, settings)
    assert first.people == second.people and first.parent_edges == second.parent_edges
    assert {'daughter', 'd_son', 'd_granddaughter'} <= first.start_results['a'].people
    assert not {'son', 's_daughter', 's_grandson'} & first.start_results['a'].people
    # Sibling's normal Y rule still contributes its son branch to the union.
    assert {'son', 's_daughter', 's_grandson'} <= first_base.people
    assert ALL_DESCENDANTS - {'unknown'} <= first.people | first_base.people


def test_ancestor_sibling_modes_keep_their_own_descendant_policy():
    doc = sibling_family()
    doc.people['root'] = Person('root')
    doc.families['root'] = Family('root', husband_xref='a', child_xrefs=['root'])
    base = calculate_multiple_start_persons(doc, [StartPersonRules('root', descendants=False)])
    # Nearer-than-boundary ancestor siblings still use their explicit mode.
    immediate = calculate_siblings(doc, base, SiblingSettings(-2, 'none', 'all'))
    assert {'daughter', 'son'} <= immediate.people
    assert 'd_son' not in immediate.people
    recursive = calculate_siblings(doc, base, SiblingSettings(-2, 'none', 'biological_descendants'))
    assert ALL_DESCENDANTS <= recursive.people


def test_worker_uses_each_individual_scope_without_extra_gui_parameters(window):
    from main import CalculationWorker
    doc = sibling_family()
    result = []
    errors = []
    for scope in (False, 'X', 'Y', True):
        worker = CalculationWorker(1, doc, [StartPersonRules('a', descendants=scope)],
            SiblingSettings(include_own_siblings=True))
        worker.signals.completed.connect(lambda token, payload: result.append(payload))
        worker.signals.failed.connect(lambda token, message: errors.append(message))
        worker.run()
    assert not errors
    people = [payload[1].people for payload in result]
    assert not people[0] & ALL_DESCENDANTS
    assert 'daughter' in people[1] and 'son' not in people[1]
    assert 'son' in people[2] and 'daughter' not in people[2]
    assert ALL_DESCENDANTS <= people[3]
    assert 'Nachfahren eigener Geschwister: je Startperson' in result[0][-1]


def test_sibling_limit_controls_and_project_restore(window):
    from types import SimpleNamespace
    doc = sibling_family()
    window._apply_document(doc, None, ['a'])
    combo = window.sibling_boundary_combo
    assert [combo.itemData(i) for i in range(combo.count())] == [*range(0, -11, -1), 'all']
    window.sibling_before_combo.setCurrentIndex(window.sibling_before_combo.findData('partnered'))
    window.sibling_after_combo.setCurrentIndex(window.sibling_after_combo.findData('all'))
    combo.setCurrentIndex(combo.findData('all'))
    assert not window.sibling_before_combo.isEnabled()
    assert not window.sibling_before_label.isEnabled()
    assert window.sibling_after_combo.isEnabled()
    assert window.sibling_settings.before_mode == 'partnered'
    assert window.sibling_settings.after_mode == 'all'
    combo.setCurrentIndex(combo.findData(0))
    assert not window.sibling_before_combo.isEnabled() and window.sibling_after_combo.isEnabled()
    saved = {}
    window.project_manager = SimpleNamespace(project_name='Test', manifest={},
                                            update_state=lambda **state: saved.update(state))
    window.save_project(show_message=False, check_daily_backup=False)
    window._apply_document(doc, None, ['a'], saved['start_person_rules'], saved['global_settings'])
    assert combo.currentData() == 0
    assert not window.sibling_before_combo.isEnabled()
    combo.setCurrentIndex(combo.findData(-10))
    assert window.sibling_before_combo.isEnabled()
    assert window.sibling_before_combo.currentData() == 'partnered'
    assert window.sibling_settings.generation_boundary == -10
    window.save_project(show_message=False, check_daily_backup=False)
    window._apply_document(doc, None, ['a'], saved['start_person_rules'], saved['global_settings'])
    assert combo.currentData() == -10
    assert window.sibling_before_combo.isEnabled()
    window.project_manager = None
    window._project_dirty = False


def test_explanations_and_live_translation_cover_the_inherited_rule(window):
    from help_content import EASY, COMPLEX
    from help_content_en import EASY_EN, COMPLEX_EN
    w = window
    assert 'Nachfahrentiefe' in w.sibling_own_checkbox.toolTip()
    assert 'eigenen Geschwistern' in w.descendant_rule_combo.toolTip()
    w._set_language('en', persist=False)
    assert 'descendant rule and depth' in w.sibling_own_checkbox.toolTip()
    assert 'selected depth' in w.descendant_rule_combo.toolTip()
    for text in (EASY, COMPLEX):
        plain = ' '.join(text.split())
        assert 'Nachfahrenregel' in plain and 'eigene geschwister' in plain.lower()
        assert 'keine Kinder' in plain and 'Töchter' in plain and 'Söhne' in plain
    for text in (EASY_EN, COMPLEX_EN):
        plain = ' '.join(text.split())
        assert 'descendant rule' in plain and 'own siblings' in plain
        assert 'no children' in plain and 'daughters' in plain and 'sons' in plain


@pytest.mark.parametrize('scope, expected', [('X',{'daughter_partner'}),('Y',{'son_partner'}),(True,{'daughter_partner','son_partner'}),(False,set())])
def test_own_sibling_descendant_partners_respect_individual_scope(scope, expected):
    doc = sibling_family()
    for child in ('daughter','son'):
        partner = child + '_partner'
        doc.people[partner] = Person(partner, name=partner)
        doc.families[partner] = Family(partner, husband_xref=child,wife_xref=partner)
    base = calculate_multiple_start_persons(doc,[StartPersonRules('a',descendants=scope)])
    off = calculate_siblings(doc,base,SiblingSettings(include_own_siblings=True))
    on = calculate_siblings(doc,base,SiblingSettings(include_own_siblings=True,include_descendant_partners=True))
    assert on.people - off.people == expected
    assert on.parent_edges == off.parent_edges


def test_descendant_partner_option_roundtrips_and_old_projects_default_off(window):
    from types import SimpleNamespace
    doc = sibling_family()
    window._apply_document(doc,None,['a'])
    toggle = window.sibling_descendant_partners_checkbox
    assert not toggle.isChecked()
    toggle.setChecked(True)
    assert window.sibling_settings.include_descendant_partners
    saved = {}
    window.project_manager = SimpleNamespace(project_name='Test',manifest={},update_state=lambda **state: saved.update(state))
    window.save_project(show_message=False,check_daily_backup=False)
    assert saved['global_settings']['siblings']['include_descendant_partners'] is True
    window._apply_document(doc,None,['a'],saved['start_person_rules'],saved['global_settings'])
    assert toggle.isChecked()
    del saved['global_settings']['siblings']['include_descendant_partners']
    window._apply_document(doc,None,['a'],saved['start_person_rules'],saved['global_settings'])
    assert not toggle.isChecked() and not window.sibling_settings.include_descendant_partners
    window.project_manager = None
    window._project_dirty = False


def test_always_children_own_siblings_and_project_roundtrip(window):
    from types import SimpleNamespace
    doc = sibling_family()
    doc.people['sib'].birth_date = '1950'
    base = calculate_multiple_start_persons(doc,[StartPersonRules('a',descendants=False)])
    result = calculate_siblings(doc,base,SiblingSettings(include_own_siblings=True,
                                always_children_from_year=1950))
    assert {'daughter','son'} <= result.people
    window._apply_document(doc,None,['a'])
    combo = window.sibling_always_children_combo
    assert combo.currentIndex() >= 0 and combo.currentData() is None
    assert [combo.itemData(index) for index in range(combo.count())] == [*range(1800,2026,25),None]
    combo.setCurrentIndex(combo.findData(1975))
    assert window.sibling_settings.always_children_from_year == 1975
    saved = {}
    window.project_manager = SimpleNamespace(project_name='Test',manifest={},update_state=lambda **state: saved.update(state))
    window.save_project(show_message=False,check_daily_backup=False)
    assert saved['global_settings']['siblings']['always_children_from_year'] == 1975
    window._apply_document(doc,None,['a'],saved['start_person_rules'],saved['global_settings'])
    assert combo.currentData() == 1975
    del saved['global_settings']['siblings']['always_children_from_year']
    window._apply_document(doc,None,['a'],saved['start_person_rules'],saved['global_settings'])
    assert combo.currentIndex() >= 0 and combo.currentData() is None
    assert window.sibling_settings.always_children_from_year is None
    window.project_manager = None
    window._project_dirty = False
