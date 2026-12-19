import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

import pytest
from PySide6.QtCore import QProcess, QSettings, QTimer, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QDialog

from genealogy.layout_engine import layout_graph
from genealogy.layout_model import LayoutInput, LayoutNode, LayoutOptions
from i18n import set_language
from layout_process import LayoutCalculationDialog
from test_layout_engine_family_grid import _family_layout


@pytest.fixture(scope='module')
def app():
    return QApplication.instance() or QApplication([])


def process_alive(pid):
    if os.name == 'nt':
        import ctypes as c
        from ctypes import wintypes as w
        api = c.WinDLL('kernel32', use_last_error=True)
        api.OpenProcess.argtypes = [w.DWORD, w.BOOL, w.DWORD]
        api.OpenProcess.restype = w.HANDLE
        api.WaitForSingleObject.argtypes = [w.HANDLE, w.DWORD]
        api.WaitForSingleObject.restype = w.DWORD
        api.CloseHandle.argtypes = [w.HANDLE]
        handle = api.OpenProcess(0x00100000, False, pid)  # SYNCHRONIZE
        if not handle:
            return False
        try:
            return api.WaitForSingleObject(handle, 0) == 0x102  # WAIT_TIMEOUT
        finally:
            api.CloseHandle(handle)
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False


def run_dialog(dialog, timeout=10000):
    watchdog = QTimer()
    watchdog.setSingleShot(True)
    watchdog.timeout.connect(dialog.request_cancel)
    watchdog.start(timeout)
    code = dialog.exec()
    timed_out = not watchdog.isActive()
    watchdog.stop()
    assert not timed_out, 'Layout dialog stopped responding or worker did not finish'
    return code


@pytest.mark.parametrize('engine', ['family_grid', 'family_grid_fast'])
def test_worker_preserves_complete_geometry_and_language(app, engine, monkeypatch):
    from dataclasses import replace
    set_language('en')
    try:
        layout = _family_layout()
        layout = replace(layout, options=replace(layout.options, engine=engine))
        expected = layout_graph(layout)
        dialog = LayoutCalculationDialog(layout)
        steps = []
        set_status_text = dialog.status_label.setText

        def watch_status(text):
            steps.append(text)
            set_status_text(text)

        monkeypatch.setattr(dialog.status_label, 'setText', watch_status)
        assert dialog.windowTitle() == 'Creating layout'
        assert dialog.cancel_button.text() == 'Cancel'
        assert run_dialog(dialog) == QDialog.Accepted
        assert dialog.attempt_label.text() == 'Placement attempt 1'
        assert 'Graphviz is placing people…' in steps
        assert 'Routing partner connections (1 of 1)' in steps
        assert 'Routing child branches (2 of 2)' in steps
        # Fast diagnostics contain an actual runtime, which naturally varies.
        assert replace(dialog.geometry, diagnostics=()) == replace(expected, diagnostics=())
        assert dialog.geometry.routing_attempt_seconds
        assert all(seconds > 0 for seconds in dialog.geometry.routing_attempt_seconds)
        normalize = lambda messages: tuple(re.sub(r'\([\d.]+ s\)', '(elapsed)', line)
                                           for line in messages)
        assert normalize(dialog.geometry.diagnostics) == normalize(expected.diagnostics)
        assert not dialog.error and not dialog.cancel_requested
        assert dialog.process.state() == QProcess.NotRunning
        assert not Path(dialog._temporary.name).exists()
    finally:
        set_language('de')


def test_routing_duration_is_visible_in_both_debug_reports(app):
    from dataclasses import replace
    from main import LayoutPreviewDialog
    layout = _family_layout()
    geometry = replace(layout_graph(layout), routing_attempt_seconds=(12.5, 23.75))
    dialog = LayoutPreviewDialog(layout, geometry)
    try:
        report = dialog._build_debug_report()
        assert 'Routingdauer gesamt (ohne Platzierung): 36.25 s' in report
        assert 'Routingversuch 1: 12.50 s' in report
        assert 'Routingversuch 2: 23.75 s' in report
        dialog._inspect_route_segment(dialog.route_items[0])
        assert 'Routingdauer gesamt (ohne Platzierung): 36.25 s' in dialog.route_inspector_dialog.report_edit.toPlainText()
        set_language('en')
        assert 'Total routing time (excluding placement): 36.25 s' in dialog._build_debug_report()
    finally:
        set_language('de')
        dialog.close()


def test_worker_uses_same_actual_font_metrics_for_larger_font_ratio(app):
    from dataclasses import replace
    layout = _family_layout()
    layout = replace(layout, options=replace(layout.options, font_ratio=1.8))
    expected = layout_graph(layout)
    dialog = LayoutCalculationDialog(layout)
    assert run_dialog(dialog) == QDialog.Accepted
    assert dialog.geometry.node_rects == expected.node_rects
    assert dialog.geometry.routes == expected.routes


@pytest.mark.parametrize('action,mode', [
    ('click', 'cpu'), ('close', 'native'), ('escape', 'native'), ('shutdown', 'cpu'),
    ('time_limit', 'native'),
])
def test_one_click_or_close_stops_busy_worker_and_its_child(app, tmp_path, monkeypatch, action, mode):
    # Simulate both a Python-bound router and waiting inside a native subprocess.
    # A descendant stands in for Graphviz. No cooperative check is made by either
    # process: cancellation must still succeed, and unrelated work must survive.
    worker = r'''
import json, os, subprocess, sys, time
from pathlib import Path
if os.name != 'nt': os.setsid()
print('ready', flush=True)
if sys.stdin.buffer.readline().strip() != b'start': sys.exit(2)
child = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'],
    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
pending = Path(sys.argv[2] + '.pending')
pending.write_text(json.dumps([os.getpid(), child.pid]))
print(json.dumps({'attempt': 3, 'message': 'Test-Routenschritt'}), flush=True)
pending.replace(sys.argv[2])
if sys.argv[3] == 'native': child.wait()
else:
    while True: pass
'''
    pid_file = tmp_path / 'pids.json'
    if action == 'time_limit':
        import layout_process
        settings = QSettings(str(tmp_path / 'layout.ini'), QSettings.IniFormat)
        monkeypatch.setattr(layout_process, 'QSettings', lambda *args: settings)
    dialog = LayoutCalculationDialog(LayoutInput((LayoutNode('p', 'Person'),), ()))
    if action == 'time_limit':
        assert dialog.time_limit.value() == 10
        dialog.time_limit.setValue(2)
    monkeypatch.setattr(dialog, '_command', lambda directory: (
        sys.executable, ['-u', '-c', worker, str(directory), str(pid_file), mode]))
    unrelated = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    ticks = []
    cancelled_at = []
    temporary_directory = []
    heartbeat = QTimer()
    heartbeat.setInterval(40)

    def tick():
        ticks.append(time.monotonic())
        if action == 'time_limit' and dialog.status_label.text() != 'Test-Routenschritt':
            return
        if pid_file.exists() and len(ticks) >= 8 and not cancelled_at:
            cancelled_at.append(time.monotonic())
            temporary_directory.append(dialog._temporary.name)
            if action == 'click':
                QTest.mouseClick(dialog.cancel_button, Qt.LeftButton)
            elif action == 'close':
                dialog.close()
            elif action == 'escape':
                QTest.keyClick(dialog, Qt.Key_Escape)
            elif action == 'time_limit':
                # Put the current run past one minute, but below the current
                # two-minute limit. Shorten it while the native child is busy.
                dialog._began = time.monotonic() - 70
                dialog.time_limit.setValue(1)
            else:
                dialog._shutdown()

    heartbeat.timeout.connect(tick)
    heartbeat.start()
    try:
        assert run_dialog(dialog) == QDialog.Rejected
        assert cancelled_at and time.monotonic() - cancelled_at[0] < 1.0
        assert dialog.timer.interval() <= 1000
        assert dialog.cancel_requested == (action != 'time_limit')
        assert dialog.timed_out == (action == 'time_limit')
        assert not dialog.cancel_button.isEnabled()
        assert dialog.geometry is None
        if action == 'time_limit':
            assert 'Gesamtzeitlimit von 1 min' in dialog.error
            assert 'Platzierungsversuch 3' in dialog.error and 'Test-Routenschritt' in dialog.error
            next_run = LayoutCalculationDialog(dialog.layout_input)
            assert next_run.time_limit.value() == 1
            next_run._shutdown()
        else:
            assert not dialog.error
        assert len(ticks) >= 8  # GUI heartbeat continued while worker was busy.
        pids = json.loads(pid_file.read_text())
        for _ in range(20):
            if not any(process_alive(pid) for pid in pids):
                break
            QTest.qWait(20)
        assert not any(process_alive(pid) for pid in pids)
        assert unrelated.poll() is None
        assert not Path(temporary_directory[0]).exists()
    finally:
        heartbeat.stop()
        dialog.request_cancel()
        unrelated.kill()
        unrelated.wait(timeout=5)


def test_cancel_before_start_discards_run_and_allows_next_run(app):
    layout = LayoutInput((), (), LayoutOptions())
    dialog = LayoutCalculationDialog(layout)
    dialog.request_cancel()
    assert run_dialog(dialog) == QDialog.Rejected
    assert dialog.cancel_requested and dialog.geometry is None
    assert dialog._temporary is None
    next_run = LayoutCalculationDialog(layout)
    assert run_dialog(next_run) == QDialog.Accepted
    assert next_run.geometry == layout_graph(layout)


def test_actual_large_layout_can_be_cancelled_and_restarted(app):
    from genealogy.layout_model import LayoutEdge
    nodes = tuple(LayoutNode(str(i), f'Person {i}') for i in range(490))
    edges = tuple(LayoutEdge(str(i), str((i - 1) // 2), str(i),
                            'biological_parent_child', f'f{(i - 1) // 2}', 'father')
                  for i in range(1, 490))
    layout = LayoutInput(nodes, edges)
    dialog = LayoutCalculationDialog(layout)
    requested = []
    monitor = QTimer()
    monitor.setInterval(100)

    def cancel_after_start():
        if dialog._ready and not requested:
            requested.append(time.monotonic())
            dialog.cancel_button.click()

    monitor.timeout.connect(cancel_after_start)
    monitor.start()
    try:
        assert run_dialog(dialog) == QDialog.Rejected
        assert requested and time.monotonic() - requested[0] < 1.0
        assert dialog.cancel_requested and dialog.geometry is None
        assert len(layout.nodes) == 490 and len(layout.edges) == 489
        next_run = LayoutCalculationDialog(_family_layout())
        assert run_dialog(next_run) == QDialog.Accepted
        assert next_run.geometry is not None
    finally:
        monitor.stop()


def test_missing_interpreter_reports_error_and_cleans_up(app, monkeypatch):
    dialog = LayoutCalculationDialog(LayoutInput((), ()))
    monkeypatch.setattr(dialog, '_command', lambda directory: (
        str(directory / 'missing-python.exe'), []))
    assert run_dialog(dialog) == QDialog.Rejected
    assert 'nicht gestartet' in dialog.error
    assert not dialog.cancel_requested and dialog.geometry is None
    assert not Path(dialog._temporary.name).exists()


def test_worker_failure_is_reported_instead_of_showing_partial_geometry(app, monkeypatch):
    worker = r'''
import json, os, sys
from pathlib import Path
if os.name != 'nt': os.setsid()
print('ready', flush=True)
sys.stdin.buffer.readline()
(Path(sys.argv[1])/'error.json').write_text(json.dumps({
    'message':'failed', 'traceback':'RuntimeError: routing failed'}))
sys.exit(1)
'''
    dialog = LayoutCalculationDialog(LayoutInput((), ()))
    monkeypatch.setattr(dialog, '_command', lambda directory: (
        sys.executable, ['-u', '-c', worker, str(directory)]))
    assert run_dialog(dialog) == QDialog.Rejected
    assert dialog.error == 'RuntimeError: routing failed'
    assert dialog.geometry is None


def test_results_window_keeps_calculation_after_cancel(app, monkeypatch):
    import main
    from genealogy.siblings import SiblingSettings, calculate_siblings
    from genealogy.side_lines import SideLineResult
    from genealogy.start_rules import StartPersonRules, calculate_multiple_start_persons
    from test_language_ui import document

    class CancelledDialog:
        cancel_requested = True

        def __init__(self, layout, parent):
            self.parent = parent

        def exec(self):
            assert not self.parent.layout_button.isEnabled()
            return QDialog.Rejected

        def deleteLater(self):
            pass

    def unexpected_preview(*args, **kwargs):
        pytest.fail('A cancelled run must not open a preview')

    doc = document()
    calculation = calculate_multiple_start_persons(doc, [StartPersonRules('a', True, False)])
    siblings = calculate_siblings(doc, calculation, SiblingSettings())
    window = main.CalculationResultsDialog(doc, calculation, siblings, SideLineResult(), '')
    before = (set(calculation.people), window.table.rowCount())
    monkeypatch.setattr(main, 'LayoutCalculationDialog', CancelledDialog)
    monkeypatch.setattr(main, 'LayoutPreviewDialog', unexpected_preview)
    window._open_layout_preview()
    assert window.layout_button.isEnabled()
    assert (set(calculation.people), window.table.rowCount()) == before
    window.close()
