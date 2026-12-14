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
    assert {'sib', 'half', 'partner'} <= result.people
    assert result.people & ALL_DESCENDANTS == expected
    assert 'adopted' not in result.people
    assert {edge.child_xref for edge in result.parent_edges} & ALL_DESCENDANTS == expected
    assert len(result.start_results['a'].provenance['sib']) == 2  # Both parents preserved.
    assert doc == before


def test_switching_own_siblings_off_does_not_add_their_descendants():
    doc = sibling_family()
    base = calculate_multiple_start_persons(doc, [StartPersonRules('a', descendants=True)])
    result = calculate_siblings(doc, base, SiblingSettings())
    assert not result.people and not result.parent_edges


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


def test_explanations_and_live_translation_cover_the_inherited_rule(window):
    from help_content import EASY, COMPLEX
    from help_content_en import EASY_EN, COMPLEX_EN
    w = window
    assert 'Keine ergänzt keine Kinder' in w.sibling_own_checkbox.toolTip()
    assert 'eigenen Geschwistern' in w.descendant_rule_combo.toolTip()
    w._set_language('en', persist=False)
    assert 'None adds no children' in w.sibling_own_checkbox.toolTip()
    assert 'same descendant rule' in w.descendant_rule_combo.toolTip()
    for text in (EASY, COMPLEX):
        plain = ' '.join(text.split())
        assert 'Nachfahrenregel' in plain and 'eigene geschwister' in plain.lower()
        assert 'keine Kinder' in plain and 'Töchter' in plain and 'Söhne' in plain
    for text in (EASY_EN, COMPLEX_EN):
        plain = ' '.join(text.split())
        assert 'descendant rule' in plain and 'own siblings' in plain
        assert 'no children' in plain and 'daughters' in plain and 'sons' in plain
