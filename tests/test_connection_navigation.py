from copy import deepcopy

from PySide6.QtCore import QPoint, Qt, QUrl
from PySide6.QtGui import QTextCursor, QTextTable
from PySide6.QtTest import QTest
import pytest

import main
from gedcom.model import Family, Person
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
    assert text.count('Gemeinsames Vorfahrenpaar\nVerwandtschaft') == 2
    assert 'MRCA-A' in text and 'MRCA-B' in text
    w.kinship_older_button.click()
    assert w.kinship_generation_label.text() == 'MRCA−1'
    assert 'Gemeinsames Vorfahrenpaar\nVerwandtschaft\nP1\n' not in w.start_person_info.toPlainText()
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
        text = w.start_person_info.toPlainText()
        assert 'Gemeinsames Vorfahrenpaar\nVerwandtschaft\nX\n' in text and '\nY\n' in text
        assert 'Older' not in text


def test_overview_pages_list_degrees_and_links_jump_to_exact_connection(window, monkeypatch):
    monkeypatch.setattr(main, '_KINSHIP_OVERVIEW_PAGE_SIZE', 2)
    w = window
    w._apply_document(layered_document(), None, ['a', 'b'])
    w.show_kinship_path.setChecked(True)
    assert w.kinship_connection_counter.text() == 'Verbindung 0 von 4'
    assert 'Seite 1 von 2' in w.start_person_info.toPlainText()
    assert 'Gemeinsames Vorfahrenpaar' not in w.start_person_info.toPlainText()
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
    assert w.kinship_result_view.currentData() == 'table'
    text = w.start_person_info.toPlainText()
    assert 'Vergleichsperson\nVerwandtschaft\nGemeinsame Vorfahren' in text
    assert len(w._kinship_overview_links) == 4
    w.start_person_info.anchorClicked.emit(QUrl('kinship-connection:0'))
    text = w.start_person_info.toPlainText()
    assert 'Abschnitt' not in text and 'Personen\nVerwandtschaft' in text
    assert 'Gemeinsames Vorfahrenpaar' in text
    assert 'href="kinship-graph:' in w.start_person_info.toHtml()

    w.kinship_result_view.setCurrentIndex(w.kinship_result_view.findData('text'))
    text = w.start_person_info.toPlainText()
    assert 'Grafik dieser Verbindung anzeigen\n\n' in text
    assert '\nGemeinsames Vorfahrenpaar:\n' in text
    assert w.start_person_info._rendered_html.count('<hr width="100%">') == 2
    assert w.kinship_connection_counter.text() == 'Verbindung 1 von 4'


@pytest.mark.parametrize('view', ['text', 'table'])
@pytest.mark.parametrize('all_common', [False, True])
def test_branch_partners_and_dna_are_optional_for_each_path_person(window, view, all_common):
    w = window
    doc = layered_document()
    doc.people['L2'].name = 'Ehepartnerin im Pfad'
    w._apply_document(doc, None, ['a', 'b', 'c'] if all_common else ['a', 'b'])
    w.kinship_compare_combo.setCurrentIndex(w.kinship_compare_combo.findData('b'))
    w.kinship_result_view.setCurrentIndex(w.kinship_result_view.findData(view))
    w.show_kinship_path.setChecked(True)
    w.kinship_all_checkbox.setChecked(all_common)
    w.kinship_older_button.click()
    assert 'Ehepartnerin im Pfad' not in w.start_person_info.toPlainText()
    w.kinship_show_partners.setChecked(True)
    text = w.start_person_info.toPlainText()
    assert 'Ehepartnerin im Pfad' in text and 'DNA-Gleichheit' not in text
    w.kinship_show_dna.setChecked(True)
    text = w.start_person_info.toPlainText()
    assert 'DNA-Gleichheit der Ehe / %' in text and 'DNA-Gleichheit (Partner)' in text and '50 %' in text
    if view == 'text':
        assert '<hr width="100%">' in w.start_person_info._rendered_html
    w.kinship_show_dna.setChecked(False)
    text = w.start_person_info.toPlainText()
    assert 'Ehepartnerin im Pfad' in text and 'DNA-Gleichheit' not in text


@pytest.mark.parametrize('pair', [False, True])
@pytest.mark.parametrize('show_partners', [False, True])
@pytest.mark.parametrize('show_dna', [False, True])
def test_common_ancestor_table_matches_branch_columns(window, pair, show_partners, show_dna):
    w = window
    doc = layered_document() if pair else global_document()
    if not pair:
        doc.people['unrelated'].name = 'Partnerin des Vorfahren'
        doc.families['ancestor-partnership'] = Family('ancestor-partnership', husband_xref='G',
                                                       wife_xref='unrelated')
    w._apply_document(doc, None, ['a', 'b'])
    w.kinship_result_view.setCurrentIndex(w.kinship_result_view.findData('table'))
    w.show_kinship_path.setChecked(True)
    w.kinship_older_button.click()
    w.kinship_show_partners.setChecked(show_partners)
    w.kinship_show_dna.setChecked(show_dna)

    def cells(table, row):
        values = []
        for column in range(table.columns()):
            cell = table.cellAt(row, column)
            cursor = cell.firstCursorPosition()
            cursor.setPosition(cell.lastCursorPosition().position(), QTextCursor.KeepAnchor)
            values.append(cursor.selectedText())
        return values

    document = w.start_person_info.document()
    tables = [frame for frame in document.rootFrame().childFrames()
              if isinstance(frame, QTextTable) and frame.format().headerRowCount()]
    caption = 'Gemeinsames Vorfahrenpaar' if pair else 'Gemeinsamer Vorfahr'
    left, ancestor, right = [
        table for table in tables if cells(table, table.format().headerRowCount() - 1)[0] in ('Personen', caption)
    ]
    headings = cells(ancestor, 0)
    assert headings[0] == caption
    for branch in (left, right):
        assert headings[1:] == cells(branch, 1)[1:]
        assert branch.cellAt(0, 0).columnSpan() == branch.columns()
    for table in (left, ancestor, right):
        assert table.format().border() == 2 and table.format().topMargin() == 4
        top_left = table.cellAt(0, 0).format().toTableCellFormat()
        bottom_right = table.cellAt(table.rows() - 1, table.columns() - 1).format().toTableCellFormat()
        assert (top_left.topBorder(), top_left.leftBorder(), top_left.bottomBorder()) == (2, 2, 1)
        assert (bottom_right.bottomBorder(), bottom_right.rightBorder(), bottom_right.topBorder()) == (2, 2, 1)
    for width in (510, 750):
        document.setTextWidth(width)
        positions = [
            [document.documentLayout().blockBoundingRect(
                table.cellAt(table.rows() - 1, column).firstCursorPosition().block()
            ).left() for column in range(table.columns())]
            for table in (left, ancestor, right)
        ]
        assert positions[0] == positions[1] == positions[2]
    assert 'Abschnitt' not in w.start_person_info.toPlainText()
    assert ('DNA-Gleichheit' in headings) == show_dna
    assert ('Ehepartner' in headings) == show_partners
    assert ('DNA-Gleichheit (Partner)' in headings) == (show_dna and show_partners)
    assert ('DNA-Gleichheit der Ehe / %' in headings) == (show_dna and show_partners)
    if show_partners:
        assert headings[1] == 'Verwandtschaft (Partner)'
    expected_names = ['P1', 'P2'] if pair else ['G']
    assert [cells(ancestor, row)[0] for row in range(1, ancestor.rows())] == expected_names
    first_ancestor = dict(zip(headings, cells(ancestor, 1)))
    assert 'Groß' in first_ancestor['Verwandtschaft']
    if show_partners:
        assert first_ancestor['Ehepartner'] == ('P2' if pair else 'Partnerin des Vorfahren')
        assert first_ancestor['Verwandtschaft (Partner)']
        if show_dna:
            assert first_ancestor['DNA-Gleichheit (Partner)'] == ('25 % (Teilwert)' if pair else '0,0 %')
            assert first_ancestor['DNA-Gleichheit der Ehe / %'] == '0,0'
    if show_dna:
        assert first_ancestor['DNA-Gleichheit'] == ('25 % (Teilwert)' if pair else '25 %')


def test_dragging_a_branch_column_resizes_all_three_tables(window):
    w = window
    w._apply_document(layered_document(), None, ['a', 'b'])
    w.show_kinship_path.setChecked(True)
    w.kinship_older_button.click()
    w.resize(1700, 1000)
    w.show()
    browser = w.start_person_info
    QTest.qWait(20)
    schema = (True, 2)
    left, ancestor, right = browser._resize_tables[schema]
    layout = browser.document().documentLayout()
    header = left.cellAt(1, 1).firstCursorPosition().block()
    bounds = layout.blockBoundingRect(header)
    browser.verticalScrollBar().setValue(max(0, round(bounds.top()) - 25))
    point = QPoint(round(bounds.left() - left.format().cellPadding() - 0.5),
                   round(bounds.center().y()) - browser.verticalScrollBar().value())
    QTest.mousePress(browser.viewport(), Qt.LeftButton, pos=point)
    QTest.mouseMove(browser.viewport(), point + QPoint(40, 0))
    QTest.mouseRelease(browser.viewport(), Qt.LeftButton, pos=point + QPoint(40, 0))
    widths = [item.rawValue() for item in left.format().columnWidthConstraints()]
    assert widths[0] > 50 and widths[1] < 50
    for table in (ancestor, right):
        assert [item.rawValue() for item in table.format().columnWidthConstraints()] == widths
    w.kinship_older_button.click()
    assert all([item.rawValue() for item in table.format().columnWidthConstraints()] == widths
               for table in browser._resize_tables[schema])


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
