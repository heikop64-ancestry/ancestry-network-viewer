import os
import sys
import time
from copy import deepcopy

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

from PySide6.QtCore import Qt, QTimer, QEvent
from PySide6.QtGui import QHelpEvent
from PySide6.QtWidgets import QApplication, QToolTip
from PySide6.QtTest import QTest

from genealogy.ancestry_analysis import AncestryCircle
from test_ancestry_analysis import collapsed_document
from test_relationship_view import window


def wait_until(predicate, timeout=12000):
    deadline = time.monotonic() + timeout / 1000
    while not predicate() and time.monotonic() < deadline:
        QTest.qWait(20)
    assert predicate(), 'Background analysis did not finish'


def activate(w, kind):
    panel = w.ancestry_panel
    w.relationship_tabs.setCurrentWidget(panel.pages[kind]['widget'])
    ctx = panel._context(kind)
    wait_until(lambda: ctx['summary'] is not None or ctx['state'] == 'error')
    assert ctx['summary'] is not None, ctx['status'].text()
    return panel, ctx


def test_tabs_are_lazy_and_share_summary_without_changing_network_rules(window):
    w = window
    w._apply_document(collapsed_document(), None, ['s', 'a'])
    panel = w.ancestry_panel
    assert w.relationship_tabs.count() == 5
    assert panel._task is None and not panel.summary_cache and not panel.graph_cache
    before = deepcopy(w.start_rules), list(w.selected_ids), w.layout_options, w._project_dirty
    panel, ctx = activate(w, 'implex')
    assert ctx['tree'].topLevelItemCount() == 7
    assert ctx['stats'].topLevelItem(2).text(2) == '8'
    assert ctx['stats'].topLevelItem(2).text(3) == '4'
    _, partners = activate(w, 'partners')
    assert panel._task is None  # The first tab's summary was reused.
    assert partners['tree'].topLevelItemCount() == 1
    assert partners['tree'].topLevelItem(0).font(1).underline()
    assert partners['tree'].headerItem().text(3) == 'DNA-Gleichheit der Ehe / %'
    assert partners['tree'].topLevelItem(0).text(3) == '25'
    assert not panel.graph_cache
    assert (w.start_rules, w.selected_ids, w.layout_options, w._project_dirty) == before


def test_circles_expand_on_demand_and_graph_only_on_explicit_click(window):
    w = window
    w._apply_document(collapsed_document(), None, ['s'])
    panel, ctx = activate(w, 'circles')
    root = ctx['tree'].topLevelItem(0)
    assert not panel.circle_cache and not panel.graph_cache
    assert ctx['tree'].headerItem().text(4) == 'DNA-Gleichheit Ehe / %'
    assert root.text(4) == '25'
    root.setExpanded(True)
    wait_until(lambda: bool(panel.circle_cache) or ctx['state'] == 'error')
    assert root.childCount() == 2, ctx['status'].text()
    assert ' ↔ ' in root.child(0).text(0)
    assert root.child(0).text(4) == '0,0'
    assert not panel.graph_cache
    assert isinstance(root.child(0).data(0, Qt.UserRole), AncestryCircle)
    assert ctx['action'].isEnabled()
    ctx['action'].click()
    wait_until(lambda: ctx['viewer'] is not None)
    assert ctx['stack'].currentIndex() == 1
    assert ctx['viewer'].isWindow() is False
    assert len(panel.graph_cache) == 1
    first = ctx['circle']
    QTest.qWait(30)
    ctx['viewer'].view.zoom_by(1.7)
    zoom = ctx['viewer'].view.transform().m11()
    ctx['following'].click()
    assert ctx['circle'] != first and len(panel.graph_cache) == 2
    assert not ctx['following'].isEnabled()
    ctx['previous'].click()
    QTest.qWait(30)
    assert ctx['circle'] == first and len(panel.graph_cache) == 2
    assert abs(ctx['viewer'].view.transform().m11() - zoom) < 0.0001


def test_context_and_depth_switches_keep_cached_views_but_clear_on_new_document(window):
    w = window
    w._apply_document(collapsed_document(), None, ['s', 'a'])
    panel, first = activate(w, 'implex')
    first['tree'].setCurrentItem(first['tree'].topLevelItem(2))
    selected = first['tree'].currentItem().data(0, Qt.UserRole)
    w.selected_list.setCurrentRow(1)
    second = panel._context('implex')
    wait_until(lambda: second['summary'] is not None)
    assert second is not first
    w.selected_list.setCurrentRow(0)
    assert panel._context('implex') is first
    assert first['tree'].currentItem().data(0, Qt.UserRole) == selected
    depth = panel.pages['implex']['depth']
    depth.setCurrentIndex(depth.findData(2))
    limited = panel._context('implex')
    wait_until(lambda: limited['summary'] is not None)
    assert limited['tree'].topLevelItemCount() == 0
    assert '−2' in limited['status'].text()
    depth.setCurrentIndex(0)
    assert panel._context('implex') is first
    assert panel._task is None
    w._apply_document(collapsed_document(), None, ['s'])
    fresh = panel._context('implex')
    assert fresh is not first
    wait_until(lambda: fresh['summary'] is not None)


def test_language_switch_preserves_selection_and_translates_new_tabs(window):
    w = window
    w._apply_document(collapsed_document(), None, ['s'])
    panel, ctx = activate(w, 'circles')
    root = ctx['tree'].topLevelItem(0)
    root.setExpanded(True)
    wait_until(lambda: bool(panel.circle_cache))
    chosen = root.child(1).data(0, Qt.UserRole)
    ctx['tree'].setCurrentItem(root.child(1))
    w._set_language('en', persist=False)
    assert [w.relationship_tabs.tabText(i) for i in range(5)] == [
        'Relationships', 'Relative search', 'Pedigree collapse', 'Related partnerships', 'Marriage loops']
    assert ctx['tree'].currentItem().data(0, Qt.UserRole) == chosen
    assert ctx['tree'].headerItem().text(1) == 'Relationship'
    assert ctx['tree'].headerItem().text(4) == 'Couple DNA relatedness / %'
    assert ctx['tree'].currentItem().text(4) == '0.0'
    assert panel.pages['circles']['run'].text() == 'Analyze'
    assert 'All reachable generations' in ctx['status'].text() or 'ancestor groups' in ctx['status'].text()
    assert panel._task is None


def test_cancel_is_latched_and_does_not_turn_partial_results_into_zero_findings(window, monkeypatch):
    from ancestry_task import AncestryTask
    worker = "import sys,time; print('ready',flush=True); sys.stdin.buffer.readline(); time.sleep(60)"
    monkeypatch.setattr(AncestryTask, '_command', lambda self, directory: (
        sys.executable, ['-u', '-c', worker]))
    w = window
    w._apply_document(collapsed_document(), None, ['s'])
    panel = w.ancestry_panel
    w.relationship_tabs.setCurrentWidget(panel.pages['implex']['widget'])
    ctx = panel._context('implex')
    task = panel._task
    beats = []
    timer = QTimer()
    timer.setInterval(30)
    timer.timeout.connect(lambda: beats.append(1))
    timer.start()
    try:
        wait_until(lambda: task._ready)
        began = time.monotonic()
        panel.pages['implex']['cancel'].click()
        wait_until(lambda: task._done, 1000)
        assert time.monotonic() - began < 1
        assert task.cancel_requested and ctx['summary'] is None
        assert 'abgebrochen' in ctx['status'].text()
        assert not panel.summary_cache and not panel.graph_cache
        assert beats
    finally:
        timer.stop()


def test_cancelled_detail_layout_leaves_circle_list_and_results_intact(window, monkeypatch):
    import ancestry_panel
    class CancelledLayout:
        cancel_requested = True
        error = ''
        geometry = None
        def __init__(self, *args):
            pass
        def exec(self):
            return 0
        def deleteLater(self):
            pass
    monkeypatch.setattr(ancestry_panel, 'LayoutCalculationDialog', CancelledLayout)
    w = window
    w._apply_document(collapsed_document(), None, ['s'])
    panel, ctx = activate(w, 'circles')
    root = ctx['tree'].topLevelItem(0)
    root.setExpanded(True)
    wait_until(lambda: bool(panel.circle_cache))
    ctx['action'].click()
    assert ctx['stack'].currentIndex() == 0 and not panel.graph_cache
    assert ctx['tree'].topLevelItemCount() == 1 and root.childCount() == 2
    assert 'abgebrochen' in ctx['status'].text()


def test_new_tooltips_explain_positions_and_are_specific_and_translated(window):
    w = window
    w._apply_document(collapsed_document(), None, ['s'])
    panel, ctx = activate(w, 'implex')
    assert w.relationship_group.toolTip() == ''
    tips = [ctx['stats'].headerItem().toolTip(i) for i in range(6)]
    assert len(set(tips)) == 6
    assert '2 hoch Generation' in tips[1]
    assert 'mehrfach zählen' in tips[2]
    assert 'nur einmal' in tips[3]
    assert 'keine nachgewiesenen Wiederholungen' in tips[5]
    assert panel.pages['implex']['run'].toolTip() != panel.pages['implex']['cancel'].toolTip()
    assert 'eine Person' in ctx['tree'].topLevelItem(0).toolTip(1)
    w._set_language('en', persist=False)
    assert 'research gaps' in ctx['stats'].toolTip()
    assert 'unique GEDCOM people' in ctx['stats'].headerItem().toolTip(3)
    assert 'One click' in panel.pages['implex']['cancel'].toolTip()


def test_repeated_ancestor_paths_are_loaded_only_on_click_and_include_start(window):
    w = window
    w._apply_document(collapsed_document(), None, ['s'])
    panel, ctx = activate(w, 'implex')
    assert ctx['paths'] is None and not panel.graph_cache
    for i in range(ctx['tree'].topLevelItemCount()):
        item = ctx['tree'].topLevelItem(i)
        if item.data(0, Qt.UserRole) == 'P1':
            ctx['tree'].setCurrentItem(item)
            break
    ctx['action'].click()
    wait_until(lambda: ctx['viewer'] is not None)
    assert len(ctx['paths'].paths) == 2 and not ctx['paths'].truncated
    assert all(path[0] == 's' and path[-1] == 'P1' for path in ctx['paths'].paths)
    layout = ctx['viewer'].layout_input
    assert 's' in {node.xref for node in layout.nodes}
    assert next(node for node in layout.nodes if node.xref == 's').is_start


def test_native_hover_and_page_content_have_distinct_view_specific_tooltips(window):
    w = window
    w.resize(1500, 1000)
    w.show()
    w.search_panel.collapse_button.click()
    QTest.qWait(20)
    panel = w.ancestry_panel
    tabs, bar = w.relationship_tabs, w.relationship_tabs.tabBar()
    for code, starts in [('de', ('Beziehungen:', 'Verwandtensuche:', 'Ahnenimplex:', 'Verwandtenpartnerschaften:', 'Heiratskreise:')),
                         ('en', ('Relationships:', 'Relative search:', 'Pedigree collapse:', 'Related partnerships:', 'Marriage loops:'))]:
        w._set_language(code, persist=False)
        shown = []
        for index, prefix in enumerate(starts):
            pos = bar.tabRect(index).center()
            QApplication.sendEvent(bar, QHelpEvent(QEvent.ToolTip, pos, bar.mapToGlobal(pos)))
            assert QToolTip.text().startswith(prefix)
            assert QToolTip.text() == tabs.tabToolTip(index)
            shown.append(QToolTip.text())
            QToolTip.hideText()
        assert len(set(shown)) == 5
        for field in ('widget', 'name', 'run', 'depth'):
            assert len({page[field].toolTip() for page in panel.pages.values()}) == 3
        status_tips = []
        for kind in panel.pages:
            ctx = panel._context(kind)
            status_tips.append(ctx['status'].toolTip())
            assert panel.pages[kind]['widget'].toolTip() == tabs.tabToolTip(tabs.indexOf(panel.pages[kind]['widget']))
        assert len(set(status_tips)) == 3
    assert panel.pages['implex']['run'].toolTip().startswith('Counts ancestor positions')
    assert panel.pages['partners']['run'].toolTip().startswith('Finds biologically related')
    assert panel.pages['circles']['run'].toolTip().startswith('Loads the list')


def test_view_explanations_are_documented_and_translated_in_both_help_variants():
    from help_content import EASY, COMPLEX
    from help_content_en import EASY_EN, COMPLEX_EN
    for text in (EASY, COMPLEX):
        assert all(term in text for term in ('Ahnenimplex', 'Verwandtenpartnerschaften', 'Heiratskreise'))
        assert 'Tooltips' in text and 'Untersuchen' in text
    for text in (EASY_EN, COMPLEX_EN):
        assert all(term in text for term in ('Pedigree collapse', 'Related partnerships', 'Marriage loops'))
        assert 'tooltip' in text.lower() and 'Analyze' in text
