"""On-demand relative search; separate from network rules and their results."""
from collections import defaultdict
import html
import re
import unicodedata

from PySide6.QtCore import QSignalBlocker, Qt
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QGridLayout,
    QLabel, QComboBox, QCheckBox, QPushButton, QTextBrowser, QStackedWidget, QSizePolicy)

from ancestry_task import AncestryTask
from genealogy.analysis_graph import analysis_person_label, build_connection_layout
from genealogy.kinship import _term
from clipboard_export import copy_browser
from genealogy.relative_search import (RELATIONS, DIRECT, COUSINS, MAX_DEGREE,
    MAX_GENERATION, RelativeSearchSettings, relationship_steps)
from i18n import tr, language
from inbreeding_display import CHECKBOX, TOOLTIP, InbreedingDisplay
from layout_process import LayoutCalculationDialog
from search_filters import birth_year, name_parts


_SORT_ORDERS = (
    ('degree', 'Jüngster Grad'), ('surname', 'Nachname'),
    ('given', 'Vorname'), ('birth', 'Geburtsjahr'), ('dna', 'DNA-Gleichheit'),
)


def _name_sort_key(name):
    letters = unicodedata.normalize('NFKD', name.casefold())
    return ''.join(letter for letter in letters if not unicodedata.combining(letter))


def _dna_caption(relatedness):
    if relatedness.coefficient == 0 and relatedness.partial:
        return tr('DNA-Verwandtschaft: aus eindeutigen Linien nicht berechenbar')
    percentage = 100 * relatedness.coefficient
    digits = f'{percentage:.8f}'.rstrip('0').rstrip('.')
    if 0 < percentage < 0.00000001:
        digits = '<0.00000001'
    if language() == 'de':
        digits = digits.replace('.', ',')
    if relatedness.partial:
        return tr('DNA-Verwandtschaft (Teilwert aus eindeutigen Linien): {0} %', digits)
    return tr('DNA-Verwandtschaft (Stammbaum): {0} %', digits)


def _sortable_dna_value(relatedness):
    if relatedness is None or relatedness.partial and relatedness.coefficient == 0:
        return None
    return relatedness.coefficient


def generation_caption(kind, level):
    sex = next(r[2] for r in RELATIONS if r[0] == kind)
    if kind in COUSINS:
        return tr('Gleiche Generation')
    if language() == 'de' and kind in {'grandfather','grandmother'}:
        base = 'Opa' if kind == 'grandfather' else 'Oma'
        if level == 0: return base
        if level == 1: return 'Ur'+base.lower()
        if level == 2: return 'Urur-'+base
        return f'{level}×Ur-{base}'
    up,down = relationship_steps(kind,1,level)
    text = _term(up,down,sex)
    if language() == 'de':
        match = re.match(r'^((?:ur){3,})(groß.*)$',text,re.I)
        if match: return f'{len(match[1])//2}×Ur-{match[2].capitalize()}'
    else:
        match = re.match(r'^((?:great-){3,})(.*)$',text,re.I)
        if match: return f'{match[1].lower().count("great-")}×great-{match[2]}'
    return text


class RelativeSearchPanel(QWidget):
    def __init__(self, tabs, options, preview_factory, person_details, parent=None):
        super().__init__(parent)
        self.tabs, self.options = tabs, options
        self.preview_factory, self.person_details = preview_factory, person_details
        self.doc = self.start = None
        self._task = None
        self._tasks = set()
        self._token = 0
        self._hits = None
        self._dna_ready = False
        self._inbreeding = InbreedingDisplay(self)
        self._viewer = None
        self._current_graph = None
        self._graph_cache = {}
        self._message = ('Bitte eine Startperson markieren und Berechnen drücken.', ())
        root = QVBoxLayout(self)
        self.start_label = QLabel()
        self.start_label.setTextFormat(Qt.PlainText)
        self.start_label.setWordWrap(True)
        root.addWidget(self.start_label)
        grid = QGridLayout()
        root.addLayout(grid)
        self.kind_label = QLabel()
        self.kind = QComboBox()
        for value,caption,sex in RELATIONS: self.kind.addItem(tr(caption),value)
        self.both = QCheckBox()
        self.both.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        grid.addWidget(self.kind_label,0,0)
        grid.addWidget(self.kind,0,1)
        grid.addWidget(self.both,0,2,1,2)
        self.generation_label = QLabel()
        self.generation = QComboBox()
        grid.addWidget(self.generation_label,1,0)
        grid.addWidget(self.generation,1,1,1,3)
        self.degree_label = QLabel()
        self.degree = QComboBox()
        self.range = QCheckBox()
        self.range.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        self.until_label = QLabel()
        self.until = QComboBox()
        for n in range(1,MAX_DEGREE+1):
            self.degree.addItem(f'{n}.',n)
            self.until.addItem(f'{n}.',n)
        end = QWidget()
        end_row = QHBoxLayout(end)
        end_row.setContentsMargins(0,0,0,0)
        end_row.addWidget(self.until_label)
        end_row.addWidget(self.until,1)
        grid.addWidget(self.degree_label,2,0)
        grid.addWidget(self.degree,2,1)
        grid.addWidget(self.range,2,2)
        grid.addWidget(end,2,3)
        self.sort_label = QLabel()
        self.sort_order = QComboBox()
        for value, caption in _SORT_ORDERS:
            self.sort_order.addItem(tr(caption), value)
        self.calculate_dna = QCheckBox()
        self.calculate_dna.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        grid.addWidget(self.sort_label, 3, 0)
        grid.addWidget(self.sort_order, 3, 1)
        grid.addWidget(self.calculate_dna, 3, 2, 1, 2)
        self.show_inbreeding = QCheckBox()
        self.show_inbreeding.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        grid.addWidget(self.show_inbreeding, 4, 2, 1, 2)
        grid.setColumnStretch(1,1)
        grid.setColumnStretch(3,1)
        actions = QHBoxLayout()
        self.calculate_button = QPushButton()
        self.cancel_button = QPushButton()
        actions.addWidget(self.calculate_button)
        actions.addWidget(self.cancel_button)
        self.copy_button=QPushButton()
        self.copy_button.clicked.connect(lambda:copy_browser(self.results))
        actions.addWidget(self.copy_button)
        root.addLayout(actions)
        self.status = QLabel()
        self.status.setTextFormat(Qt.PlainText)
        self.status.setWordWrap(True)
        root.addWidget(self.status)
        self.stack = QStackedWidget()
        root.addWidget(self.stack,1)
        self.results = QTextBrowser()
        self.results.setOpenLinks(False)
        self.results.setOpenExternalLinks(False)
        self.results.anchorClicked.connect(self._open_graph)
        self.stack.addWidget(self.results)
        self.graph_page = QWidget()
        self.graph_layout = QVBoxLayout(self.graph_page)
        self.graph_layout.setContentsMargins(0,0,0,0)
        toolbar = QHBoxLayout()
        self.back_button = QPushButton()
        self.large_button = QPushButton()
        self.back_button.clicked.connect(lambda: self.stack.setCurrentIndex(0))
        self.large_button.clicked.connect(self._large_graph)
        toolbar.addWidget(self.back_button)
        toolbar.addWidget(self.large_button)
        self.graph_layout.addLayout(toolbar)
        self._graph_inbreeding = self._inbreeding.graph_list()
        self.graph_layout.addWidget(self._graph_inbreeding)
        self.stack.addWidget(self.graph_page)
        tabs.addTab(self,tr('Verwandtensuche'))
        self.kind.currentIndexChanged.connect(self._kind_changed)
        for combo in (self.generation,self.degree,self.until):
            combo.currentIndexChanged.connect(self._query_changed)
        self.range.toggled.connect(self._query_changed)
        self.both.toggled.connect(self._query_changed)
        self.sort_order.currentIndexChanged.connect(self._render_results)
        self.calculate_dna.toggled.connect(self._dna_changed)
        self.show_inbreeding.toggled.connect(self._refresh_inbreeding)
        self._inbreeding.changed.connect(self._refresh_inbreeding)
        self.stack.currentChanged.connect(self._refresh_inbreeding)
        self.calculate_button.clicked.connect(self.calculate)
        self.cancel_button.clicked.connect(self.cancel)
        self.retranslate()

    def settings(self):
        kind = self.kind.currentData()
        direct = kind in DIRECT
        return RelativeSearchSettings(kind,
            1 if direct else self.degree.currentData(),
            1 if direct else self.until.currentData() if self.range.isChecked() else self.degree.currentData(),
            0 if kind in COUSINS else self.generation.currentData(),
            self.both.isChecked(), calculate_dna=self.calculate_dna.isChecked())

    def _generation_items(self):
        previous = self.generation.currentData() or 0
        blocker = QSignalBlocker(self.generation)
        self.generation.clear()
        kind = self.kind.currentData()
        for level in range(1 if kind in COUSINS else MAX_GENERATION+1):
            self.generation.addItem(generation_caption(kind,level),level)
        self.generation.setCurrentIndex(max(0,self.generation.findData(previous)))
        del blocker

    def _kind_changed(self, *_):
        self._generation_items()
        self._query_changed()

    def _controls(self):
        valid = self.doc is not None and self.start in self.doc.people
        direct = self.kind.currentData() in DIRECT
        active_range = self.range.isChecked() and not direct
        self.kind.setEnabled(valid)
        self.both.setEnabled(valid)
        self.generation.setEnabled(valid and self.kind.currentData() not in COUSINS)
        self.generation_label.setEnabled(self.generation.isEnabled())
        self.degree.setEnabled(valid and not direct)
        self.degree_label.setEnabled(self.degree.isEnabled())
        self.range.setEnabled(valid and not direct)
        self.until.setEnabled(valid and active_range)
        self.until_label.setEnabled(self.until.isEnabled())
        self.sort_order.setEnabled(valid)
        self.sort_label.setEnabled(valid)
        dna_sort = self.sort_order.findData('dna')
        dna_available = self._dna_ready and any(
            _sortable_dna_value(hit.dna_relatedness) is not None for hit in self._hits or ()
        )
        self.sort_order.model().item(dna_sort).setEnabled(dna_available)
        if not dna_available and self.sort_order.currentData() == 'dna':
            with QSignalBlocker(self.sort_order):
                self.sort_order.setCurrentIndex(self.sort_order.findData('degree'))
        self.calculate_dna.setEnabled(valid and self._task is None)
        self.show_inbreeding.setEnabled(valid)
        self.degree_label.setText(tr('von Grad:') if active_range else tr('Grad:'))
        if self.until.currentData() < self.degree.currentData():
            blocker = QSignalBlocker(self.until)
            self.until.setCurrentIndex(self.until.findData(self.degree.currentData()))
            del blocker
        self.calculate_button.setEnabled(valid and self._task is None)
        self.cancel_button.setEnabled(self._task is not None)
        self.copy_button.setEnabled(self._hits is not None and self._task is None)

    def set_context(self, doc, start):
        if doc is self.doc and start == self.start: return
        self.cancel(silent=True)
        self.doc,self.start = doc,start
        self._hits = None
        self._dna_ready = False
        self._clear_graph()
        self.results.clear()
        self._set_message('Bitte eine Startperson markieren und Berechnen drücken.')
        self.retranslate()

    def _query_changed(self, *_):
        self.cancel(silent=True)
        self._hits = None
        self._dna_ready = False
        self._clear_graph()
        self.results.clear()
        self._set_message('Suchauswahl geändert. Bitte Berechnen drücken.')
        self._controls()
        self._refresh_inbreeding()

    def _set_message(self, source, *args):
        self._message = source,args
        self.status.setText(tr(source,*args))

    def calculate(self, *_):
        if self.doc is None or self.start not in self.doc.people: return
        self.cancel(silent=True)
        self._hits = None
        self._dna_ready = False
        self.results.clear()
        self._clear_graph()
        settings = self.settings()
        self._run_search(
            {'kind': 'relatives', 'args': (self.doc, self.start, settings)},
            'Verwandtensuche läuft im Hintergrund …',
            lambda hits: self._show_hits(hits, settings.calculate_dna),
        )

    def _dna_changed(self, checked):
        if checked and self._hits and not self._dna_ready and self._task is None:
            self._run_search(
                {'kind': 'relative_dna', 'args': (self.doc, self.start, self._hits)},
                'DNA-Verwandtschaft wird berechnet …',
                lambda hits: self._show_hits(hits, True),
            )
        elif self._hits is not None:
            self._render_results()

    def _show_hits(self, hits, dna_ready):
        self._hits = tuple(hits)
        self._dna_ready = dna_ready
        self._refresh_inbreeding()

    def _run_search(self, request, message, receive):
        token = self._token
        task = AncestryTask(request, self)
        self._task = task
        self._tasks.add(task)
        self._set_message(message)
        self._controls()
        def finish(result=None, error=None, cancelled=False):
            self._tasks.discard(task)
            task.deleteLater()
            if token != self._token: return
            self._task = None
            if error: self._set_message('Verwandtensuche fehlgeschlagen: {0}',error)
            elif cancelled: self._set_message('Verwandtensuche abgebrochen.')
            else:
                receive(result)
            self._controls()
        task.succeeded.connect(finish)
        task.failed.connect(lambda error:finish(error=error))
        task.cancelled.connect(lambda:finish(cancelled=True))
        task.start()

    def cancel(self, _checked=False, silent=False):
        self._token += 1
        if self._task is not None:
            self._task.cancel()
            self._task = None
            if not silent: self._set_message('Verwandtensuche abgebrochen.')
        self._controls()

    def shutdown(self):
        self._inbreeding.shutdown()
        self.cancel(silent=True)
        for task in tuple(self._tasks):
            task.cancel()
            task.process.waitForFinished(1000)

    def _refresh_inbreeding(self, *_):
        shown = self.show_inbreeding.isChecked() and self.doc is not None
        graph_people = ()
        people = ()
        if shown and self.start in self.doc.people:
            people = (self.start, *(hit.person_xref for hit in self._hits or ()))
            if self.stack.currentIndex() == 1 and self._current_graph is not None:
                graph_people = tuple(node.xref for node in self._current_graph[0].nodes)
        self._inbreeding.request(self.doc, (*people, *graph_people))
        self._inbreeding.render_graph_list(self._graph_inbreeding, self.doc, graph_people)
        caption = tr('Bezugsperson: {0}', analysis_person_label(self.doc, self.start)) if (
            self.doc is not None and self.start in self.doc.people) else tr('Startperson auswählen')
        if people:
            caption += ' · ' + self._inbreeding.caption(self.start)
        self.start_label.setText(caption)
        self._render_results()

    def _render_results(self, *_):
        if self._hits is None:
            self.results.clear()
            return
        grouped = defaultdict(list)
        for index,hit in enumerate(self._hits): grouped[hit.person_xref].append((index,hit))
        order = self.sort_order.currentData()

        def sort_key(pid):
            person = self.doc.people[pid]
            given, surname = map(_name_sort_key, name_parts(person))
            surname_key = (not surname, surname, given, pid)
            if order == 'given':
                return (not given, given, *surname_key)
            if order == 'birth':
                year = birth_year(person.birth_date)
                return (not year, int(year) if year else 0, *surname_key)
            if order == 'dna':
                value = _sortable_dna_value(grouped[pid][0][1].dna_relatedness)
                return (value is None, -value if value is not None else 0, *surname_key)
            if order == 'degree':
                return (min(hit.degree for _, hit in grouped[pid]), *surname_key)
            return surname_key

        sections = []
        for pid in sorted(grouped, key=sort_key):
            sections.append('<p><b>'+html.escape(analysis_person_label(self.doc,pid))+'</b><br>')
            rows=[]
            relatedness = grouped[pid][0][1].dna_relatedness
            if self.calculate_dna.isChecked() and relatedness is not None:
                rows.append(html.escape(_dna_caption(relatedness)))
            if self.show_inbreeding.isChecked():
                rows.append(html.escape(self._inbreeding.caption(pid)))
            for index,hit in sorted(grouped[pid], key=lambda item: item[1].degree):
                term=_term(hit.up,hit.down,self.doc.people[pid].sex.upper())
                rows.append('<u>'+html.escape(term)+'</u> · '
                            f'<a href="relative-graph:{index}">'+html.escape(tr('Grafik anzeigen'))+'</a>')
            sections.append('<br>'.join(rows)+'</p><hr>')
        self.results.setHtml(''.join(sections))
        if self._task is None:
            if grouped: self._set_message('Treffer: {0} Personen · {1} Beziehungen',len(grouped),len(self._hits))
            else: self._set_message('Keine passenden Verwandten gefunden.')

    def _clear_graph(self):
        self.stack.setCurrentIndex(0)
        self._graph_cache.clear()
        self._current_graph = None
        if self._viewer is not None:
            self.graph_layout.removeWidget(self._viewer)
            self._viewer.deleteLater()
            self._viewer = None

    def _open_graph(self, url):
        if url.scheme() != 'relative-graph' or self._hits is None: return
        try: index=int(url.path())
        except ValueError: return
        if not 0 <= index < len(self._hits): return
        token=self._token
        try:
            hit=self._hits[index]
            layout=build_connection_layout(self.doc,hit.connection,self.options())
            # Graphic settings are part of the key; search never alters them.
            key=(index,layout.options)
            if key not in self._graph_cache:
                job=LayoutCalculationDialog(layout,self)
                try:
                    job.exec()
                    if job.cancel_requested: return
                    if job.error: raise RuntimeError(job.error)
                    if job.geometry is None or token != self._token: return
                    self._graph_cache[key]=(layout,job.geometry)
                finally: job.deleteLater()
            layout,geometry=self._graph_cache[key]
            viewer=self.preview_factory(layout,geometry,self.graph_page,True)
        except Exception as exc:
            self._set_message('Grafik konnte nicht erstellt werden: {0}',str(exc))
            return
        if self._viewer is not None:
            self.graph_layout.removeWidget(self._viewer)
            self._viewer.deleteLater()
        self._viewer=viewer
        self._current_graph=(layout,geometry)
        viewer.view.person_clicked.connect(lambda pid:self.person_details(pid,self.graph_page))
        self.graph_layout.addWidget(viewer,1)
        already_showing_graph = self.stack.currentIndex() == 1
        self.stack.setCurrentIndex(1)
        if already_showing_graph:
            self._refresh_inbreeding()

    def _large_graph(self):
        if self._current_graph is None: return
        layout,geometry=self._current_graph
        dialog=self.preview_factory(layout,geometry,self,False)
        dialog.view.person_clicked.connect(lambda pid:self.person_details(pid,dialog))
        dialog.exec()
        dialog.deleteLater()

    def retranslate(self):
        self.copy_button.setText(tr('Inhalte kopieren'))
        self.copy_button.setToolTip(tr('Kopiert die vollständige berechnete Trefferliste ohne Grafiklinks.'))
        self.tabs.setTabText(self.tabs.indexOf(self),tr('Verwandtensuche'))
        description = tr('Verwandtensuche: Sucht im gesamten GEDCOM nach biologischen Verwandten der markierten Startperson. Generationsstufe und Verwandtschaftsgrad sind getrennt wählbar. Berechnung und Grafiken entstehen nur auf Klick; Netzwerkregeln bleiben unverändert.')
        self.tabs.setTabToolTip(self.tabs.indexOf(self),description)
        self.setToolTip(description)
        for index,(_,caption,_) in enumerate(RELATIONS):
            blocker=QSignalBlocker(self.kind)
            self.kind.setItemText(index,tr(caption))
            del blocker
        with QSignalBlocker(self.sort_order):
            for index, (_, caption) in enumerate(_SORT_ORDERS):
                self.sort_order.setItemText(index, tr(caption))
        for widget,caption in ((self.kind_label,'Verwandtschaft:'),(self.generation_label,'Generationsstufe:'),
            (self.both,'Beide anzeigen'),(self.range,'Bereich'),(self.until_label,'bis Grad:'),
            (self.sort_label,'Sortierung nach:'),(self.calculate_dna,'DNA-Gleichheit berechnen'),
            (self.show_inbreeding,CHECKBOX),
            (self.calculate_button,'Berechnen'),(self.cancel_button,'Abbrechen'),
            (self.back_button,'Zurück zur Trefferliste'),(self.large_button,'Große Ansicht')):
            widget.setText(tr(caption))
        tooltips=(
            (self.kind,'Sucht biologische Verwandte der markierten Startperson im gesamten geladenen GEDCOM. Verändert keine Netzwerkregeln.'),
            (self.generation,'Zusätzliche Generationen: Opa → Uropa → Urur-Opa; Onkel → Großonkel → Urgroßonkel. Unabhängig vom Cousin- oder Onkel-Grad. Bei Cousins gilt dieselbe Generation.'),
            (self.degree,'Verwandtschaftsgrad: Cousin 1. Grades ist ein Kind von Onkel oder Tante. Onkel 2. Grades ist ein Cousin eines Elternteils. Bei direkten Vorfahren und Nachfahren nicht anwendbar.'),
            (self.until,'Oberer Grad des Suchbereichs, einschließlich. Die Generationsstufe bleibt dabei gleich.'),
            (self.range,'Sucht alle Grade von der unteren bis zur oberen Auswahl, einschließlich.'),
            (self.both,'Bezieht beide Geschlechter ein, etwa Opa und Oma oder Onkel und Tante. Personen mit unbekanntem Geschlecht werden nicht zugeordnet.'),
            (self.sort_order,'Sortiert die fertige Trefferliste. Bei mehreren Graden zählt der niedrigste. Geburtsjahre stehen aufsteigend, fehlende Jahre zuletzt nach Nachnamen. Berechnete DNA-Werte stehen absteigend.'),
            (self.calculate_dna,'Berechnet den erwarteten autosomalen Verwandtschaftskoeffizienten aus allen dokumentierten biologischen Linien. Der Wert kann von einem DNA-Test abweichen. Fehlende Eltern gelten als unverwandt.'),
            (self.show_inbreeding,TOOLTIP),
            (self.calculate_button,'Startet die Suche erst auf Klick. Je Person und Grad wird ein passender biologischer Weg gespeichert; keine vollständige Verbindungsmatrix.'),
            (self.cancel_button,'Bricht die laufende Verwandtensuche ab. Eine erneute Berechnung kann anschließend gestartet werden.'),
            (self.results,'Jede Person erscheint einmal. Bei mehreren passenden Graden steht je Grad eine eigene Grafik zur Verfügung. Bloße gemeinsame obere Fortsetzungen zählen nicht zusätzlich.'),
            (self.back_button,'Kehrt zur unveränderten Trefferliste zurück.'),
            (self.large_button,'Öffnet die fertige Verbindungsgrafik mit Zoom sowie SVG- und PDF-Export. Es wird kein neues Layout berechnet.'),
            (self.status,'Zeigt den Suchstatus und die Anzahl verschiedener Personen und passender Beziehungen. Keine Treffer ist ein reguläres Ergebnis.'),
        )
        for widget,source in tooltips: widget.setToolTip(tr(source))
        self._generation_items()
        self._controls()
        self._refresh_inbreeding()
        if self._hits is None: self.status.setText(tr(self._message[0],*self._message[1]))
