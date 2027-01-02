from copy import deepcopy
from dataclasses import replace
import time

from PySide6.QtCore import QObject, QPoint, QPointF, QSignalBlocker, Qt, Signal, QUrl
from PySide6.QtGui import QTextCursor, QTextTable
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QStyleOptionViewItem

from clipboard_export import browser_text
from gedcom.model import Person
import main
import relative_search_panel as panel_module
from genealogy.relative_search import RelativeSearchSettings, search_relatives, with_pedigree_relatedness
from genealogy.layout_engine import layout_graph
from genealogy.pedigree_relatedness import PedigreeRelatedness
from test_relative_search import document, family
from test_relationship_view import window


def setup(w, view='text'):
    doc=document()
    w._apply_document(doc,None,['s'])
    p=w.relative_search_panel
    w.relationship_tabs.setCurrentWidget(p)
    assert p.result_view.currentData() == 'table'
    p.result_view.setCurrentIndex(p.result_view.findData(view))
    return doc,p


def choose(p,kind):
    p.kind.setCurrentIndex(p.kind.findData(kind))


def test_controls_keep_generation_separate_from_inclusive_degree_range(window):
    doc,p=setup(window)
    assert p._task is None and p._hits is None
    assert not p.degree.isEnabled() and p.generation.isEnabled()
    assert p.generation_range.isEnabled() and not p.generation_until.isEnabled()
    assert p.generation.itemText(0)=='Opa'
    assert p.generation.itemText(1)=='Uropa'
    assert p.generation.itemText(2)=='Urur-Opa'
    assert p.generation.itemText(3)=='3x ur-Opa'
    assert p.generation.itemText(4)=='4x ur-Opa'
    p.generation_range.setChecked(True)
    p.generation_until.setCurrentIndex(2)
    assert p.generation_label.text() == 'von Stufe:' and p.generation_until.isEnabled()
    assert (p.settings().generation, p.settings().last_generation) == (0, 2)
    p.generation.setCurrentIndex(3)
    assert p.generation_until.currentData() == 3
    p.generation.setCurrentIndex(0)
    choose(p,'uncle')
    assert p.degree.isEnabled() and p.generation.isEnabled()
    assert p.generation.itemText(1)=='Großonkel'
    assert p.generation.itemText(2)=='Urgroßonkel'
    choose(p,'cousin_f')
    assert not p.generation.isEnabled() and p.degree.isEnabled()
    assert not p.generation_until.isEnabled() and not p.generation_range.isEnabled()
    assert p.settings().last_generation == 0
    assert not p.until.isEnabled()
    p.degree.setCurrentIndex(p.degree.findData(4))
    p.range.setChecked(True)
    p.until.setCurrentIndex(p.until.findData(6))
    assert p.degree_label.text()=='von Grad:' and p.until.isEnabled()
    assert (p.settings().first_degree,p.settings().last_degree)==(4,6)
    p.until.setCurrentIndex(0)
    assert p.until.currentData()==4
    p.range.setChecked(False)
    assert p.degree_label.text()=='Grad:' and not p.until.isEnabled()
    assert p.settings().last_degree==4
    assert p._task is None


def test_result_window_displays_both_views_and_copies_spreadsheet_rows(window, monkeypatch):
    doc, panel = setup(window)
    doc.people['cousin'].name = '=Tabellenformel'
    choose(panel, 'cousin_m')
    panel._show_hits(search_relatives(doc, 's', panel.settings()), False)
    panel._controls()
    links = []
    monkeypatch.setattr(panel, '_open_graph', lambda url, *, window=None: links.append((url, window)))
    panel.open_window_button.click()
    detached = panel._result_window
    assert detached.isWindow() and detached.isVisible()
    assert detached.windowFlags() & Qt.WindowMaximizeButtonHint
    assert panel._window_results.toPlainText() == panel.results.toPlainText()
    detached.showMaximized()
    assert detached.isMaximized()
    panel._window_copy.click()
    assert 'Grafik anzeigen' not in QApplication.clipboard().text()
    assert 'Cousin 1. Grades' in QApplication.clipboard().text()

    panel.result_view.setCurrentIndex(panel.result_view.findData('table'))
    table = panel._window_table
    assert table.model().rowCount() == 1 and not table.isColumnHidden(1)
    assert table.isColumnHidden(2)
    index = table.model().index(0, 1)
    option = QStyleOptionViewItem()
    option.font = table.font()
    delegate = table.itemDelegate()
    document = delegate._document(index, option)
    QTest.qWait(110)
    layout = document.documentLayout()
    point = next(QPoint(x, y) for y in range(int(document.size().height()))
                 for x in range(table.columnWidth(1)) if layout.anchorAt(QPointF(x, y)))
    target = table.visualRect(index).topLeft() + point + QPoint(delegate.padding, delegate.padding)
    QTest.mouseClick(table.viewport(), Qt.LeftButton, pos=target)
    assert links == [(QUrl('relative-graph:0'), detached)]
    panel._window_copy.click()
    assert QApplication.clipboard().text().splitlines() == [
        'Gefundene Person\tVerwandtschaft', "'=Tabellenformel\tCousin 1. Grades",
    ]
    panel.copy_button.click()
    assert QApplication.clipboard().text().splitlines()[0] == 'Gefundene Person\tVerwandtschaft'
    detached.close()
    panel.open_window_button.click()
    assert panel._result_window is detached and detached.isVisible()
    panel.shutdown()
    assert not detached.isVisible()


def test_couple_dna_column_requires_dna_option_and_shows_dash_without_partner(window, monkeypatch):
    doc, panel = setup(window, view='table')
    choose(panel, 'cousin_m')
    monkeypatch.setattr(panel_module, 'AncestryTask', FakeTask)
    panel.show_partners.setChecked(True)
    hits = search_relatives(doc, 's', panel.settings())
    panel._show_hits(hits, False)
    panel._task.succeeded.emit({})
    assert all(panel.result_table.isColumnHidden(i) for i in (2, 6, 8))
    panel.calculate_dna.setChecked(True)
    panel._task.succeeded.emit(with_pedigree_relatedness(doc, 's', hits))
    panel._task.succeeded.emit({})
    assert not panel.result_table.isColumnHidden(8)
    assert panel._table_model.index(0, 8).data() == '-'
    panel.show_partners.setChecked(False)
    assert panel.result_table.isColumnHidden(8)


def test_list_headers_resize_and_sort_in_both_windows_and_f_dropdown(window):
    doc, panel = setup(window, view='table')
    sample = search_relatives(doc, 's', RelativeSearchSettings('cousin_m'))[0]
    scores = {
        'Alpha': (0.120123456, 0.020126789),
        'Beta': (0.0201234, 0.12012678),
        'Gamma': (None, None),
    }
    hits = []
    panel._inbreeding.doc = doc
    panel._inbreeding._values['s'] = None
    for pid, (dna, coefficient) in scores.items():
        doc.people[pid] = Person(pid, name=pid, sex='M')
        panel._inbreeding._values[pid] = PedigreeRelatedness(coefficient) if coefficient is not None else None
        hits.append(replace(sample, person_xref=pid, dna_relatedness=PedigreeRelatedness(dna) if dna else None))
    for option in (panel.calculate_dna, panel.show_inbreeding):
        with QSignalBlocker(option):
            option.setChecked(True)
    panel._show_hits(hits, True)
    panel._controls()
    window.resize(1600, 900)
    window.show()
    panel.open_window_button.click()
    QTest.qWait(120)
    panel._result_window.resize(1000, 680)

    def click_header(table, column):
        header = table.horizontalHeader()
        point = QPoint(header.sectionViewportPosition(column) + header.sectionSize(column) // 2, header.height() // 2)
        QTest.mouseClick(header.viewport(), Qt.LeftButton, pos=point)

    def drag_header(table):
        header = table.horizontalHeader()
        old_width = header.sectionSize(0)
        edge = QPoint(header.sectionViewportPosition(0) + old_width - 1, header.height() // 2)
        target = edge + QPoint(40, 0)
        QTest.mousePress(header.viewport(), Qt.LeftButton, pos=edge)
        QTest.mouseMove(header.viewport(), pos=target)
        QTest.mouseRelease(header.viewport(), Qt.LeftButton, pos=target)
        assert header.sectionSize(0) > old_width
        return header.sectionSize(0)

    model = panel.result_table.model()
    assert panel._window_table.model() is model

    def names():
        return tuple(next(pid for pid in scores if pid in model.index(row, 0).data())
                     for row in range(model.rowCount()))

    main_width = drag_header(panel.result_table)
    assert panel._window_table.columnWidth(0) < main_width
    click_header(panel.result_table, 0)
    assert names() == ('Alpha', 'Beta', 'Gamma')
    click_header(panel.result_table, 0)
    assert names() == ('Gamma', 'Beta', 'Alpha')
    detached_width = drag_header(panel._window_table)
    click_header(panel._window_table, 2)
    assert names() == ('Beta', 'Alpha', 'Gamma')
    click_header(panel._window_table, 2)
    assert names() == ('Alpha', 'Beta', 'Gamma')
    assert model.index(0, 2).data() == '12,012 %'
    assert model.index(0, 3).data() == '2,013 %'
    assert model.index(2, 3).data() == 'n/a'
    f_sort = panel.sort_order.findData('inbreeding')
    assert panel.sort_order.model().item(f_sort).isEnabled()
    panel.sort_order.setCurrentIndex(f_sort)
    assert names() == ('Beta', 'Alpha', 'Gamma')
    click_header(panel._window_table, 3)
    assert names() == ('Alpha', 'Beta', 'Gamma')
    click_header(panel._window_table, 3)
    assert names() == ('Beta', 'Alpha', 'Gamma')
    assert panel.result_table.columnWidth(0) == main_width
    assert panel._window_table.columnWidth(0) == detached_width
    panel._window_copy.click()
    lines = QApplication.clipboard().text().splitlines()
    assert lines[1].startswith('Beta\t') and lines[-1].endswith('\tn/a')
    assert lines[1].split('\t')[-2:] == ['2,012 %', '12,013 %']

    panel.result_view.setCurrentIndex(panel.result_view.findData('text'))
    assert 'DNA-Verwandtschaft (Stammbaum): 2,012 %' in panel._window_results.toPlainText()
    assert 'Inzuchtkoeffizient: 12,013 %' in panel.results.toPlainText()


def test_real_background_search_is_lazy_read_only_and_returns_both_sexes(window):
    w=window
    doc,p=setup(w)
    choose(p,'cousin_m')
    p.both.setChecked(True)
    before=deepcopy(doc),list(w.selected_ids),deepcopy(w.start_rules),w.layout_options
    assert p._hits is None and p._task is None
    p.calculate_button.click()
    assert p._task is not None and p.cancel_button.isEnabled()
    deadline=time.monotonic()+15
    while p._task is not None and time.monotonic()<deadline: QTest.qWait(20)
    assert p._task is None,p.status.text()
    assert p._hits is not None,p.status.text()
    assert {h.person_xref for h in p._hits}=={'cousin','female-cousin'}
    assert 'relative-graph:' in p.results.toHtml()
    assert p.results.toPlainText().count('Grafik anzeigen')==2
    assert (doc,w.selected_ids,w.start_rules,w.layout_options)==before
    assert not p._tasks


def test_spouses_are_a_separate_column_with_relationships_and_optional_coefficients(window, monkeypatch):
    doc, panel = setup(window)
    family(doc, 'other-cousin', 'aunt-spouse', 'aunt', ['related-partner'])
    family(doc, 'partnership', 'uncle', 'related-partner', [])
    family(doc, 'duplicate-partnership', 'uncle', 'related-partner', [])
    person = doc.people['related-partner']
    person.sex, person.birth_date, person.death_date = 'F', '1955', '2020'
    choose(panel, 'uncle')
    panel.calculate_dna.setChecked(True)
    panel.show_inbreeding.setChecked(True)
    panel.calculate_button.click()

    def wait_for_workers():
        deadline = time.monotonic() + 15
        while (panel._task or panel._inbreeding._task) and time.monotonic() < deadline:
            QTest.qWait(20)
        assert panel._task is None and panel._inbreeding._task is None, panel.status.text()

    wait_for_workers()
    hits = panel._hits
    assert {hit.person_xref for hit in hits} == {'uncle'}
    assert 'related-partner' not in panel.results.toPlainText()
    panel.show_partners.setChecked(True)
    wait_for_workers()
    assert panel._hits == hits
    assert panel.status.text() == 'Treffer: 1 Personen · 1 Beziehungen'
    table, = (frame for frame in panel.results.document().rootFrame().childFrames()
              if isinstance(frame, QTextTable))
    assert (table.rows(), table.columns()) == (2, 2)
    assert table.cellAt(1, 0).format().toTableCellFormat().rightBorder() == 1
    assert table.cellAt(1, 0).format().toTableCellFormat().bottomBorder() == 1
    partner_cell = QTextCursor(table.cellAt(1, 1).firstCursorPosition())
    partner_cell.setPosition(table.cellAt(1, 1).lastCursorPosition().position(), QTextCursor.KeepAnchor)
    right = partner_cell.selectedText()
    assert right.count('related-partner') == 1 and '1955' in right and '2020' in right
    assert 'Cousine 1. Grades' in right and '12,5 %' in right and '0,0 %' in right
    assert 'wife' in right and 'Keine biologische Verwandtschaft zur Bezugsperson ermittelt' in right
    copied = browser_text(panel.results)
    assert 'related-partner' in copied and 'Grafik anzeigen' not in copied
    panel.result_view.setCurrentIndex(panel.result_view.findData('table'))
    model = panel.result_table.model()
    assert model.rowCount() == 1 and all(not panel.result_table.isColumnHidden(i) for i in range(9))
    assert 'related-partner' in model.index(0, 4).data() and 'wife' in model.index(0, 4).data()
    assert 'Cousine 1. Grades' in model.index(0, 5).data()
    assert model.index(0, 6).data().split('<br>')[0] == '12,5 %'
    assert model.index(0, 7).data() == '0,0 %<br>n/a'
    assert model.index(0, 8).data() == '25<br>0,0'
    panel.copy_button.click()
    assert 'Verwandtschaft (Partner)\tDNA (Partner)\tF (Partner)\tDNA-Gleichheit der Ehe / %' in QApplication.clipboard().text()
    panel.result_view.setCurrentIndex(panel.result_view.findData('text'))

    class Job:
        cancel_requested = False
        error = None

        def __init__(self, layout, parent):
            self.geometry = layout_graph(layout)

        def exec(self):
            return 0

        def deleteLater(self):
            pass

    monkeypatch.setattr(panel_module, 'LayoutCalculationDialog', Job)
    panel._open_graph(QUrl('relative-partner-graph:0'))
    assert panel.stack.currentIndex() == 1, panel.status.text()
    assert {node.xref for node in panel._viewer.layout_input.nodes} == {'s', 'P', 'G', 'H', 'aunt', 'related-partner'}
    panel.back_button.click()
    panel.calculate_dna.setChecked(False)
    assert 'related-partner' in panel.results.toPlainText()
    assert 'DNA-' not in panel.results.toPlainText()
    panel.result_view.setCurrentIndex(panel.result_view.findData('table'))
    assert all(panel.result_table.isColumnHidden(i) for i in (2, 6, 8))
    assert not panel.result_table.isColumnHidden(4) and not panel.result_table.isColumnHidden(7)
    panel.result_view.setCurrentIndex(panel.result_view.findData('text'))
    panel.show_partners.setChecked(False)
    assert panel._hits == hits and 'related-partner' not in panel.results.toPlainText()


class FakeTask(QObject):
    succeeded=Signal(object)
    failed=Signal(str)
    cancelled=Signal()
    def __init__(self,request,parent):
        super().__init__(parent)
        self.request=request
        self.was_cancelled=False
        self.process=type('P',(),{'waitForFinished':lambda self,ms:True})()
    def start(self): pass
    def cancel(self): self.was_cancelled=True


def test_result_window_header_follows_the_completed_search_and_display_options(window, monkeypatch):
    doc, panel = setup(window)
    doc.people['s'].name = 'Anna /Beispiel/'
    doc.people['s'].birth_date = '1979'
    doc.people['s'].death_date = '2025'
    monkeypatch.setattr(panel_module, 'AncestryTask', FakeTask)
    panel._inbreeding._values.update(dict.fromkeys(doc.people))
    choose(panel, 'uncle')
    panel.generation_range.setChecked(True)
    panel.generation_until.setCurrentIndex(2)
    panel.range.setChecked(True)
    panel.until.setCurrentIndex(2)
    panel.both.setChecked(True)
    panel.calculate_dna.setChecked(True)
    panel.show_inbreeding.setChecked(True)

    panel.calculate_button.click()
    task = panel._task
    task.succeeded.emit(search_relatives(*task.request['args']))
    panel.open_window_button.click()
    header = panel._window_search_context
    expected = ('Bezugsperson: Anna Beispiel (* 1979, † 2025)\n'
                'Verwandtschaft: Onkel · Generationsstufe: Onkel bis Urgroßonkel · Grad: 1 bis 3 · '
                'Beide anzeigen: Ja · Ehepartner anzeigen: Nein')
    assert header.isVisible() and header.text() == expected
    assert panel._window_status.text() == panel.status.text()
    assert panel.status.text().startswith('Treffer: ')
    panel.calculate_dna.setChecked(False)
    panel.show_inbreeding.setChecked(False)
    assert header.text() == expected
    panel.show_partners.setChecked(True)
    assert panel._task.request['kind'] == 'relative_partners'
    panel._task.succeeded.emit({})
    assert header.text() == expected.replace('Ehepartner anzeigen: Nein', 'Ehepartner anzeigen: Ja')
    panel.result_view.setCurrentIndex(panel.result_view.findData('table'))
    window._set_language('en', persist=False)
    assert 'Reference person: Anna Beispiel (* 1979, † 2025)' in header.text()
    assert 'Generation level: Uncle to Great-great-uncle' in header.text()
    assert 'Degree: 1 to 3 · Show both: Yes · Show spouses: Yes' in header.text()

    choose(panel, 'father')
    assert not header.isVisible() and not header.text()
    panel.calculate_button.click()
    panel._task.succeeded.emit(())
    assert header.isVisible() and 'Relationship: Father' in header.text()
    assert 'Degree:' not in header.text()


def test_changed_selection_discards_stale_results_and_cancel_is_latched(window,monkeypatch):
    doc,p=setup(window)
    monkeypatch.setattr(panel_module,'AncestryTask',FakeTask)
    p.calculate_button.click()
    task=p._task
    choose(p,'aunt')
    assert task.was_cancelled and p._task is None
    task.succeeded.emit(())
    assert p._hits is None and not p.results.toPlainText()
    p.calculate_button.click()
    task=p._task
    p.cancel_button.click()
    assert task.was_cancelled and p._task is None
    assert p.calculate_button.isEnabled()
    task.cancelled.emit()
    assert p.status.text()=='Verwandtensuche abgebrochen.'
    p.calculate_button.click()
    task=p._task
    window.selected_list.setCurrentRow(-1)
    assert task.was_cancelled and not p.calculate_button.isEnabled()
    task.succeeded.emit(())
    assert p._hits is None and not p._tasks


def test_failed_search_has_clear_message_and_can_be_restarted(window,monkeypatch):
    doc,p=setup(window)
    monkeypatch.setattr(panel_module,'AncestryTask',FakeTask)
    p.calculate_button.click()
    p._task.failed.emit('test failure')
    assert 'test failure' in p.status.text()
    assert p.calculate_button.isEnabled() and p._hits is None


def test_on_demand_graph_preserves_results_and_cache_includes_graphic_options(window,monkeypatch):
    w=window
    doc,p=setup(w)
    p._hits=search_relatives(doc,'s',RelativeSearchSettings('cousin_m'))
    p._render_results()
    old_text=p.results.toPlainText()
    jobs=[]
    class Job:
        cancel_requested=False
        error=None
        def __init__(self,layout,parent):
            jobs.append(layout)
            self.geometry=layout_graph(layout)
        def exec(self): return 0
        def deleteLater(self): pass
    monkeypatch.setattr(panel_module,'LayoutCalculationDialog',Job)
    p._open_graph(QUrl('relative-graph:0'))
    assert p.stack.currentIndex()==1,p.status.text()
    assert {n.xref for n in p._viewer.layout_input.nodes}=={'s','P','G','H','uncle','cousin'}
    first_geometry=p._viewer.geometry
    p.back_button.click()
    assert p.results.toPlainText()==old_text
    p._open_graph(QUrl('relative-graph:0'))
    assert len(jobs)==1 and p._viewer.geometry is first_geometry
    w.layout_options=replace(w.layout_options,partner_edge_color='#112233')
    p._open_graph(QUrl('relative-graph:0'))
    assert len(jobs)==2
    def add(dialog):
        dialog.add_start_button.click()
        return 0
    monkeypatch.setattr(main.PersonDetailDialog,'exec',add)
    p._viewer.view.person_clicked.emit('cousin')
    assert w.selected_ids==['s','cousin']
    assert p.stack.currentIndex()==1 and p.results.toPlainText()==old_text


def test_english_labels_generation_terms_results_and_tooltips(window):
    doc,p=setup(window)
    choose(p,'uncle')
    p.generation.setCurrentIndex(1)
    window._set_language('en',persist=False)
    assert window.relationship_tabs.tabText(window.relationship_tabs.indexOf(p))=='Relative search'
    assert p.generation.itemText(1)=='Great-uncle'
    assert p.calculate_button.text()=='Calculate'
    assert p.both.text()=='Show both'
    assert p.show_partners.text()=='Show spouses'
    assert 'closest biological relationship' in p.show_partners.toolTip()
    assert p.degree.toolTip()!=p.generation.toolTip()
    p._hits=search_relatives(doc,'s',RelativeSearchSettings('cousin_m'))
    p._render_results()
    assert '1st cousin' in p.results.toPlainText()
    assert 'Show diagram' in p.results.toPlainText()
    assert doc.people['cousin'].name in p.results.toPlainText()


def test_no_matches_are_a_valid_result(window):
    doc,p=setup(window)
    p._hits=()
    p._render_results()
    assert p.status.text()=='Keine passenden Verwandten gefunden.'
    assert p.calculate_button.isEnabled()


def test_sorting_uses_each_persons_lowest_degree_and_keeps_unknown_births_last(window):
    doc, panel = setup(window)
    sample = search_relatives(doc, 's', RelativeSearchSettings('cousin_m'))[0]
    people = (
        ('a', 'Carlos /Zeller/', '1980', (3, 1)),
        ('b', 'Bella /Adler/', '', (2,)),
        ('c', 'Anna /Meyer/', '1970', (3,)),
        ('d', 'Dora /Bender/', 'BET 1920 AND 1930', (4,)),
    )
    hits = []
    for pid, name, born, degrees in people:
        doc.people[pid] = Person(pid, name=name, birth_date=born, sex='F')
        hits.extend(replace(sample, person_xref=pid, degree=degree, up=degree+1, down=degree+1)
                    for degree in degrees)
    panel._hits = tuple(hits)
    for key, names in (
        ('degree', ('Carlos', 'Bella', 'Anna', 'Dora')),
        ('surname', ('Bella', 'Dora', 'Anna', 'Carlos')),
        ('given', ('Anna', 'Bella', 'Carlos', 'Dora')),
        ('birth', ('Anna', 'Carlos', 'Bella', 'Dora')),
    ):
        panel.sort_order.setCurrentIndex(panel.sort_order.findData(key))
        panel._render_results()
        text = panel.results.toPlainText()
        positions = [text.index(name) for name in names]
        assert positions == sorted(positions)
        assert text.count('Carlos') == 1
        assert panel._task is None and panel._hits == tuple(hits)
    html = panel.results.toHtml()
    assert html.index('relative-graph:1') < html.index('relative-graph:0')


def test_dna_can_be_added_to_existing_results_in_the_background(window):
    doc, panel = setup(window)
    hits = search_relatives(doc, 's', RelativeSearchSettings('cousin_m'))
    panel._show_hits(hits, False)
    dna_index = panel.sort_order.findData('dna')
    assert not panel.sort_order.model().item(dna_index).isEnabled()
    assert 'DNA-Verwandtschaft' not in panel.results.toPlainText()
    panel.calculate_dna.setChecked(True)
    assert panel._task is not None
    assert panel._task.request['kind'] == 'relative_dna'
    assert not panel.calculate_dna.isEnabled()
    assert not panel.sort_order.model().item(dna_index).isEnabled()
    deadline = time.monotonic() + 15
    while panel._task is not None and time.monotonic() < deadline:
        QTest.qWait(20)
    assert panel._task is None and panel._dna_ready, panel.status.text()
    assert panel.sort_order.model().item(dna_index).isEnabled()
    assert 'DNA-Verwandtschaft (Stammbaum): 12,5 %' in panel.results.toPlainText()
    assert panel._hits[0].connection == hits[0].connection
    panel.calculate_dna.setChecked(False)
    assert 'DNA-Verwandtschaft' not in panel.results.toPlainText()
    panel.calculate_dna.setChecked(True)
    assert panel._task is None
    window._set_language('en', persist=False)
    assert panel.calculate_dna.text() == 'Calculate DNA relatedness'
    assert panel.sort_order.itemText(dna_index) == 'DNA relatedness'
    assert 'DNA relatedness (pedigree): 12.5%' in panel.results.toPlainText()


def test_dna_sort_uses_numeric_descending_order_and_resets_with_query(window):
    doc, panel = setup(window)
    sample = search_relatives(doc, 's', RelativeSearchSettings('cousin_m'))[0]
    people = (
        ('a', 'Anna /Zeller/', PedigreeRelatedness(0.03)),
        ('b', 'Bella /Meyer/', PedigreeRelatedness(0.05, partial=True)),
        ('c', 'Carlos /Adler/', PedigreeRelatedness(0, partial=True)),
        ('d', 'Dora /Bender/', PedigreeRelatedness(0.12)),
    )
    hits = []
    for pid, name, relatedness in people:
        doc.people[pid] = Person(pid, name=name)
        hits.append(replace(sample, person_xref=pid, dna_relatedness=relatedness))
    panel._show_hits(hits, True)
    panel._controls()
    panel.sort_order.setCurrentIndex(panel.sort_order.findData('dna'))
    visible = panel.results.toPlainText()
    positions = [visible.index(name) for name in ('Dora', 'Bella', 'Anna', 'Carlos')]
    assert positions == sorted(positions)
    assert panel.results.toHtml().index('relative-graph:3') < panel.results.toHtml().index('relative-graph:0')
    choose(panel, 'cousin_m')
    assert panel.sort_order.currentData() == 'degree'
    assert not panel.sort_order.model().item(panel.sort_order.findData('dna')).isEnabled()
