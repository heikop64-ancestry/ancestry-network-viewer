import sys
from copy import deepcopy

from PySide6.QtCore import QTimer
from PySide6.QtTest import QTest

from ancestry_task import AncestryTask
from genealogy.kinship import KinshipIndex
from test_all_relationship_paths import alternate_document
from test_ancestry_tabs import wait_until
from test_kinship_navigation import relatives_document
from test_relationship_view import window


def force_background(monkeypatch):
    monkeypatch.setattr(KinshipIndex, 'estimate_catalog_work', lambda *args: 1001)


def slow_worker(monkeypatch):
    command = "import sys,time; print('ready',flush=True); sys.stdin.buffer.readline(); time.sleep(60)"
    monkeypatch.setattr(AncestryTask, '_command', lambda self, directory: (
        sys.executable, ['-u', '-c', command]))


def test_background_result_exact_paths_language_switch_and_cache(window, monkeypatch):
    force_background(monkeypatch)
    w = window
    w.kinship_result_view.setCurrentIndex(w.kinship_result_view.findData('text'))
    doc = alternate_document()
    w._apply_document(doc, None, ['a', 'b'])
    before = deepcopy(w.start_rules), w.layout_options, list(w.selected_ids), deepcopy(doc)
    w.show_kinship_path.setChecked(True)
    key = ('a', 'b')
    task = w._kinship_catalog_task
    assert task is not None
    assert 'gesucht' in w.kinship_connection_counter.text()
    assert 'Keine Verbindung' not in w.start_person_info.toPlainText()
    w._set_language('en', persist=False)
    wait_until(lambda: key in w._kinship_catalog_cache or key in w._kinship_catalog_errors)
    assert key not in w._kinship_catalog_errors
    assert len(w._kinship_catalog_cache[key]) == 3
    assert w.kinship_connection_counter.text() == 'Connection 0 of 2'
    assert 'Connection overview' in w.start_person_info.toPlainText()
    w.kinship_older_button.click()
    assert 'Common ancestor groups: 2 · Connection paths: 2.' in w.start_person_info.toPlainText()
    w.kinship_matrix_checkbox.setChecked(True)
    w.kinship_older_button.click()
    assert w.kinship_connection_counter.text() == 'Connection 1 of 3'
    assert 'Common ancestor groups: 2 · Connection paths: 3.' in w.start_person_info.toPlainText()
    assert w.kinship_search_button.isHidden()
    w.kinship_older_button.click()
    assert 'Current connection: b → 2nd cousin' in w.start_person_info.toPlainText()
    w._set_language('de', persist=False)
    w.selected_list.setCurrentRow(1)
    assert w._kinship_catalog_task is None
    assert 'Aktuelle Verbindung: a → Cousin 2. Grades' in w.start_person_info.toPlainText()
    assert (w.start_rules, w.layout_options, w.selected_ids, doc) == before


def test_cancel_is_latched_retry_and_hide_paths(window, monkeypatch):
    force_background(monkeypatch)
    original = AncestryTask._command
    slow_worker(monkeypatch)
    w = window
    w._apply_document(alternate_document(), None, ['a', 'b'])
    w.show_kinship_path.setChecked(True)
    task = w._kinship_catalog_task
    beats = []
    timer = QTimer()
    timer.timeout.connect(lambda: beats.append(1))
    timer.start(20)
    try:
        wait_until(lambda: task._ready)
        QTest.qWait(65)
        w.kinship_search_button.click()
        wait_until(lambda: task._done, 1000)
        assert beats and task.cancel_requested
        assert 'abgebrochen' in w.start_person_info.toPlainText()
        assert 'Keine Verbindung' not in w.start_person_info.toPlainText()
        assert w.kinship_search_button.text() == 'Erneut suchen'
        assert not w._kinship_catalog_cache
        monkeypatch.setattr(AncestryTask, '_command', original)
        w.kinship_search_button.click()
        wait_until(lambda: ('a', 'b') in w._kinship_catalog_cache)
        assert len(w._kinship_catalog_cache[('a', 'b')]) == 3
        w.show_kinship_path.setChecked(False)
        assert w.kinship_search_button.isHidden()
        w.show_kinship_path.setChecked(True)
        assert w._kinship_catalog_task is None
    finally:
        timer.stop()


def test_document_change_and_close_cancel_old_process(window, monkeypatch):
    force_background(monkeypatch)
    slow_worker(monkeypatch)
    w = window
    w._apply_document(alternate_document(), None, ['a', 'b'])
    w.show_kinship_path.setChecked(True)
    task = w._kinship_catalog_task
    wait_until(lambda: task._ready)
    w._apply_document(relatives_document(), None, ['a', 'b'])
    wait_until(lambda: task._done, 1000)
    assert task.cancel_requested and not w._kinship_catalog_cache
    current = w._kinship_catalog_task
    if current is None:
        w.show_kinship_path.setChecked(True)
        current = w._kinship_catalog_task
    wait_until(lambda: current._ready)
    w.close()
    assert current._done and current.cancel_requested
    assert not w._kinship_catalog_cache


def test_queue_completes_all_visible_pairs_one_process_at_a_time(window, monkeypatch):
    force_background(monkeypatch)
    w = window
    w._apply_document(relatives_document(), None, ['a', 'b', 'c'])
    w.show_kinship_path.setChecked(True)
    assert len(w._kinship_catalog_tasks) == 1
    assert len(w._kinship_catalog_queue) == 1
    wait_until(lambda: not w._kinship_catalog_pending)
    assert not w._kinship_catalog_errors
    assert set(w._kinship_catalog_cache) == {('a', 'b'), ('a', 'c')}
    assert all(len(value) == 2 for value in w._kinship_catalog_cache.values())
    assert w.kinship_connection_counter.text() == 'Verbindung 0 von 2'


def test_small_search_failure_is_reported_without_false_negative(window, monkeypatch):
    w = window
    w._apply_document(alternate_document(), None, ['a', 'b'])
    def broken(*args):
        raise ValueError('Testdiagnose')
    monkeypatch.setattr(KinshipIndex, 'connection_catalog', broken)
    w.show_kinship_path.setChecked(True)
    assert 'Verbindungssuche fehlgeschlagen: Testdiagnose' in w.start_person_info.toPlainText()
    assert 'Keine Verbindung' not in w.start_person_info.toPlainText()
    assert w.kinship_search_button.text() == 'Erneut suchen'
