from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest

import main
from gedcom.model import Person
from genealogy.pedigree_format import pedigree_percentage
from genealogy.pedigree_relatedness import PedigreeRelatedness, pedigree_inbreeding
from test_ancestry_analysis import collapsed_document
from test_ancestry_tabs import activate, wait_until
from test_relative_search import document, family
from test_relative_search_panel import FakeTask
from test_relationship_view import window


def test_batch_uses_all_parental_paths_and_distinguishes_zero_from_unknown():
    doc = collapsed_document()
    assert pedigree_inbreeding(doc, ['s', 'a', 'b', 'P1']) == {
        's': PedigreeRelatedness(0.125),  # Both independent first-cousin lines.
        'a': PedigreeRelatedness(0),
        'b': PedigreeRelatedness(0),
        'P1': None,
    }
    family(doc, 'other-parent', 'other-father', None, ['a'])
    family(doc, 'cycle', 'cycle-person', None, ['cycle-person'])
    assert pedigree_inbreeding(doc, ['s', 'a', 'b', 'cycle-person']) == {
        's': PedigreeRelatedness(0.0625, partial=True),
        'a': None,
        'b': PedigreeRelatedness(0),
        'cycle-person': None,
    }


def test_relationship_checkbox_includes_people_along_the_visible_path(window):
    window._apply_document(collapsed_document(), None, ['s', 'a'])
    assert 'Inzuchtkoeffizient' not in window.start_person_info.toPlainText()
    window.kinship_show_inbreeding.setChecked(True)
    window.show_kinship_path.setChecked(True)
    window.kinship_older_button.click()
    wait_until(lambda: 'Inzuchtkoeffizient: 12,5 %' in window.start_person_info.toPlainText())
    text = window.start_person_info.toPlainText()
    assert 'a · Inzuchtkoeffizient: 0,0 %' in text
    window._set_language('en', persist=False)
    assert window.kinship_show_inbreeding.text() == 'Show inbreeding coefficient'
    assert 'Inbreeding coefficient: 12.5%' in window.start_person_info.toPlainText()
    window.kinship_show_inbreeding.setChecked(False)
    assert 'Inbreeding coefficient' not in window.start_person_info.toPlainText()


def test_layout_precision_reformats_existing_f_and_dna_without_changing_values(window):
    from test_relationship_view import global_document

    w = window
    doc = global_document()
    doc.families['Z'].child_xrefs.remove('M')
    w._apply_document(doc, None, ['a', 'b'])
    w.kinship_show_dna.setChecked(True)
    coefficient = PedigreeRelatedness(0.123456)
    w.model.set_inbreeding({'a': coefficient})
    row = next(i for i, person in enumerate(w.model.people) if person.xref == 'a')
    cell = w.model.index(row, w.model.INBREEDING_COLUMN)
    actions = {action.data(): action for action in w.pedigree_precision_group.actions()}
    assert set(actions) == {0, 1, 2, 3, 4} and actions[3].isChecked()
    assert cell.data() == '12,346 %'
    assert '6,25 %' in w.start_person_info.toPlainText()
    expected = ('12 %', '12,3 %', '12,35 %', '12,346 %', '12,3456 %')
    for places, caption in enumerate(expected):
        actions[places].trigger()
        assert actions[places].isChecked()
        assert cell.data() == caption and cell.data(Qt.UserRole) == coefficient.coefficient
        assert w._last_project_settings().value('pedigree_decimal_places') == places
        assert pedigree_percentage(PedigreeRelatedness(0)) == ('0,0 %' if places else '0 %')
        assert pedigree_percentage(None) == 'n/a'
        if places == 0:
            assert '6 %' in w.start_person_info.toPlainText()
    actions[3].trigger()


def test_relative_search_displays_result_coefficients_independently_of_dna_sort(window):
    doc = document()
    family(doc, 'cousin-couple', 's', 'female-cousin', ['child'])
    doc.people['child'].sex = 'F'
    window._apply_document(doc, None, ['s'])
    panel = window.relative_search_panel
    window.relationship_tabs.setCurrentWidget(panel)
    panel.result_view.setCurrentIndex(panel.result_view.findData('text'))
    panel.kind.setCurrentIndex(panel.kind.findData('daughter'))
    panel.calculate_button.click()
    wait_until(lambda: panel._hits is not None)
    panel.show_inbreeding.setChecked(True)
    wait_until(lambda: 'Inzuchtkoeffizient: 6,25 %' in panel.results.toPlainText())
    assert 'Inzuchtkoeffizient: 0,0 %' in panel.start_label.text()
    assert not panel.sort_order.model().item(panel.sort_order.findData('dna')).isEnabled()
    panel.show_inbreeding.setChecked(False)
    assert 'Inzuchtkoeffizient' not in panel.results.toPlainText()


def test_selected_circle_coefficient_list_contains_every_person_once(window):
    doc = collapsed_document()
    window._apply_document(doc, None, ['s'])
    panel, ctx = activate(window, 'circles')
    root = ctx['tree'].topLevelItem(0)
    wait_until(lambda: panel._inbreeding._task is None)
    pair = root.data(0, Qt.UserRole)
    assert ctx['tree'].headerItem().text(3) == 'F / %'
    assert ctx['tree'].header().logicalIndex(1) == 3
    assert root.text(3) == ' / '.join(panel._inbreeding.caption(pid, compact=True, include_unit=False)
                                      for pid in (pair.first, pair.second))
    assert root.text(3) == '0,0 / 0,0'
    root.setExpanded(True)
    wait_until(lambda: bool(panel.circle_cache) and panel._inbreeding._task is None)
    selected = ctx['tree'].currentItem()
    circle = selected.data(0, Qt.UserRole)
    assert selected.text(3) == ' / '.join(panel._inbreeding.caption(pid, compact=True, include_unit=False)
                                          for pid in circle.ancestors)
    people = {*circle.pair, *circle.ancestors, *(pid for path in circle.paths for pid in path)}
    lines = ctx['circle_coefficients'].toPlainText().strip().splitlines()
    assert lines[:2] == ['Person', 'F / %']
    assert len(lines[2:]) == 2 * len(people)
    assert set(lines[2::2]) == people
    assert '0,0' in lines
    assert 'n/a' in lines

    window.resize(1600, 950)
    window.show()
    window.relationship_group.maximize_button.setChecked(True)
    QTest.qWait(50)

    def enlarge_with_mouse(browser, dy):
        handle = browser.parentWidget().handle(1)
        wait_until(handle.isVisible)
        original_height = browser.height()
        pos = handle.rect().center()
        QTest.mousePress(handle, Qt.LeftButton, pos=pos)
        QTest.mouseMove(handle, pos + QPoint(0, dy))
        QTest.mouseRelease(handle, Qt.LeftButton, pos=handle.rect().center())
        assert browser.height() >= original_height + 60
        assert browser.height() > 110

    enlarge_with_mouse(ctx['circle_coefficients'], -90)
    list_height = ctx['circle_coefficients'].height()
    ctx['action'].click()
    assert ctx['stack'].currentIndex() == 1
    assert set(ctx['graph_coefficients'].toPlainText().strip().splitlines()) == set(lines)
    enlarge_with_mouse(ctx['graph_coefficients'], 90)
    ctx['stack'].setCurrentIndex(0)
    QTest.qWait(30)
    assert ctx['circle_coefficients'].height() == list_height


def test_person_search_calculates_explicitly_for_the_whole_gedcom(window):
    doc = collapsed_document()
    family(doc, 'other-child', 's', 'b', ['child'])
    doc.people['helper'] = Person('helper', name='Virtual Ancestry')
    column = window.model.INBREEDING_COLUMN
    assert not window.search_inbreeding_button.isEnabled()
    window._apply_document(doc, None, [])
    window.show()
    QTest.qWait(30)
    button = window.search_inbreeding_button
    checkbox = window.notes_only_checkbox
    assert button.width() == button.height() == 26 and button.text() == 'F'
    assert 0 < button.x() - checkbox.geometry().right() < 15
    assert abs(button.geometry().center().y() - checkbox.geometry().center().y()) <= 1
    window.search_fields['given'].setText('Start')
    assert window.search_inbreeding_button.isEnabled()
    assert window.table.isColumnHidden(column)
    assert not window.model.inbreeding and window._search_inbreeding_task is None
    assert window.proxy.rowCount() == 1
    window.search_inbreeding_button.click()
    assert not window.search_inbreeding_button.isEnabled()
    wait_until(lambda: window._search_inbreeding_task is None)
    assert window.search_inbreeding_button.isEnabled()
    assert not window.table.isColumnHidden(column)
    assert window.table.horizontalHeader().visualIndex(column) == window.model.columnCount() - 1
    assert set(window.model.inbreeding) == set(doc.people)
    assert window.model.inbreeding['helper'] is None
    assert all(person.xref != 'helper' for person in window.model.people)
    assert window.proxy.data(window.proxy.index(0, column)) == '12,5 %'
    assert window.search_fields['given'].text() == 'Start'
    window.search_fields['given'].clear()
    for order in (Qt.DescendingOrder, Qt.AscendingOrder):
        window.table.sortByColumn(column, order)
        values = [window.proxy.index(row, column).data(Qt.UserRole) for row in range(window.proxy.rowCount())]
        numeric = [value for value in values if value is not None]
        assert numeric == sorted(numeric, reverse=order == Qt.DescendingOrder)
        assert values[:len(numeric)] == numeric
        assert window.proxy.index(window.proxy.rowCount() - 1, column).data() == 'n/a'
    window._set_language('en', persist=False)
    assert window.model.headerData(column, Qt.Horizontal) == 'Inbreeding coeff.'
    assert button.toolTip().startswith('Calculate inbreeding coefficients for all')
    assert button.accessibleName() == 'Calculate inbreeding coefficients for all'
    window.search_fields['given'].setText('Start')
    assert window.proxy.data(window.proxy.index(0, column)) == '12.5%'


def test_person_search_discards_a_cancelled_job_when_loading_another_document(window, monkeypatch):
    monkeypatch.setattr(main, 'AncestryTask', FakeTask)
    window._apply_document(collapsed_document(), None, [])
    window.search_inbreeding_button.click()
    old = window._search_inbreeding_task
    assert old is not None
    window._apply_document(collapsed_document(), None, [])
    assert old.was_cancelled
    old.succeeded.emit({'s': PedigreeRelatedness(0.125)})
    assert not window.model.inbreeding
    assert window.table.isColumnHidden(window.model.INBREEDING_COLUMN)
    window.search_inbreeding_button.click()
    window._search_inbreeding_task.failed.emit('Test error')
    assert 'Test error' in window.statusBar().currentMessage()
    assert window.search_inbreeding_button.isEnabled()
