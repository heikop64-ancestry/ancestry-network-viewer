"""Depth advice is based on stored paths and never changes network rules."""
from dataclasses import replace

from genealogy.kinship import KinshipIndex
from genealogy.mrca import MRCASettings, calculate_mrca_for_starts
from main import MainWindow
from test_all_relationship_paths import alternate_document
from test_relationship_view import global_document, window
from test_kinship_navigation import relatives_document


def test_actual_unequal_path_depth_instead_of_relative_level_or_shortest_route(window):
    w = window
    doc = alternate_document()
    w._apply_document(doc, None, ['a', 'b'])
    before = w._capture_network_rule_state()
    w.show_kinship_path.setChecked(True)
    w.kinship_matrix_checkbox.setChecked(True)
    w.kinship_older_button.click()
    w.kinship_older_button.click()
    w.kinship_older_button.click()
    entry = w._current_kinship_adoption_candidate()
    assert [len(path) - 1 for path in entry.paths] == [3, 4]
    assert entry.offset == 2  # MRCA−2 is not the required limit −4
    hint = w._kinship_depth_settings_text(entry)
    assert 'Pfadtiefe −4' in hint
    assert 'Auswahlmodus „Alle gemeinsamen Vorfahren“' in hint
    assert 'maximales Gen.-Limit −4' in hint
    assert hint in w.start_person_info.toPlainText()
    assert w._capture_network_rule_state() == before
    assert w.mrca_selected_connection is None
    assert not w.mrca_enabled
    # The suggested limit actually retains the long D/E alternative, whereas
    # the shorter numeric limit loses it despite reaching the same ancestor.
    recommended = calculate_mrca_for_starts(doc, ['a', 'b'],
                                           MRCASettings('all', maximum_generation=-4))
    shorter = calculate_mrca_for_starts(doc, ['a', 'b'],
                                       MRCASettings('all', maximum_generation=-3))
    assert {'D', 'E'} <= recommended.people
    assert 'E' not in shorter.people
    w.kinship_younger_button.click()
    assert 'Pfadtiefe −3' in w.start_person_info.toPlainText()
    assert 'Pfadtiefe −4' not in w.start_person_info.toPlainText()
    assert w._capture_network_rule_state() == before


def test_all_start_hint_counts_hidden_longest_branch(window):
    w = window
    doc = global_document()
    # Give C a longer route, so the two displayed branches alone are insufficient
    # to determine the depth of a connection shared by all three starting people.
    family = doc.families['cN']
    family.child_xrefs = ['middle']
    doc.people['middle'] = replace(doc.people['c'], xref='middle', name='middle')
    doc.families['new'] = replace(family, xref='new', husband_xref='middle',
                                 child_xrefs=['c'])
    w._apply_document(doc, None, ['a', 'b', 'c'])
    w.show_kinship_path.setChecked(True)
    w.kinship_all_checkbox.setChecked(True)
    w.kinship_compare_combo.setCurrentIndex(w.kinship_compare_combo.findData('b'))
    w.kinship_older_button.click()
    entry = w._current_kinship_adoption_candidate()
    depths = {start: len(path) - 1 for start, path in zip(entry.starts, entry.paths)}
    assert depths == {'a': 3, 'b': 3, 'c': 4}
    assert 'maximales Gen.-Limit −4' in w.start_person_info.toPlainText()
    assert 'Weg zur Startperson c:' not in w.start_person_info.toPlainText()
    assert 'Weg zur Startperson b:' in w.start_person_info.toPlainText()


def test_combined_level_has_individual_hints_and_no_hint_without_connection(window):
    w = window
    w._apply_document(relatives_document(), None, ['a', 'b'])
    w.show_kinship_path.setChecked(True)
    w.kinship_equivalent_checkbox.setChecked(True)
    w.kinship_older_button.click()
    entries = w._selected_kinship_connections(('a', 'b'))
    assert len(entries) == 2
    assert w.start_person_info.toPlainText().count('Pfadtiefe −2') == 2
    w.show_kinship_path.setChecked(False)
    assert 'Pfadtiefe' not in w.start_person_info.toPlainText()
    w._apply_document(global_document(), None, ['a', 'unrelated'])
    w.show_kinship_path.setChecked(True)
    assert 'Pfadtiefe' not in w.start_person_info.toPlainText()


def test_out_of_range_is_explicit_and_never_rounded_to_minus_15():
    entry = KinshipIndex(alternate_document()).connection_catalog(('a', 'b'))[0]
    paths = tuple(path[:-1] + tuple(f'p{i}' for i in range(15)) + path[-1:]
                  for path in entry.paths)
    hint = MainWindow._kinship_depth_settings_text(replace(entry, paths=paths))
    assert 'Pfadtiefe −17' in hint
    assert 'Gen.-Limit „Alle“' in hint and 'nicht einstellbar' in hint


def test_hint_and_documentation_are_bilingual(window):
    from help_content import EASY, COMPLEX
    from help_content_en import EASY_EN, COMPLEX_EN
    w = window
    w._apply_document(alternate_document(), None, ['a', 'b'])
    w.show_kinship_path.setChecked(True)
    w.kinship_older_button.click()
    before = w._capture_network_rule_state()
    w._set_language('en', persist=False)
    text = w.start_person_info.toPlainText()
    assert 'Path depth −2' in text
    assert 'Selection mode “All common ancestors”' in text
    assert 'Maximum generation limit −2' in text
    assert w._capture_network_rule_state() == before
    for text in (EASY, COMPLEX):
        assert 'Pfadtiefe' in text
    for text in (EASY_EN, COMPLEX_EN):
        assert 'Path depth' in text
