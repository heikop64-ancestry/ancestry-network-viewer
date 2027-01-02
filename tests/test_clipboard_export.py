import os
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

from PySide6.QtGui import QTextCursor
from PySide6.QtWidgets import QApplication, QTextBrowser
from clipboard_export import browser_text
from genealogy.analysis_text import analysis_text
from genealogy.ancestry_analysis import analyze_ancestry, analyze_circles
from test_ancestry_analysis import collapsed_document
from test_ancestry_tabs import activate, wait_until
from test_relationship_view import window


def test_plain_text_omits_only_diagram_links_and_preserves_original(window):
    browser = QTextBrowser()
    browser.setHtml('<p>Anna → Cousine 3. Grades</p><p><a href="kinship-graph:1">Grafik anzeigen</a></p>'
                    '<p>Wilhelm 1921–1998</p><a href="relative-graph:0">Show this diagram</a>'
                    '<p><a href="person:anna">Anna</a></p>')
    cursor=browser.textCursor()
    cursor.select(QTextCursor.Document)
    browser.setTextCursor(cursor)
    original=browser.toHtml()
    text=browser_text(browser)
    assert 'Cousine 3. Grades' in text and 'Wilhelm 1921–1998' in text
    assert text.count('Anna') == 2
    assert 'Grafik anzeigen' not in text and 'Show this diagram' not in text
    assert browser.toHtml()==original and browser.textCursor().hasSelection()


def test_analysis_export_has_every_generation_and_unexpanded_circle(window):
    doc=collapsed_document()
    summary=analyze_ancestry(doc,'s',None)
    text=analysis_text(doc,'s',None,'implex',summary)
    for row in summary.generations:
        assert '\t'.join(map(str,(-row.depth,row.possible,row.known,row.unique,
                                 row.known-row.unique,max(0,row.possible-row.known)))) in text
    circles=analysis_text(doc,'s',None,'circles',summary)
    for pair in summary.partnerships:
        for circle in analyze_circles(doc,'s',None,(pair.first,pair.second)):
            from genealogy.analysis_graph import analysis_person_label
            for path in circle.paths:
                for pid in path: assert analysis_person_label(doc,pid) in circles
    assert 'Grafik anzeigen' not in circles


def test_real_copy_buttons_and_background_export(window):
    w=window
    w._apply_document(collapsed_document(),None,['s','a'])
    w.start_person_info.setHtml('<p>First line</p><p>Last line</p><a href="kinship-graph:0">Grafik anzeigen</a>')
    w.copy_relationships_button.click()
    assert QApplication.clipboard().text()=='First line\nLast line'
    panel,ctx=activate(w,'circles')
    assert not panel.circle_cache
    next(action for action in w.pedigree_precision_group.actions() if action.data() == 0).trigger()
    expected=analysis_text(panel.doc,panel.start,panel.limit,'circles',ctx['summary'])
    panel.pages['circles']['copy'].click()
    wait_until(lambda: panel._task is None)
    assert QApplication.clipboard().text()==expected
    assert not panel.graph_cache and not panel.circle_cache
    next(action for action in w.pedigree_precision_group.actions() if action.data() == 3).trigger()
    w._set_language('en',persist=False)
    assert w.copy_relationships_button.text()=='Copy contents'
    assert panel.pages['circles']['copy'].text()=='Copy contents'
    assert w.relative_search_panel.copy_button.text()=='Copy contents'


def test_relative_copy_enabled_after_calculation_and_respects_complete_results(window,monkeypatch):
    import relative_search_panel
    from test_relative_search_panel import setup, FakeTask
    from genealogy.relative_search import search_relatives
    doc,p=setup(window)
    monkeypatch.setattr(relative_search_panel,'AncestryTask',FakeTask)
    assert not p.copy_button.isEnabled()
    p.calculate_button.click()
    p._task.succeeded.emit(search_relatives(doc,'s',p.settings()))
    assert p.copy_button.isEnabled()
    expected=browser_text(p.results)
    cursor=p.results.textCursor()
    cursor.movePosition(QTextCursor.End)
    p.results.setTextCursor(cursor)
    p.copy_button.click()
    assert QApplication.clipboard().text()==expected
    assert 'Grafik anzeigen' not in expected


def test_cancelled_or_failed_copy_does_not_replace_clipboard(window,monkeypatch):
    import ancestry_panel
    from test_relative_search_panel import FakeTask
    w=window
    w._apply_document(collapsed_document(),None,['s'])
    panel,ctx=activate(w,'circles')
    monkeypatch.setattr(ancestry_panel,'AncestryTask',FakeTask)
    QApplication.clipboard().setText('Keep me')
    panel._copy_contents('circles')
    task=panel._task
    panel.cancel()
    task.succeeded.emit('Stale result')
    assert QApplication.clipboard().text()=='Keep me'
    panel._copy_contents('circles')
    panel._task.failed.emit('Test failure')
    assert QApplication.clipboard().text()=='Keep me'
