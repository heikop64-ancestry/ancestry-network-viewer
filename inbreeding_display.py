"""Batch pedigree coefficients and share their presentation across analysis views."""
import html

from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import QTextBrowser

from ancestry_task import AncestryTask
from genealogy.analysis_graph import analysis_person_label
from i18n import language, tr


CHECKBOX = 'Inzest-Coeff. anzeigen'
TOOLTIP = ('Zeigt den Inzuchtkoeffizienten jeder dargestellten Person aus den biologischen '
           'Elternlinien im gesamten GEDCOM. Fehlende ältere Einträge können den Wert verringern. '
           'Bei fehlenden oder uneindeutigen biologischen Eltern ist er nicht berechenbar.')


def inbreeding_number(result):
    if result is None or result.partial and result.coefficient == 0:
        return None
    return result.coefficient


def inbreeding_digits(coefficient):
    percent = coefficient * 100
    if 0 < percent < 0.00000001:
        digits = '<0.00000001'
    else:
        digits = f'{percent:.8f}'.rstrip('0').rstrip('.') if percent else '0.00'
    return digits.replace('.', ',') if language() == 'de' else digits


class InbreedingDisplay(QObject):
    changed = Signal()

    def __init__(self, parent):
        super().__init__(parent)
        self.doc = None
        self._people = ()
        self._values = {}
        self._errors = set()
        self._task = None
        self._tasks = set()

    def request(self, document, people):
        if document is not self.doc:
            self._cancel()
            self.doc = document
            self._values.clear()
            self._errors.clear()
        self._people = tuple(dict.fromkeys(people))
        if not self._people:
            self._cancel()
            self._errors.clear()
        self._start_missing()

    def _start_missing(self):
        if self._task is not None:
            return
        missing = tuple(pid for pid in self._people if pid not in self._values and pid not in self._errors)
        if not missing:
            return
        task = AncestryTask({'kind': 'inbreeding', 'args': (self.doc, missing)}, self)
        self._tasks.add(task)
        self._task = task

        def finish(result=None, failed=False):
            self._tasks.discard(task)
            task.deleteLater()
            if self._task is not task:
                return
            self._task = None
            if failed:
                self._errors.update(missing)
            elif result is not None:
                self._values.update(result)
            else:
                return
            self.changed.emit()
            self._start_missing()

        task.succeeded.connect(finish)
        task.failed.connect(lambda _error: finish(failed=True))
        task.cancelled.connect(finish)
        task.start()

    def _cancel(self):
        if self._task is not None:
            task, self._task = self._task, None
            task.cancel()

    def shutdown(self):
        self._cancel()
        for task in tuple(self._tasks):
            task.process.waitForFinished(1000)

    def caption(self, pid):
        if pid in self._errors:
            return tr('Inzuchtkoeffizient: Berechnung fehlgeschlagen')
        if pid not in self._values:
            return tr('Inzuchtkoeffizient: wird berechnet …')
        result = self._values[pid]
        coefficient = inbreeding_number(result)
        if coefficient is None:
            return tr('Inzuchtkoeffizient: nicht berechenbar')
        digits = inbreeding_digits(coefficient)
        if result.partial:
            return tr('Inzuchtkoeffizient (Teilwert): {0} %', digits)
        return tr('Inzuchtkoeffizient: {0} %', digits)

    @staticmethod
    def graph_list(maximum_height=110):
        browser = QTextBrowser()
        if maximum_height is not None:
            browser.setMaximumHeight(maximum_height)
        browser.hide()
        return browser

    def render_graph_list(self, browser, document, people):
        browser.setVisible(bool(people))
        if people:
            browser.setToolTip(tr(TOOLTIP))
            scrollbar = browser.verticalScrollBar()
            scroll = scrollbar.value()
            browser.setHtml('<br>'.join(
                f'{html.escape(analysis_person_label(document, pid))} · {html.escape(self.caption(pid))}'
                for pid in people))
            scrollbar.setValue(scroll)
