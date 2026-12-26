from copy import deepcopy

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QDialog, QHeaderView

import main
from genealogy.siblings import SiblingSettings, calculate_siblings
from genealogy.side_lines import SideLineResult
from genealogy.start_rules import StartPersonRules, calculate_multiple_start_persons
from genealogy.layout_model import LayoutInput, LayoutNode, LayoutRect, LayoutResult
from test_relationship_view import global_document, window


def test_start_people_columns_and_selection_after_adding_and_removing(window):
    doc = global_document()
    doc.people['a'].name = 'Anna /Beispiel/'
    doc.people['a'].birth_date = 'ABT 1901'
    window._apply_document(doc, None, ['a'], {'c': {'ancestors': 'X'}})
    table = window.selected_list
    assert [table.horizontalHeaderItem(i).text() for i in range(3)] == ['Name', 'Geburtsjahr', 'ID']
    assert [table.item(0, i).text() for i in range(3)] == ['Anna Beispiel', '1901', 'a']
    header = table.horizontalHeader()
    assert header.sectionsMovable() and header.isFirstSectionMovable()
    header.moveSection(0, 2)
    assert [header.logicalIndex(i) for i in range(3)] == [1, 2, 0]
    assert all(header.sectionResizeMode(i) == QHeaderView.Interactive for i in range(3))
    window.resize(1450, 1000)
    window.show()
    QTest.qWait(20)
    table.horizontalScrollBar().setValue(0)
    initial_width = header.sectionSize(1)
    edge = QPoint(header.sectionViewportPosition(1) + initial_width - 1, header.height() // 2)
    QTest.mousePress(header.viewport(), Qt.LeftButton, pos=edge)
    QTest.mouseMove(header.viewport(), edge + QPoint(25, 0))
    QTest.mouseRelease(header.viewport(), Qt.LeftButton, pos=edge + QPoint(25, 0))
    assert header.sectionSize(1) > initial_width
    window.add_start_people(['b', 'c'])
    assert table.item(1, 1).text() == ''
    window.start_rules['c']['ancestors'] = 'X'
    table.setCurrentCell(1, 2)
    window.remove_selected_person()
    assert window.selected_ids == ['a', 'c']
    assert table.currentRow() == 1 and table.item(1, 2).text() == 'c'
    assert window.ancestor_rule_combo.currentData() == 'X'
    window._set_language('en', persist=False)
    assert table.horizontalHeaderItem(1).text() == 'Year of birth'
    assert [header.logicalIndex(i) for i in range(3)] == [1, 2, 0]
    assert table.item(0, 0).text() == 'Anna Beispiel'


def test_search_enlarges_results_and_restores_state_and_division(window):
    w = window
    w._apply_document(global_document(), None, ['a'])
    w.resize(1450, 1000)
    w.show()
    w.search_fields['given'].setText('a')
    w.table.setCurrentIndex(w.proxy.index(0, 0))
    w.table.setColumnWidth(1, 260)
    QTest.qWait(50)
    sizes = w.search_relationship_splitter.sizes()
    height = w.table.height()
    current = w._current_person()
    count = w.proxy.rowCount()
    QTest.mouseClick(w.search_panel.maximize_button, Qt.LeftButton)
    QTest.qWait(30)
    assert w.table.height() > height + 100
    assert not w.relationship_group.isVisible()
    assert w.table.isVisible() and w.selected_list.isVisible()
    assert w.search_fields['given'].text() == 'a'
    assert w.proxy.rowCount() == count and w._current_person() == current
    assert w.table.columnWidth(1) == 260
    w._set_language('en', persist=False)
    assert w.search_panel.maximize_button.toolTip() == 'Restore the previous size of Person search'
    QTest.mouseClick(w.search_panel.maximize_button, Qt.LeftButton)
    QTest.qWait(30)
    assert w.relationship_group.isVisible()
    assert all(abs(a-b) < 10 for a,b in zip(sizes, w.search_relationship_splitter.sizes()))
    assert w._current_person() == current


def test_search_collapse_and_maximize_interoperate(window):
    w = window
    w.resize(1450, 1000)
    w.show()
    QTest.qWait(30)
    original = w.search_relationship_splitter.sizes()
    w.search_panel.collapse_button.click()
    w.search_panel.maximize_button.click()
    QTest.qWait(30)
    assert w.table.isVisible()
    assert not w.search_panel.collapse_button.isChecked()
    assert not w.relationship_group.isVisible()
    w.search_panel.collapse_button.click()
    QTest.qWait(30)
    assert not w.search_panel.maximize_button.isChecked()
    assert w.relationship_group.isVisible()
    assert not w.table.isVisible()
    w.search_panel.collapse_button.click()
    QTest.qWait(30)
    assert all(abs(a-b) < 10 for a,b in zip(original, w.search_relationship_splitter.sizes()))


@pytest.mark.parametrize('entry', ['search', 'kinship', 'analysis', 'results'])
def test_details_add_from_all_parent_chains_without_recalculation(window, monkeypatch, entry):
    w = window
    doc = global_document()
    before_doc = deepcopy(doc)
    w._apply_document(doc, None, ['a'])
    w.start_rules['a']['ancestor_depth'] = 3
    old_rule = dict(w.start_rules['a'])
    def unexpected(*args):
        raise AssertionError('Adding a starting person must not recalculate')
    monkeypatch.setattr(w, 'calculate_start_rules', unexpected)
    dialogs = []
    def inspect(dialog):
        dialogs.append(dialog)
        assert dialog.add_start_button.isEnabled()
        dialog.add_start_button.click()
        assert not dialog.add_start_button.isEnabled()
        dialog.add_start_button.click()
        return 0
    monkeypatch.setattr(main.PersonDetailDialog, 'exec', inspect)
    if entry == 'search':
        w.search_fields['xref'].setText('unrelated')
        w.table.setCurrentIndex(w.proxy.index(0, 0))
        w.open_current_person_details()
    elif entry == 'kinship':
        w._kinship_graph_person_details('unrelated')
    elif entry == 'analysis':
        w.ancestry_panel.person_details('unrelated', w.ancestry_panel.pages['implex']['widget'])
    else:
        result = calculate_multiple_start_persons(doc, [StartPersonRules('a')])
        siblings = calculate_siblings(doc, result, SiblingSettings())
        parent = main.CalculationResultsDialog(doc, result, siblings, SideLineResult(), '', w)
        parent._preview_person_details('unrelated')
        parent.close()
    assert len(dialogs) == 1
    assert w.selected_ids == ['a', 'unrelated']
    assert w.start_rules['a'] == old_rule
    assert w.start_rules['unrelated'] == main._START_RULE_DEFAULTS
    assert w.selected_list.count() == 2
    assert w.calculate_button.isEnabled()
    assert doc == before_doc
    dialogs[0].close()


def test_existing_start_and_stale_document_cannot_add_duplicate_or_wrong_person(window):
    w = window
    doc = global_document()
    w._apply_document(doc, None, ['a'])
    nested = QDialog(w)
    existing = main.PersonDetailDialog(doc, doc.people['a'], nested)
    assert not existing.add_start_button.isEnabled()
    existing._add_as_start_person()
    assert w.selected_ids == ['a']
    other = main.PersonDetailDialog(doc, doc.people['unrelated'], nested)
    w.doc = global_document()
    other._add_as_start_person()
    assert w.selected_ids == ['a']
    assert not other.add_start_button.isEnabled()
    other.close()
    existing.close()
    nested.close()


def test_person_add_caption_and_tooltip_in_english(window):
    w = window
    doc = global_document()
    w._apply_document(doc, None, ['a'])
    w._set_language('en', persist=False)
    dialog = main.PersonDetailDialog(doc, doc.people['unrelated'], w)
    assert dialog.add_start_button.text() == 'Add to starting people'
    assert 'default rules' in dialog.add_start_button.toolTip()
    dialog.add_start_button.click()
    assert dialog.add_start_button.text() == 'Already selected as a starting person'
    dialog.close()


def test_adding_from_person_details_keeps_current_embedded_diagram(window):
    w = window
    doc = global_document()
    w._apply_document(doc, None, ['a'])
    layout = LayoutInput((LayoutNode('unrelated', 'Unrelated'),), ())
    geometry = LayoutResult((('unrelated', LayoutRect(0, 0, 120, 52)),), (), 150, 100)
    viewer = main.LayoutPreviewDialog(layout, geometry, w.kinship_graph_page, embedded=True)
    w._kinship_graph_viewer = viewer
    w.kinship_graph_layout.addWidget(viewer)
    w.kinship_content_stack.setCurrentIndex(1)
    dialog = main.PersonDetailDialog(doc, doc.people['unrelated'], viewer)
    dialog.add_start_button.click()
    QApplication.processEvents()
    assert w.selected_ids == ['a', 'unrelated']
    assert w.kinship_content_stack.currentIndex() == 1
    assert w._kinship_graph_viewer is viewer
    assert viewer.geometry is geometry
    assert not dialog.add_start_button.isEnabled()
    dialog.close()
