from copy import deepcopy
from dataclasses import replace
import time

from PySide6.QtCore import QObject, Signal, QUrl
from PySide6.QtTest import QTest

import main
import relative_search_panel as panel_module
from genealogy.relative_search import RelativeSearchSettings, search_relatives
from genealogy.layout_engine import layout_graph
from test_relative_search import document
from test_relationship_view import window


def setup(w):
    doc=document()
    w._apply_document(doc,None,['s'])
    p=w.relative_search_panel
    w.relationship_tabs.setCurrentWidget(p)
    return doc,p


def choose(p,kind):
    p.kind.setCurrentIndex(p.kind.findData(kind))


def test_controls_keep_generation_separate_from_inclusive_degree_range(window):
    doc,p=setup(window)
    assert p._task is None and p._hits is None
    assert not p.degree.isEnabled() and p.generation.isEnabled()
    assert p.generation.itemText(0)=='Opa'
    assert p.generation.itemText(1)=='Uropa'
    assert p.generation.itemText(2)=='Urur-Opa'
    assert p.generation.itemText(3)=='3×Ur-Opa'
    choose(p,'uncle')
    assert p.degree.isEnabled() and p.generation.isEnabled()
    assert p.generation.itemText(1)=='Großonkel'
    assert p.generation.itemText(2)=='Urgroßonkel'
    choose(p,'cousin_f')
    assert not p.generation.isEnabled() and p.degree.isEnabled()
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
