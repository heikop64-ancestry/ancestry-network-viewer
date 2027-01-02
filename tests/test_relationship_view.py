import os
from copy import deepcopy

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from gedcom.model import Family, GedcomDocument, Person
from genealogy.kinship import KinshipIndex
from i18n import set_language
from main import MainWindow
from test_kinship_navigation import relatives_document
from test_language_ui import Settings


def global_document():
    # AB's nearest ancestor is G, BC's is Z; the whole group shares older X/Y.
    doc = GedcomDocument()
    def family(key, father, mother, children):
        for pid in (father, mother, *children):
            if pid is not None:
                doc.people.setdefault(pid, Person(pid, name=pid))
        doc.families[key] = Family(key, husband_xref=father,
                                   wife_xref=mother, child_xrefs=children)
    family('aL', 'L', None, ['a'])
    family('bM', 'M', None, ['b'])
    family('cN', 'N', None, ['c'])
    family('G', 'G', None, ['L', 'M'])
    family('Z', 'Z', None, ['M', 'N'])
    family('XY', 'X', 'Y', ['G', 'Z'])
    family('old', 'Older', None, ['X'])
    family('eL', 'L', None, ['e'])
    doc.people['unrelated'] = Person('unrelated', name='Unrelated')
    return doc


@pytest.fixture
def window(monkeypatch):
    app = QApplication.instance() or QApplication([])
    QFontDatabase.addApplicationFont('C:/Windows/Fonts/arial.ttf')
    app.setFont(QFont('Arial', 10))
    settings = Settings()
    monkeypatch.setattr(MainWindow, '_last_project_settings', lambda self: settings)
    w = MainWindow()
    yield w
    w.close()
    w.deleteLater()
    app.processEvents()
    set_language('de')


def test_full_ancestry_intersection_precedes_nearest_selection():
    index = KinshipIndex(global_document())
    assert index.nearest('a', 'b') == ('G',)
    assert index.nearest('b', 'c') == ('Z',)
    assert index.nearest_all(('a', 'b', 'c')) == ('X', 'Y')
    assert index.generation_ancestors_all(('a', 'b', 'c'), 1) == ('Older',)
    assert index.maximum_generation_offset_all(('a', 'b', 'c')) == 1
    assert list(index.ancestor_groups(('a', 'b', 'c'), ('X', 'Y'))) == [('X', 'Y')]
    assert index.nearest_all(('a', 'b', 'unrelated')) == ()


@pytest.mark.parametrize('view', ['text', 'table'])
def test_show_comparison_partners_in_relationships(window, view):
    doc = global_document()
    doc.people['b'].name = 'Vergleich B'
    doc.people['e'].name = 'Partnerin E'
    doc.people['e'].sex = 'F'
    doc.people['unrelated'].name = 'Partner C'
    doc.families['b-partnership'] = Family('b-partnership', husband_xref='b', wife_xref='e')
    doc.families['c-partnership'] = Family('c-partnership', husband_xref='c', wife_xref='unrelated')
    window._apply_document(doc, None, ['a', 'b', 'c'])
    window.kinship_result_view.setCurrentIndex(window.kinship_result_view.findData(view))
    assert 'Partnerin E' not in window.start_person_info.toPlainText()
    window.kinship_show_partners.setChecked(True)
    text = window.start_person_info.toPlainText()
    assert 'Ehepartner' in text and 'DNA-Gleichheit' not in text
    assert 'Partnerin E' in text and 'Schwester' in text
    assert 'Partner C' in text
    assert text.index('Vergleich B') < text.index('Partnerin E') < text.index('Partner C')
    assert 'href="kinship-graph:' in window.start_person_info.toHtml()
    window.kinship_show_dna.setChecked(True)
    text = window.start_person_info.toPlainText()
    assert 'DNA-Gleichheit der Ehe / %' in text and 'DNA-Gleichheit (Partner)' in text
    window.show_kinship_path.setChecked(True)
    window.kinship_compare_combo.setCurrentIndex(window.kinship_compare_combo.findData('b'))
    text = window.start_person_info.toPlainText()
    assert 'Partnerin E' in text and 'Partner C' not in text
    window.kinship_show_partners.setChecked(False)
    text = window.start_person_info.toPlainText()
    assert 'Partnerin E' not in text and 'DNA-Gleichheit (Partner)' not in text and 'DNA-Gleichheit' in text


def test_independent_groups_do_not_count_every_older_ancestor():
    index = KinshipIndex(relatives_document())
    assert index.independent_ancestor_groups(('a', 'b')) == (('P1', 'P2'), ('Q1', 'Q2'))
    # Grand/Top/Oldest are continuations of the existing branch, not extra groups.
    assert not any('Grand' in group for group in index.independent_ancestor_groups(('a', 'b')))
    assert len(index.independent_ancestor_groups(('b', 'c'))) == 1


def test_comparison_only_filters_the_list_and_survives_language_switch(window):
    w = window
    w.kinship_result_view.setCurrentIndex(w.kinship_result_view.findData('text'))
    w._apply_document(global_document(), None, ['a', 'b', 'c', 'e'])
    assert w.kinship_compare_combo.count() == 4  # All plus the three unmarked people
    assert not w.kinship_compare_combo.isEnabled()
    assert not w.kinship_all_checkbox.isEnabled()
    w.show_kinship_path.setChecked(True)
    rules = deepcopy(w.start_rules)
    ids = list(w.selected_ids)
    mrca = (w.mrca_enabled, w.mrca_mode, w.mrca_only_common_to_all)
    w._project_dirty = False
    w.kinship_compare_combo.setCurrentIndex(w.kinship_compare_combo.findData('b'))
    w.kinship_older_button.click()
    text = w.start_person_info.toPlainText()
    assert 'b →' in text and 'c →' not in text and 'e →' not in text
    w.kinship_all_checkbox.setChecked(True)
    w.kinship_matrix_checkbox.setChecked(True)
    w.kinship_older_button.click()
    assert w.kinship_compare_combo.isEnabled()
    text = w.start_person_info.toPlainText()
    assert 'Gemeinsames Vorfahrenpaar:\nX\nY' in text
    assert 'Weg zur Startperson a:' in text and 'Weg zur Startperson b:' in text
    assert 'Weg zur Startperson c:' not in text and 'Weg zur Startperson e:' not in text
    assert 'Ermittelt für 4 Startpersonen · angezeigte Wege: 2' in text
    assert text.count('Gemeinsames Vorfahrenpaar:') == 1
    w._set_language('en', persist=False)
    assert w.kinship_compare_combo.currentData() == 'b'
    assert w.kinship_compare_combo.itemText(0) == 'All'
    assert w.kinship_compare_combo.toolTip().startswith('All displays paths')
    assert w.relationship_group.title() == 'Highlighted starting person – Relationships'
    assert 'Calculated for 4 starting people · displayed paths: 2' in w.start_person_info.toPlainText()
    w.kinship_compare_combo.setCurrentIndex(0)
    text = w.start_person_info.toPlainText()
    for pid in ids:
        assert text.count(f'Path to starting person {pid}:') == 1
    assert text.count('Common ancestor couple:') == 1
    w.kinship_older_button.click()
    assert 'Current connection: b → 2nd cousin' in w.start_person_info.toPlainText()
    assert 'Nearest connection: b → 1st cousin' in w.start_person_info.toPlainText()
    assert w.start_person_info.toPlainText() != text
    assert 'Older' not in w.start_person_info.toPlainText()
    assert not w.kinship_older_button.isEnabled()
    assert w.start_rules == rules and w.selected_ids == ids
    assert mrca == (w.mrca_enabled, w.mrca_mode, w.mrca_only_common_to_all)
    assert not w._project_dirty


def test_group_without_common_ancestor_and_selection_updates(window):
    w = window
    w._apply_document(global_document(), None, ['a', 'b', 'unrelated'])
    w.show_kinship_path.setChecked(True)
    w.kinship_compare_combo.setCurrentIndex(w.kinship_compare_combo.findData('b'))
    w.kinship_all_checkbox.setChecked(True)
    assert 'Kein gemeinsamer biologischer Vorfahr aller Startpersonen gefunden.' in w.start_person_info.toPlainText()
    assert w.kinship_compare_combo.isEnabled()
    assert not w.kinship_older_button.isEnabled()
    w.selected_list.setCurrentRow(1)
    assert w.kinship_compare_combo.currentData() is None
    assert w.kinship_compare_combo.findData('b') == -1
    assert w.kinship_compare_combo.findData('a') >= 0
    w.selected_list.setCurrentRow(2)
    w.remove_selected_person()
    w.kinship_all_checkbox.setChecked(True)
    assert 'Kein gemeinsamer biologischer Vorfahr aller Startpersonen gefunden.' not in w.start_person_info.toPlainText()
    w.show_kinship_path.setChecked(False)
    assert not w.kinship_compare_combo.isEnabled()
    assert 'Weg zur Startperson' not in w.start_person_info.toPlainText()
    w.clear_selected_people()
    assert w.kinship_compare_combo.count() == 1
    assert not w.start_person_info.toPlainText()


def test_equivalent_groups_and_duplicate_names_are_distinct(window):
    w = window
    doc = relatives_document()
    doc.people['b'].name = doc.people['c'].name = 'Müller'
    w._apply_document(doc, None, ['a', 'b', 'c'])
    assert '[b]' in w.kinship_compare_combo.itemText(w.kinship_compare_combo.findData('b'))
    assert '[c]' in w.kinship_compare_combo.itemText(w.kinship_compare_combo.findData('c'))
    w.show_kinship_path.setChecked(True)
    w.kinship_all_checkbox.setChecked(True)
    w.kinship_older_button.click()
    assert w.start_person_info.toPlainText().count('Gemeinsames Vorfahrenpaar\nVerwandtschaft') == 1
    w.kinship_equivalent_checkbox.setChecked(True)
    assert w.start_person_info.toPlainText().count('Gemeinsames Vorfahrenpaar\nVerwandtschaft') == 2
    assert w.start_person_info.toPlainText().count('Weg zur Startperson a:') == 2
    w.kinship_compare_combo.setCurrentIndex(w.kinship_compare_combo.findData('b'))
    assert w.start_person_info.toPlainText().count('Weg zur Startperson Müller:') == 2
    assert w.start_person_info.toPlainText().count('Gemeinsames Vorfahrenpaar\nVerwandtschaft') == 2


def test_controls_use_two_columns_and_search_width_can_be_dragged(window):
    w = window
    grid = w.kinship_controls
    assert grid.getItemPosition(grid.indexOf(w.show_kinship_path))[:2] == (0, 0)
    assert grid.getItemPosition(grid.indexOf(w.kinship_equivalent_checkbox))[:2] == (1, 0)
    assert grid.itemAtPosition(1, 1).layout().indexOf(w.kinship_connection_counter) >= 0
    assert grid.itemAtPosition(2, 0).widget() is w.kinship_matrix_checkbox
    assert grid.itemAtPosition(2, 1).layout().indexOf(w.kinship_level_limit_combo) >= 0
    assert grid.itemAtPosition(3, 1).widget() is w.kinship_compare_combo
    assert grid.itemAtPosition(4, 0).widget() is w.kinship_show_inbreeding
    assert grid.itemAtPosition(5, 0).widget() is w.kinship_show_partners
    assert grid.itemAtPosition(6, 1).widget() is w.kinship_all_checkbox
    w.resize(1600, 950)
    w.show()
    QTest.qWait(50)
    handle = w.workspace_splitter.handle(1)
    previous = w.search_panel.width()
    pos = handle.rect().center()
    QTest.mousePress(handle, Qt.LeftButton, pos=pos)
    QTest.mouseMove(handle, pos - QPoint(140, 0))
    QTest.mouseRelease(handle, Qt.LeftButton, pos=handle.rect().center())
    QApplication.processEvents()
    assert w.search_panel.width() < previous - 70
    previous = w.search_panel.width()
    pos = handle.rect().center()
    QTest.mousePress(handle, Qt.LeftButton, pos=pos)
    QTest.mouseMove(handle, pos + QPoint(140, 0))
    QTest.mouseRelease(handle, Qt.LeftButton, pos=handle.rect().center())
    QApplication.processEvents()
    assert w.search_panel.width() > previous + 70


def test_search_collapse_includes_results_and_preserves_filters_and_selection(window):
    w = window
    doc = global_document()
    w._apply_document(doc, None, ['a', 'b', 'c'])
    w.resize(1450, 1000)
    w.show()
    w.search_fields['given'].setText('a')
    w.table.setCurrentIndex(w.proxy.index(0, 0))
    w.table.setColumnWidth(1, 260)
    QTest.qWait(50)
    selected_person = w._current_person()
    count = w.proxy.rowCount()
    old_height = w.search_panel.height()
    old_relationship_height = w.relationship_group.height()
    button = w.search_panel.collapse_button
    QTest.mouseClick(button, Qt.LeftButton)
    QTest.qWait(30)
    assert w.search_panel.height() < 60
    assert w.relationship_group.height() > old_relationship_height + 100
    assert not w.search_panel.content.isVisible()
    assert not w.table.isVisible() and not w.add_button.isVisible() and not w.details_button.isVisible()
    assert button.isVisible() and button.isChecked()
    assert w.proxy.rowCount() == count
    assert w._current_person() == selected_person
    assert w.search_fields['given'].text() == 'a'
    w._set_language('en', persist=False)
    assert w.search_panel.title() == 'Person search'
    assert button.toolTip() == 'Expand search area'
    assert button.accessibleName() == 'Expand search area'
    assert button.isChecked()
    QTest.mouseClick(button, Qt.LeftButton)
    QTest.qWait(30)
    assert abs(w.search_panel.height() - old_height) < 10
    assert w.search_panel.content.isVisible() and w.table.isVisible()
    assert w.add_button.isVisible() and w.details_button.isVisible()
    assert w.table.columnWidth(1) == 260
    assert w._current_person() == selected_person
    assert w.search_fields['given'].text() == 'a'
    assert w.proxy.rowCount() == count
    assert button.toolTip() == 'Collapse search area including results'
