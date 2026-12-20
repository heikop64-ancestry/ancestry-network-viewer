"""Nonmodal, cancellable analysis task using the layout process containment."""
import json
import os
from pathlib import Path
import pickle
import signal
import sys
import tempfile

from PySide6.QtCore import QObject, QProcess, QProcessEnvironment, QTimer, Signal
from PySide6.QtWidgets import QApplication
from i18n import language, tr
from layout_process import _WindowsLayoutJob


class AncestryTask(QObject):
    succeeded = Signal(object)
    failed = Signal(str)
    cancelled = Signal()

    def __init__(self, request, parent=None):
        super().__init__(parent)
        self.request = request
        self.cancel_requested = False
        self._done = False
        self._temporary = None
        self._job = None
        self._ready = False
        self._output = b''
        self._error = ''
        self.process = QProcess(self)
        self.process.started.connect(self._started)
        self.process.readyReadStandardOutput.connect(self._read)
        self.process.finished.connect(self._finished)
        self.process.errorOccurred.connect(self._process_error)
        self.timer = QTimer(self)
        self.timer.setInterval(100)
        self.timer.timeout.connect(self._poll)
        QApplication.instance().aboutToQuit.connect(self._shutdown)

    def start(self):
        self.timer.start()
        QTimer.singleShot(0, self._start)

    def _command(self, directory):
        return sys.executable, ['-u', '-m', 'genealogy.analysis_worker', str(directory)]

    def _start(self):
        if self._done:
            return
        if self.cancel_requested:
            self._complete()
            return
        try:
            self._temporary = tempfile.TemporaryDirectory(prefix='ancestry-analysis-')
            directory = Path(self._temporary.name)
            with (directory / 'input.pickle').open('wb') as stream:
                pickle.dump((self.request, language()), stream, protocol=pickle.HIGHEST_PROTOCOL)
            if os.name == 'nt':
                self._job = _WindowsLayoutJob()
            self.process.setWorkingDirectory(str(Path(__file__).resolve().parent))
            env = QProcessEnvironment.systemEnvironment()
            env.insert('PYTHONIOENCODING', 'utf-8')
            self.process.setProcessEnvironment(env)
            program, arguments = self._command(directory)
            self.process.start(program, arguments)
        except Exception as exc:
            self._error = str(exc)
            self._complete()

    def _started(self):
        try:
            if self._job is not None:
                self._job.assign(int(self.process.processId()))
        except Exception as exc:
            self._error = str(exc)
            self.process.kill()
        if self.cancel_requested:
            self._stop()

    def _read(self):
        self._output += bytes(self.process.readAllStandardOutput())
        while b'\n' in self._output:
            line, self._output = self._output.split(b'\n', 1)
            if line.strip() == b'ready' and not self._ready:
                self._ready = True
                if self.cancel_requested or self._error:
                    self._stop()
                else:
                    self.process.write(b'start\n')
                    self.process.closeWriteChannel()

    def cancel(self):
        if not self._done:
            self.cancel_requested = True
            self._stop()

    def _poll(self):
        if self.cancel_requested:
            self._stop()

    def _stop(self):
        if self.process.state() == QProcess.NotRunning:
            return
        if self._job is not None:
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
            self._error = self.process.errorString()
            self._complete()

    def _finished(self, code, status):
        result = None
        if not self.cancel_requested and not self._error:
            try:
                directory = Path(self._temporary.name)
                if code == 0 and status == QProcess.NormalExit:
                    with (directory / 'result.pickle').open('rb') as stream:
                        result = pickle.load(stream)
                elif (directory / 'error.json').exists():
                    try:
                        detail = json.loads((directory / 'error.json').read_text(encoding='utf-8'))
                        self._error = detail.get('message') or tr('Analyseprozess wurde unerwartet beendet (Code {0}).', code)
                    except (ValueError, OSError, AttributeError):
                        self._error = tr('Analyseprozess wurde unerwartet beendet (Code {0}).', code)
                    if self._error == 'MemoryError':
                        if self.request['kind'] == 'inbreeding':
                            self._error = tr('Für die Berechnung der Inzuchtkoeffizienten war nicht genügend Arbeitsspeicher verfügbar.')
                        else:
                            self._error = tr('Für die Verbindungssuche war nicht genügend Arbeitsspeicher verfügbar. Bitte die vollständige Verbindungsmatrix ausschalten.')
                else:
                    self._error = tr('Analyseprozess wurde unerwartet beendet (Code {0}).', code)
            except Exception as exc:
                self._error = str(exc) or type(exc).__name__
        self._complete(result)

    def _complete(self, result=None):
        if self._done:
            return
        self._done = True
        self.timer.stop()
        if self._job is not None:
            self._job.close()
        if self._temporary is not None:
            self._temporary.cleanup()
        QApplication.instance().aboutToQuit.disconnect(self._shutdown)
        if self.cancel_requested:
            self.cancelled.emit()
        elif self._error:
            self.failed.emit(self._error)
        else:
            self.succeeded.emit(result)

    def _shutdown(self):
        self.cancel()
        self.process.waitForFinished(1000)
