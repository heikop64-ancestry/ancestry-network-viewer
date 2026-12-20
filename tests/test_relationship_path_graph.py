from copy import deepcopy
from dataclasses import replace
import re

import pytest
from PySide6.QtCore import QTimer, QUrl, Qt
from PySide6.QtTest import QTest

import main
from gedcom.model import Family, GedcomDocument, Person
from genealogy.analysis_graph import build_connection_layout
from genealogy.kinship import KinshipConnection, KinshipIndex
from genealogy.layout_engine import layout_graph
from genealogy.layout_model import LayoutOptions
from layout_process import LayoutCalculationDialog
from test_all_relationship_paths import alternate_document
from test_relationship_view import global_document, window


def graph_people(entry, visible):
    paths = [entry.paths[entry.starts.index(pid)] for pid in visible]
    return {pid for path in paths for pid in path} | set(entry.ancestors)


def graph_url(w, visible=None):
    for token, (doc, entry, starts) in w._kinship_graph_links.items():
        if visible is None or starts == visible:
            return QUrl('kinship-graph:' + token)
    raise AssertionError('Expected visible connection link missing')


def open_with_watchdog(w, url):
    timer = QTimer()
    timer.setSingleShot(True)
    timer.timeout.connect(lambda: [job.request_cancel() for job in w.findChildren(LayoutCalculationDialog)])
    timer.start(12000)
    try:
        result = w._open_kinship_graph_link(url)
        assert timer.isActive(), 'Connection layout exceeded test time limit'
        return result
    finally:
        timer.stop()


def test_layout_uses_actual_stored_alternative_and_only_its_family_links():
    doc = alternate_document()
    # This partnership is real, but is not part of the selected ancestor path.
    doc.families['cross'] = Family('cross', husband_xref='A', wife_xref='C')
    before = deepcopy(doc)
    entry = KinshipIndex(doc).connection_catalog(('a', 'b'))[-1]
    layout = build_connection_layout(doc, entry, LayoutOptions())
    assert {node.xref for node in layout.nodes} == graph_people(entry, entry.starts)
    assert {'D', 'E'} <= {node.xref for node in layout.nodes}
    assert not {'B', 'C1', 'Older', 'Oldest'} & {node.xref for node in layout.nodes}
    assert not any(edge.family_xref == 'cross' for edge in layout.edges)
    assert {node.xref for node in layout.nodes if node.is_start} == {'a', 'b'}
    assert any(edge.relationship_type == 'partnership' for edge in layout.edges)
    assert not layout.options.debug_info and doc == before
    with pytest.raises(ValueError):
        build_connection_layout(doc, entry, LayoutOptions(), ('missing',))


@pytest.mark.parametrize('engine', ['family_grid', 'family_grid_fast'])
def test_combined_connection_routes_visible_parents_separately_within_one_family(engine):
    people = ('root', 'left', 'middle', 'right', 'a', 'b')
    doc = GedcomDocument(people={pid: Person(pid, name=pid) for pid in people}, families={
        '@F1@': Family('@F1@', husband_xref='root', child_xrefs=['left', 'middle']),
        '@F2@': Family('@F2@', wife_xref='middle', child_xrefs=['right']),
        '@F3@': Family('@F3@', husband_xref='left', wife_xref='right', child_xrefs=['a', 'b']),
    })
    entry = KinshipConnection(0, 0, 1, 1, ('root',), ('a', 'b'),
                              (('a', 'left', 'root'), ('b', 'right', 'middle', 'root')))
    layout = build_connection_layout(doc, entry, LayoutOptions(engine=engine))
    result = layout_graph(layout)
    assert {(junction.parent_xrefs, junction.child_xrefs) for junction in result.family_junctions
            if junction.family_xref == '@F3@'} == {(('left',), ('a',)), (('right',), ('b',))}
    assert len(result.routes) == len(layout.edges) == 5
    rects = dict(result.node_rects)
    edge_by_id = {edge.edge_id: edge for edge in layout.edges}
    for route in result.routes:
        edge = edge_by_id[route.edge_id]
        source, target = rects[edge.source_xref], rects[edge.target_xref]
        assert route.points[0].y == pytest.approx(source.y + source.height)
        assert route.points[-1].y == pytest.approx(target.y)
        assert all(first.y <= second.y for first, second in zip(route.points, route.points[1:]))


def test_native_link_click_builds_embedded_graph_and_return_preserves_list(window, monkeypatch):
    w = window
    w._apply_document(alternate_document(), None, ['a', 'b'])
    w.show_kinship_path.setChecked(True)
    w.kinship_older_button.click()
    w.show()
    w.relationship_group.setMinimumHeight(570)
    QTest.qWait(20)
    assert not w._kinship_graph_cache and w._kinship_graph_viewer is None
    browser = w.start_person_info
    text = browser.toPlainText()
    template = browser._template
    cursor = browser.document().find('Grafik dieser Verbindung anzeigen')
    assert not cursor.isNull()
    cursor.setPosition(cursor.selectionStart() + 5)
    browser.setTextCursor(cursor)
    browser.ensureCursorVisible()
    point = browser.cursorRect(cursor).center()
    assert browser.anchorAt(point).startswith('kinship-graph:')
    watchdog = QTimer()
    watchdog.setSingleShot(True)
    watchdog.timeout.connect(lambda: [job.request_cancel() for job in w.findChildren(LayoutCalculationDialog)])
    watchdog.start(12000)
    try:
        QTest.mouseClick(browser.viewport(), Qt.LeftButton, pos=point)
        assert watchdog.isActive()
    finally:
        watchdog.stop()
    viewer = w._kinship_graph_viewer
    assert viewer is not None and not viewer.isWindow()
    assert w.kinship_content_stack.currentIndex() == 1
    entry = w._selected_kinship_connections(('a', 'b'))[0]
    assert {node.xref for node in viewer.layout_input.nodes} == graph_people(entry, ('a', 'b'))
    QTest.qWait(30)
    viewer.view.zoom_by(1.6)
    zoom = viewer.view.transform().m11()
    w.kinship_graph_back.click()
    assert w.kinship_content_stack.currentIndex() == 0
    # Scrollbars may change the viewport width; the decorative star rule
    # intentionally refills that width. The stored list and meaningful text
    # must remain identical when returning from the embedded diagram.
    assert browser._template == template
    assert re.sub(r'\*+', '*', browser.toPlainText()) == re.sub(r'\*+', '*', text)
    def unexpected(*args, **kwargs):
        raise AssertionError('Cached graph must not start another layout process')
    monkeypatch.setattr(main, 'LayoutCalculationDialog', unexpected)
    assert w._open_kinship_graph_link(graph_url(w))
    QTest.qWait(30)
    assert abs(w._kinship_graph_viewer.view.transform().m11() - zoom) < 0.0001
    large = []
    monkeypatch.setattr(main.LayoutPreviewDialog, 'exec', lambda dialog: large.append(dialog) or 0)
    w.kinship_graph_large.click()
    assert len(large) == 1 and not large[0].embedded
    assert large[0].geometry is w._kinship_graph_viewer.geometry
    assert {'SVG speichern…', 'PDF speichern…'} <= {b.text() for b in large[0].findChildren(main.QPushButton)}


def test_global_links_draw_filtered_group_or_one_individual_branch(window):
    w = window
    doc = global_document()
    w._apply_document(doc, None, ['a', 'b', 'c'])
    w.show_kinship_path.setChecked(True)
    w.kinship_all_checkbox.setChecked(True)
    w.kinship_matrix_checkbox.setChecked(True)
    before = deepcopy(w.start_rules), list(w.selected_ids), deepcopy(doc)
    w.kinship_compare_combo.setCurrentIndex(w.kinship_compare_combo.findData('b'))
    w.kinship_older_button.click()
    entry = w._selected_kinship_connections(w.selected_ids)[0]
    assert open_with_watchdog(w, graph_url(w, ('a', 'b')))
    layout = w._kinship_graph_viewer.layout_input
    assert {node.xref for node in layout.nodes} == graph_people(entry, ('a', 'b'))
    assert 'c' not in {node.xref for node in layout.nodes}
    w.kinship_graph_back.click()
    assert open_with_watchdog(w, graph_url(w, ('b',)))
    assert {node.xref for node in w._kinship_graph_viewer.layout_input.nodes} == graph_people(entry, ('b',))
    w.kinship_older_button.click()
    assert w.kinship_content_stack.currentIndex() == 0
    assert open_with_watchdog(w, graph_url(w, ('a', 'b')))
    alternative = w._selected_kinship_connections(w.selected_ids)[0]
    assert alternative.paths != entry.paths
    assert {node.xref for node in w._kinship_graph_viewer.layout_input.nodes} == graph_people(alternative, ('a', 'b'))
    assert (w.start_rules, w.selected_ids, doc) == before


@pytest.mark.parametrize('cancelled', [True, False])
def test_cancel_or_failure_leaves_list_intact_and_no_partial_graph(window, monkeypatch, cancelled):
    w = window
    w._apply_document(alternate_document(), None, ['a', 'b'])
    w.show_kinship_path.setChecked(True)
    w.kinship_older_button.click()
    text = w.start_person_info.toPlainText()
    class FailedJob:
        cancel_requested = cancelled
        geometry = None
        error = '' if cancelled else 'Testfehler'
        def __init__(self, *args): pass
        def exec(self): return 0
        def deleteLater(self): pass
    monkeypatch.setattr(main, 'LayoutCalculationDialog', FailedJob)
    messages = []
    monkeypatch.setattr(main.QMessageBox, 'critical', lambda *args: messages.append(args[-1]))
    assert not w._open_kinship_graph_link(graph_url(w))
    assert w.kinship_content_stack.currentIndex() == 0
    assert w.start_person_info.toPlainText() == text
    assert not w._kinship_graph_cache and w._kinship_graph_viewer is None
    if cancelled:
        assert not messages and 'abgebrochen' in w.statusBar().currentMessage()
    else:
        assert messages and 'Testfehler' in messages[0]


def test_document_and_option_changes_invalidate_links_and_refresh_language(window):
    w = window
    w._apply_document(alternate_document(), None, ['a', 'b'])
    w.show_kinship_path.setChecked(True)
    w.kinship_older_button.click()
    old_url = graph_url(w)
    assert not w._open_kinship_graph_link(QUrl('https://example.com'))
    assert not w._open_kinship_graph_link(QUrl('kinship-graph:missing'))
    assert open_with_watchdog(w, old_url)
    w._set_language('en', persist=False)
    assert w.kinship_content_stack.currentIndex() == 0
    assert 'Show diagram of this connection' in w.start_person_info.toPlainText()
    assert w.kinship_graph_back.text() == 'Back to list'
    assert w.kinship_graph_large.text() == 'Large view'
    w.layout_options = replace(w.layout_options, child_edge_color='#123456')
    assert open_with_watchdog(w, graph_url(w))
    assert w._kinship_graph_viewer.layout_input.options.child_edge_color == '#123456'
    assert len(w._kinship_graph_cache) == 2
    w._apply_document(global_document(), None, ['a', 'b', 'c'])
    assert not w._kinship_graph_cache and w._kinship_graph_viewer is None
    assert not w._open_kinship_graph_link(old_url)


def test_focused_diagrams_are_documented_in_both_languages_and_help_modes():
    from help_content import EASY, COMPLEX
    from help_content_en import EASY_EN, COMPLEX_EN
    for text in (EASY, COMPLEX):
        plain = ' '.join(text.split())
        assert all(term in plain for term in ('Grafik dieser Verbindung anzeigen',
            'Weg zur Startperson', 'Zurück zur Liste', 'Große Ansicht'))
    for text in (EASY_EN, COMPLEX_EN):
        plain = ' '.join(text.split())
        assert all(term in plain for term in ('Show diagram of this connection',
            'Path to starting person', 'Back to list', 'Large view'))
