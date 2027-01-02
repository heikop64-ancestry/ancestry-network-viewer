from copy import deepcopy

from PySide6.QtCore import QUrl

import main
from gedcom.model import Person
from test_connection_layers import layered_document
from test_relationship_view import global_document, window


def test_next_previous_visit_each_connection_once_and_skip_old_continuations(window):
    w = window
    w._apply_document(layered_document(), None, ['a', 'b'])
    rules = deepcopy(w.start_rules)
    w.show_kinship_path.setChecked(True)
    assert w.kinship_connection_counter.text() == 'Verbindung 0 von 4'
    w.kinship_older_button.click()
    labels = ['MRCA-A', 'MRCA-B', 'MRCA−1', 'MRCA−2']
    contents = []
    for number, label in enumerate(labels, 1):
        assert w.kinship_generation_label.text() == label
        assert w.kinship_connection_counter.text() == f'Verbindung {number} von 4'
        contents.append(w.start_person_info.toPlainText())
        if number < 4:
            assert w.kinship_older_button.isEnabled()
            w.kinship_older_button.click()
    assert len(set(contents)) == 4
    assert not w.kinship_older_button.isEnabled()
    assert 'Ancient' not in contents[-1] and 'Oldest' not in contents[-1]
    for label in reversed(labels[:-1]):
        w.kinship_younger_button.click()
        assert w.kinship_generation_label.text() == label
    w.kinship_younger_button.click()
    assert w.kinship_generation_label.text() == 'Übersicht'
    assert w.kinship_connection_counter.text() == 'Verbindung 0 von 4'
    assert not w.kinship_younger_button.isEnabled()
    assert w.kinship_older_button.isEnabled()
    w.kinship_older_button.click()
    assert w.start_rules == rules
    w._set_language('en', persist=False)
    assert w.kinship_younger_button.text() == 'Previous'
    assert w.kinship_older_button.text() == 'Next'
    assert w.kinship_connection_counter.text() == 'Connection 1 of 4'
    assert w.kinship_equivalent_checkbox.text() == 'Show all connections at this level'
    assert w.kinship_generation_label.toolTip().startswith('MRCA−n follows the longer actual path length')
    w.show_kinship_path.setChecked(False)
    w.show_kinship_path.setChecked(True)
    assert w.kinship_connection_counter.text() == 'Connection 0 of 4'


def test_combined_level_view_shows_alternatives_and_remembers_individual_choice(window):
    w = window
    w._apply_document(layered_document(), None, ['a', 'b'])
    w.show_kinship_path.setChecked(True)
    w.kinship_older_button.click()
    w.kinship_older_button.click()
    assert w.kinship_generation_label.text() == 'MRCA-B'
    w.kinship_equivalent_checkbox.setChecked(True)
    assert w.kinship_generation_label.text() == 'MRCA'
    assert w.kinship_connection_counter.text() == 'Ebene 1 von 3'
    text = w.start_person_info.toPlainText()
    assert text.count('Gemeinsames Elternpaar:') == 2
    assert 'MRCA-A' in text and 'MRCA-B' in text
    w.kinship_older_button.click()
    assert w.kinship_generation_label.text() == 'MRCA−1'
    assert 'Gemeinsames Elternpaar:\nP1\nP2' not in w.start_person_info.toPlainText()
    w.kinship_older_button.click()
    assert w.kinship_connection_counter.text() == 'Ebene 3 von 3'
    assert not w.kinship_older_button.isEnabled()
    w.kinship_equivalent_checkbox.setChecked(False)
    assert w.kinship_generation_label.text() == 'MRCA-B'
    assert w.kinship_connection_counter.text() == 'Verbindung 2 von 4'


def test_comparison_filters_have_their_own_positions_and_no_empty_navigation(window):
    w = window
    doc = layered_document()
    doc.people['unrelated'] = Person('unrelated', name='Unrelated')
    w._apply_document(doc, None, ['a', 'b', 'unrelated'])
    w.show_kinship_path.setChecked(True)
    w.kinship_older_button.click()
    w.kinship_older_button.click()
    assert w.kinship_connection_counter.text() == 'Verbindung 2 von 4'
    w.kinship_compare_combo.setCurrentIndex(w.kinship_compare_combo.findData('b'))
    assert w.kinship_connection_counter.text() == 'Verbindung 0 von 4'
    w.kinship_older_button.click()
    w.kinship_older_button.click()
    w.kinship_compare_combo.setCurrentIndex(w.kinship_compare_combo.findData('unrelated'))
    assert w.kinship_connection_counter.text() == 'Keine Verbindung'
    assert not w.kinship_older_button.isEnabled() and not w.kinship_younger_button.isEnabled()
    w.kinship_compare_combo.setCurrentIndex(w.kinship_compare_combo.findData('b'))
    assert w.kinship_generation_label.text() == 'MRCA-B'
    w.kinship_compare_combo.setCurrentIndex(0)
    assert w.kinship_connection_counter.text() == 'Verbindung 2 von 4'


def test_all_start_navigation_uses_full_selection_while_filtering_only_the_list(window):
    w = window
    w._apply_document(global_document(), None, ['a', 'b', 'c'])
    w.show_kinship_path.setChecked(True)
    w.kinship_all_checkbox.setChecked(True)
    w.kinship_matrix_checkbox.setChecked(True)
    assert w.kinship_connection_counter.text() == 'Verbindung 0 von 2'
    assert w.kinship_older_button.isEnabled()
    w.kinship_older_button.click()
    for other in ('b', 'c'):
        w.kinship_compare_combo.setCurrentIndex(w.kinship_compare_combo.findData(other))
        assert w.kinship_connection_counter.text() == 'Verbindung 1 von 2'
        assert 'Gemeinsames Elternpaar:\nX\nY' in w.start_person_info.toPlainText()
        assert 'Older' not in w.start_person_info.toPlainText()


def test_overview_pages_list_degrees_and_links_jump_to_exact_connection(window, monkeypatch):
    monkeypatch.setattr(main, '_KINSHIP_OVERVIEW_PAGE_SIZE', 2)
    w = window
    w._apply_document(layered_document(), None, ['a', 'b'])
    w.show_kinship_path.setChecked(True)
    assert w.kinship_connection_counter.text() == 'Verbindung 0 von 4'
    assert 'Seite 1 von 2' in w.start_person_info.toPlainText()
    assert 'Gemeinsames Elternpaar' not in w.start_person_info.toPlainText()
    assert 'kinship-graph:' not in w.start_person_info.toHtml()
    assert w.start_person_info.toHtml().count('href="kinship-connection:') == 2
    w.start_person_info.anchorClicked.emit(QUrl('kinship-overview-page:1'))
    assert 'Seite 2 von 2' in w.start_person_info.toPlainText()
    entry = w._kinship_view_catalog(('a', 'b'))[2]
    degree = w._kinship_index.describe_path_connection('a', 'b', w.doc.people['b'].sex, entry)
    assert degree in w.start_person_info.toPlainText()
    w.start_person_info.anchorClicked.emit(QUrl('kinship-connection:0'))
    assert w.kinship_connection_counter.text() == 'Verbindung 3 von 4'
    assert w.kinship_generation_label.text() == 'MRCA−1'
    assert 'kinship-graph:' in w.start_person_info.toHtml()
    w.kinship_overview_button.click()
    assert 'Seite 2 von 2' in w.start_person_info.toPlainText()
    w._set_language('en', persist=False)
    assert w.kinship_overview_button.text() == 'Overview'
    assert w.kinship_connection_counter.text() == 'Connection 0 of 4'
    assert 'Connection overview' in w.start_person_info.toPlainText()


def test_selectable_relationship_list_keeps_overview_links_and_text_spacing(window):
    w = window
    w._apply_document(layered_document(), None, ['a', 'b'])
    w.show_kinship_path.setChecked(True)
    w.kinship_result_view.setCurrentIndex(w.kinship_result_view.findData('table'))
    text = w.start_person_info.toPlainText()
    assert 'Vergleichsperson\nVerwandtschaft\nGemeinsame Vorfahren' in text
    assert len(w._kinship_overview_links) == 4
    w.start_person_info.anchorClicked.emit(QUrl('kinship-connection:0'))
    text = w.start_person_info.toPlainText()
    assert 'Abschnitt\nPersonen' in text
    assert 'Gemeinsames Elternpaar' in text
    assert 'href="kinship-graph:' in w.start_person_info.toHtml()

    w.kinship_result_view.setCurrentIndex(w.kinship_result_view.findData('text'))
    text = w.start_person_info.toPlainText()
    assert 'Grafik dieser Verbindung anzeigen\n\n' in text
    assert '\nGemeinsames Elternpaar:\n' in text
    assert w.start_person_info._rendered_html.count('<hr width="100%">') == 2
    assert w.kinship_connection_counter.text() == 'Verbindung 1 von 4'


def test_overview_link_picks_exact_all_start_path_from_combined_view(window):
    w = window
    w._apply_document(global_document(), None, ['a', 'b', 'c'])
    w.show_kinship_path.setChecked(True)
    w.kinship_all_checkbox.setChecked(True)
    w.kinship_matrix_checkbox.setChecked(True)
    w.kinship_equivalent_checkbox.setChecked(True)
    assert w.kinship_connection_counter.text() == 'Ebene 0 von 1'
    w.start_person_info.anchorClicked.emit(QUrl('kinship-connection:3'))
    assert w.kinship_compare_combo.currentData() == 'c'
    assert w.kinship_all_checkbox.isChecked()
    assert not w.kinship_equivalent_checkbox.isChecked()
    assert w.kinship_connection_counter.text() == 'Verbindung 2 von 2'
