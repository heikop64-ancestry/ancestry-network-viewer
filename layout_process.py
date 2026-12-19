"""Responsive layout progress dialog with process-tree cancellation.

The routing implementation runs unchanged in an isolated Python process. The
GUI checks its latched cancellation request every 100 ms and also acts directly
on the click, even when the worker is in native Graphviz code. Windows job
containment includes descendants; it never terminates unrelated Python/dot jobs.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import pickle
import signal
import sys
import tempfile
import time

from PySide6.QtCore import QProcess, QProcessEnvironment, QSettings, QTimer, Qt
from PySide6.QtWidgets import (QApplication, QDialog, QFormLayout, QLabel, QProgressBar,
                               QPushButton, QSpinBox, QVBoxLayout)

from genealogy.layout_model import LayoutResult
from i18n import language, tr


class _WindowsLayoutJob:
    """An unnamed, non-inheritable Windows job owned only by the GUI process."""

    def __init__(self):
        import ctypes as c
        from ctypes import wintypes as w

        class BasicLimits(c.Structure):
            _fields_ = [('process_time', c.c_int64), ('job_time', c.c_int64),
                        ('flags', w.DWORD), ('min_working_set', c.c_size_t),
                        ('max_working_set', c.c_size_t), ('active_processes', w.DWORD),
                        ('affinity', c.c_size_t), ('priority', w.DWORD),
                        ('scheduling', w.DWORD)]

        class IoCounters(c.Structure):
            _fields_ = [(name, c.c_uint64) for name in (
                'reads', 'writes', 'others', 'read_bytes', 'write_bytes', 'other_bytes')]

        class ExtendedLimits(c.Structure):
            _fields_ = [('basic', BasicLimits), ('io', IoCounters),
                        ('process_memory', c.c_size_t), ('job_memory', c.c_size_t),
                        ('peak_process_memory', c.c_size_t), ('peak_job_memory', c.c_size_t)]

        self.api = c.WinDLL('kernel32', use_last_error=True)
        signatures = {
            'CreateJobObjectW': ([c.c_void_p, w.LPCWSTR], w.HANDLE),
            'SetInformationJobObject': ([w.HANDLE, c.c_int, c.c_void_p, w.DWORD], w.BOOL),
            'OpenProcess': ([w.DWORD, w.BOOL, w.DWORD], w.HANDLE),
            'AssignProcessToJobObject': ([w.HANDLE, w.HANDLE], w.BOOL),
            'TerminateJobObject': ([w.HANDLE, w.UINT], w.BOOL),
            'CloseHandle': ([w.HANDLE], w.BOOL),
        }
        for name, (args, result) in signatures.items():
            function = getattr(self.api, name)
            function.argtypes, function.restype = args, result
        self.handle = self.api.CreateJobObjectW(None, None)
        if not self.handle:
            raise c.WinError(c.get_last_error())
        limits = ExtendedLimits()
        limits.basic.flags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        if not self.api.SetInformationJobObject(self.handle, 9, c.byref(limits), c.sizeof(limits)):
            error = c.WinError(c.get_last_error())
            self.close()
            raise error

    def assign(self, pid):
        import ctypes as c
        # PROCESS_SET_QUOTA | PROCESS_TERMINATE
        process = self.api.OpenProcess(0x0100 | 0x0001, False, pid)
        if not process:
            raise c.WinError(c.get_last_error())
        try:
            if not self.api.AssignProcessToJobObject(self.handle, process):
                raise c.WinError(c.get_last_error())
        finally:
            self.api.CloseHandle(process)

    def terminate(self):
        import ctypes as c
        if self.handle and not self.api.TerminateJobObject(self.handle, 1):
            raise c.WinError(c.get_last_error())

    def close(self):
        if self.handle:
            self.api.CloseHandle(self.handle)
            self.handle = None


class LayoutCalculationDialog(QDialog):
    """Modal progress UI; modal event loop stays responsive during layout."""

    POLL_INTERVAL_MS = 100
    DEFAULT_LIMIT_MINUTES = 10
    LIMIT_SETTING = 'layout/time_limit_minutes'

    def __init__(self, layout_input, parent=None):
        super().__init__(parent)
        self.layout_input = layout_input
        self.geometry = None
        self.error = ''
        self.cancel_requested = False
        self.timed_out = False
        self._finished = False
        self._started = False
        self._ready = False
        self._job = None
        self._temporary = None
        self._stdout = b''
        self._stderr = b''
        self._began = time.monotonic()
        self._last_second = -1
        self.setWindowTitle(tr('Layout wird erstellt'))
        self.setMinimumWidth(440)
        self.setWindowModality(Qt.WindowModal)
        root = QVBoxLayout(self)
        self.status_label = QLabel(tr('Layoutberechnung wird vorbereitet…'))
        self.status_label.setWordWrap(True)
        self.status_label.setTextFormat(Qt.PlainText)
        root.addWidget(self.status_label)
        self.attempt_label = QLabel(tr('Platzierungsversuch: wird vorbereitet'))
        root.addWidget(self.attempt_label)
        self.progress = QProgressBar()
        self.progress.setRange(0, 0)  # No invented progress percentage.
        root.addWidget(self.progress)
        self.elapsed_label = QLabel()
        root.addWidget(self.elapsed_label)
        self.settings = QSettings('Ahnentafel-Generator', 'Ahnentafel-Generator')
        self.time_limit = QSpinBox()
        self.time_limit.setRange(1, 120)
        self.time_limit.setSuffix(' min')
        self.time_limit.setKeyboardTracking(False)
        self.time_limit.setToolTip(tr('Gilt ab Beginn der Layoutberechnung und für alle Versuche zusammen. Änderungen gelten sofort und werden für spätere Layoutläufe gespeichert.'))
        try:
            minutes = self.settings.value(self.LIMIT_SETTING, self.DEFAULT_LIMIT_MINUTES, int)
        except (TypeError, ValueError):
            minutes = self.DEFAULT_LIMIT_MINUTES
        self.time_limit.setValue(minutes)
        self.time_limit.valueChanged.connect(self._save_limit)
        limits = QFormLayout()
        limits.addRow(tr('Gesamtzeitlimit:'), self.time_limit)
        root.addLayout(limits)
        self.cancel_button = QPushButton(tr('Abbrechen'))
        self.cancel_button.setAutoDefault(False)
        self.cancel_button.clicked.connect(self.request_cancel)
        root.addWidget(self.cancel_button)
        self.process = QProcess(self)
        self.process.started.connect(self._process_started)
        self.process.readyReadStandardOutput.connect(self._read_stdout)
        self.process.readyReadStandardError.connect(self._read_stderr)
        self.process.finished.connect(self._process_finished)
        self.process.errorOccurred.connect(self._process_error)
        self.timer = QTimer(self)
        self.timer.setInterval(self.POLL_INTERVAL_MS)
        self.timer.timeout.connect(self._poll)
        app = QApplication.instance()
        if app is not None:
            app.aboutToQuit.connect(self._shutdown)

    def showEvent(self, event):
        super().showEvent(event)
        if not self._started:
            self._started = True
            self._began = time.monotonic()
            self.timer.start()
            QTimer.singleShot(0, self._start)

    def _command(self, directory):
        return sys.executable, ['-u', '-m', 'genealogy.layout_worker', str(directory)]

    def _start(self):
        if self._finished:
            return
        if self.cancel_requested or self._check_time_limit(time.monotonic()):
            self._complete()
            return
        try:
            self._temporary = tempfile.TemporaryDirectory(prefix='ancestry-layout-')
            directory = Path(self._temporary.name)
            with (directory / 'input.pickle').open('wb') as stream:
                pickle.dump((self.layout_input, language()), stream,
                            protocol=pickle.HIGHEST_PROTOCOL)
            if os.name == 'nt':
                self._job = _WindowsLayoutJob()
            self.process.setWorkingDirectory(str(Path(__file__).resolve().parent))
            environment = QProcessEnvironment.systemEnvironment()
            environment.insert('PYTHONIOENCODING', 'utf-8')
            self.process.setProcessEnvironment(environment)
            executable, arguments = self._command(directory)
            self.process.start(executable, arguments)
        except Exception as exc:
            self.error = str(exc)
            self._complete()

    def _process_started(self):
        try:
            if self._job is not None:
                self._job.assign(int(self.process.processId()))
        except Exception as exc:
            # Do not let an uncontained worker start any subprocesses.
            self.error = tr('Layoutprozess konnte nicht abgesichert gestartet werden: {0}', str(exc))
            self.process.kill()
            return
        if self.cancel_requested or self.timed_out:
            self._stop_process_tree()

    def _read_stdout(self):
        self._stdout += bytes(self.process.readAllStandardOutput())
        while b'\n' in self._stdout:
            line, self._stdout = self._stdout.split(b'\n', 1)
            if line.strip() == b'ready' and not self._ready:
                self._ready = True
                if self.cancel_requested or self.timed_out or self.error:
                    self._stop_process_tree()
                else:
                    # The worker waits for this until Windows containment is set.
                    self.process.write(b'start\n')
                    self.process.closeWriteChannel()
                    self.status_label.setText(tr('Personen werden platziert und Verbindungen geroutet…'))
            elif self._ready and not (self.cancel_requested or self.timed_out or self.error):
                try:
                    update = json.loads(line)
                except ValueError:
                    continue
                if not isinstance(update, dict) or not isinstance(update.get('message'), str):
                    continue
                attempt = update.get('attempt')
                if type(attempt) is int and attempt > 0:
                    self.attempt_label.setText(tr('Platzierungsversuch {0}', attempt))
                self.status_label.setText(update['message'])

    def _read_stderr(self):
        self._stderr = (self._stderr + bytes(self.process.readAllStandardError()))[-65536:]

    def _save_limit(self, minutes):
        self.settings.setValue(self.LIMIT_SETTING, minutes)
        if self._started and not self._finished:
            self._poll()

    def _check_time_limit(self, now):
        if not (self.timed_out or self.cancel_requested or self.error):
            minutes = self.time_limit.value()
            if now - self._began >= minutes * 60:
                self.timed_out = True
                self.error = tr('Das Gesamtzeitlimit von {0} min ist erreicht. Letzter Schritt: {1} – {2}',
                                minutes, self.attempt_label.text(), self.status_label.text())
                self.status_label.setText(tr('Zeitlimit erreicht. Layoutberechnung wird beendet…'))
                self.cancel_button.setEnabled(False)
                self.time_limit.setEnabled(False)
        return self.timed_out

    def _poll(self):
        if self._finished:
            return
        now = time.monotonic()
        if self._check_time_limit(now):
            if self.process.state() == QProcess.NotRunning:
                self._complete()
            else:
                self._stop_process_tree()
            return
        if self.cancel_requested:
            self._stop_process_tree()
        second = int(now - self._began)
        if second != self._last_second:
            self._last_second = second
            self.elapsed_label.setText(tr('{0} Personen · {1} Kanten · Laufzeit: {2} s',
                len(self.layout_input.nodes), len(self.layout_input.edges), second))

    def request_cancel(self):
        if self._finished or self.timed_out:
            return
        self.cancel_requested = True  # Latched until this run has fully stopped.
        self.cancel_button.setEnabled(False)
        self.time_limit.setEnabled(False)
        self.status_label.setText(tr('Layoutberechnung wird abgebrochen…'))
        self._stop_process_tree()

    def _stop_process_tree(self):
        if self.process.state() == QProcess.NotRunning:
            return
        if self._job is not None:
            # Closing the job is also the fail-safe if explicit termination fails.
            try:
                self._job.terminate()
            except OSError:
                pass
            finally:
                self._job.close()
        elif self._ready and os.name != 'nt':
            try:
                os.killpg(int(self.process.processId()), signal.SIGKILL)
            except ProcessLookupError:
                pass
        self.process.kill()

    def _process_error(self, error):
        if error == QProcess.FailedToStart:
            if not self.cancel_requested and not self.timed_out:
                self.error = tr('Layoutprozess konnte nicht gestartet werden: {0}', self.process.errorString())
            self._complete()

    def _process_finished(self, exit_code, exit_status):
        if self._finished:
            return
        self._read_stdout()
        self._read_stderr()
        self._check_time_limit(time.monotonic())
        if not self.cancel_requested and not self.error:
            try:
                directory = Path(self._temporary.name)
                if exit_code == 0 and exit_status == QProcess.NormalExit:
                    with (directory / 'result.pickle').open('rb') as stream:
                        self.geometry = pickle.load(stream)
                    if not isinstance(self.geometry, LayoutResult):
                        raise ValueError(tr('Ungültiges Ergebnis des Layoutprozesses.'))
                elif (directory / 'error.json').exists():
                    details = json.loads((directory / 'error.json').read_text(encoding='utf-8'))
                    self.error = details['traceback']
                else:
                    self.error = tr('Layoutprozess wurde unerwartet beendet (Code {0}).', exit_code)
                    if self._stderr:
                        self.error += '\n' + self._stderr.decode('utf-8', errors='replace')
            except Exception as exc:
                self.geometry = None
                self.error = str(exc)
        self._complete()

    def _complete(self):
        if self._finished:
            return
        self._finished = True
        self.timer.stop()
        if self._job is not None:
            self._job.close()
        if self._temporary is not None:
            self._temporary.cleanup()
        app = QApplication.instance()
        if app is not None:
            app.aboutToQuit.disconnect(self._shutdown)
        if self.cancel_requested:
            self.geometry = None
        self.done(QDialog.Accepted if self.geometry is not None and not self.error else QDialog.Rejected)

    def reject(self):
        if self._finished:
            super().reject()
        else:
            self.request_cancel()

    def closeEvent(self, event):
        if self._finished:
            super().closeEvent(event)
        else:
            event.ignore()
            self.request_cancel()

    def _shutdown(self):
        if not self._finished:
            self.request_cancel()
            self.process.waitForFinished(1000)
