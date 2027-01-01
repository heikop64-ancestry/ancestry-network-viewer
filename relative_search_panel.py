"""On-demand relative search; separate from network rules and their results."""
from collections import defaultdict
import html
import re
import unicodedata

from PySide6.QtCore import QSignalBlocker, Qt
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QGridLayout,
    QLabel, QComboBox, QCheckBox, QPushButton, QTextBrowser, QStackedWidget, QSizePolicy, QDialog)

from ancestry_task import AncestryTask
from genealogy.analysis_graph import analysis_person_label, build_connection_layout
from genealogy.kinship import _term
from clipboard_export import copy_browser, copy_table
from genealogy.relative_search import (RELATIONS, DIRECT, COUSINS, MAX_DEGREE,
    MAX_GENERATION, RelativeSearchSettings, relationship_steps)
from i18n import tr, language
from genealogy.pedigree_format import pedigree_percentage, pedigree_percentage_digits
from inbreeding_display import CHECKBOX, TOOLTIP, InbreedingDisplay
from layout_process import LayoutCalculationDialog
from relative_results_table import COLUMNS, COUPLE_DNA_HEADER, RelativeResultsModel, RelativeResultsTable
from search_filters import birth_year, name_parts


_SORT_ORDERS = (
    ('degree', 'Jüngster Grad'), ('surname', 'Nachname'),
    ('given', 'Vorname'), ('birth', 'Geburtsjahr'), ('dna', 'DNA-Gleichheit'),
    ('inbreeding', 'F-Coeff.'),
)
_RESULT_VIEWS = (('table', 'Listenansicht'), ('text', 'Textansicht'))


def _name_sort_key(name):
    letters = unicodedata.normalize('NFKD', name.casefold())
    return ''.join(letter for letter in letters if not unicodedata.combining(letter))


def _dna_caption(relatedness, *, compact=False):
    if relatedness.coefficient == 0 and relatedness.partial:
        return tr('DNA-Verwandtschaft: aus eindeutigen Linien nicht berechenbar')
    digits = pedigree_percentage_digits(relatedness.coefficient)
    if relatedness.partial:
        return tr('DNA-Verwandtschaft (Teilwert aus eindeutigen Linien): {0} %', digits)
    return tr('{0} %' if compact else 'DNA-Verwandtschaft (Stammbaum): {0} %', digits)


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
        self._search_settings = None
        self._dna_ready = False
        self._partners = None
        self._partner_dna_ready = False
        self._partner_graphs = ()
        self._inbreeding = InbreedingDisplay(self)
        self._viewer = None
        self._current_graph = None
        self._graph_cache = {}
        self._result_window = None
        self._header_sort = None
        self._table_model = RelativeResultsModel(self)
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
        self.generation_range = QCheckBox()
        self.generation_range.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        self.generation_until_label = QLabel()
        self.generation_until = QComboBox()
        generation_end = QWidget()
        generation_end_row = QHBoxLayout(generation_end)
        generation_end_row.setContentsMargins(0, 0, 0, 0)
        generation_end_row.addWidget(self.generation_until_label)
        generation_end_row.addWidget(self.generation_until, 1)
        grid.addWidget(self.generation_label, 1, 0)
        grid.addWidget(self.generation, 1, 1)
        grid.addWidget(self.generation_range, 1, 2)
        grid.addWidget(generation_end, 1, 3)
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
        grid.addWidget(self.show_inbreeding, 4, 2)
        self.show_partners = QCheckBox()
        self.show_partners.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        grid.addWidget(self.show_partners, 4, 3)
        grid.setColumnStretch(1,1)
        grid.setColumnStretch(3,1)
        actions = QHBoxLayout()
        self.calculate_button = QPushButton()
        self.cancel_button = QPushButton()
        actions.addWidget(self.calculate_button)
        actions.addWidget(self.cancel_button)
        self.copy_button=QPushButton()
        self.copy_button.clicked.connect(lambda: self._copy_results(self.results))
        actions.addWidget(self.copy_button)
        self.open_window_button = QPushButton()
        self.open_window_button.clicked.connect(self._open_results_window)
        actions.addWidget(self.open_window_button)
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
        self.result_table = self._new_results_table()
        self.result_pages = QStackedWidget()
        self.result_pages.addWidget(self.result_table)
        self.result_pages.addWidget(self.results)
        self.stack.addWidget(self.result_pages)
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
        self.view_label = QLabel()
        self.result_view = QComboBox()
        for value, caption in _RESULT_VIEWS:
            self.result_view.addItem(tr(caption), value)
        self.view_label.setBuddy(self.result_view)
        result_controls = QHBoxLayout()
        result_controls.addWidget(self.view_label)
        result_controls.addWidget(self.result_view)
        result_controls.addStretch(1)
        root.addLayout(result_controls)
        tabs.addTab(self,tr('Verwandtensuche'))
        self.kind.currentIndexChanged.connect(self._kind_changed)
        for combo in (self.generation, self.generation_until, self.degree, self.until):
            combo.currentIndexChanged.connect(self._query_changed)
        self.range.toggled.connect(self._query_changed)
        self.generation_range.toggled.connect(self._query_changed)
        self.both.toggled.connect(self._query_changed)
        self.sort_order.currentIndexChanged.connect(self._sort_order_changed)
        self.sort_order.activated.connect(lambda _: self._sort_order_changed() if self._header_sort is not None else None)
        self.result_view.currentIndexChanged.connect(self._render_results)
        self.calculate_dna.toggled.connect(self._dna_changed)
        self.show_inbreeding.toggled.connect(self._refresh_inbreeding)
        self.show_partners.toggled.connect(self._partner_option_changed)
        self._inbreeding.changed.connect(self._refresh_inbreeding)
        self.stack.currentChanged.connect(self._refresh_inbreeding)
        self.calculate_button.clicked.connect(self.calculate)
        self.cancel_button.clicked.connect(self.cancel)
        self.retranslate()

    def settings(self):
        kind = self.kind.currentData()
        direct = kind in DIRECT
        degree = 1 if direct else self.degree.currentData()
        degree_end = self.until.currentData() if not direct and self.range.isChecked() else degree
        generation = 0 if kind in COUSINS else self.generation.currentData()
        generation_end = (self.generation_until.currentData()
                          if kind not in COUSINS and self.generation_range.isChecked() else generation)
        return RelativeSearchSettings(kind, degree, degree_end, generation,
            self.both.isChecked(), calculate_dna=self.calculate_dna.isChecked(), last_generation=generation_end)

    def _generation_items(self):
        kind = self.kind.currentData()
        levels = [(generation_caption(kind, level), level)
                  for level in range(1 if kind in COUSINS else MAX_GENERATION + 1)]
        for combo in (self.generation, self.generation_until):
            previous = combo.currentData() or 0
            with QSignalBlocker(combo):
                combo.clear()
                for caption, level in levels:
                    combo.addItem(caption, level)
                combo.setCurrentIndex(max(0, combo.findData(previous)))

    def _kind_changed(self, *_):
        self._generation_items()
        self._query_changed()

    def _controls(self):
        valid = self.doc is not None and self.start in self.doc.people
        direct = self.kind.currentData() in DIRECT
        active_range = self.range.isChecked() and not direct
        has_generation = self.kind.currentData() not in COUSINS
        active_generation_range = has_generation and self.generation_range.isChecked()
        self.kind.setEnabled(valid)
        self.both.setEnabled(valid)
        self.generation.setEnabled(valid and has_generation)
        self.generation_label.setEnabled(self.generation.isEnabled())
        self.generation_range.setEnabled(valid and has_generation)
        self.generation_until.setEnabled(valid and active_generation_range)
        self.generation_until_label.setEnabled(self.generation_until.isEnabled())
        self.generation_label.setText(tr('von Stufe:') if active_generation_range else tr('Generationsstufe:'))
        if self.generation_until.currentData() < self.generation.currentData():
            with QSignalBlocker(self.generation_until):
                self.generation_until.setCurrentIndex(self.generation_until.findData(self.generation.currentData()))
        self.degree.setEnabled(valid and not direct)
        self.degree_label.setEnabled(self.degree.isEnabled())
        self.range.setEnabled(valid and not direct)
        self.until.setEnabled(valid and active_range)
        self.until_label.setEnabled(self.until.isEnabled())
        self.sort_order.setEnabled(valid)
        self.sort_label.setEnabled(valid)
        self._update_sort_choices()
        self.calculate_dna.setEnabled(valid and self._task is None)
        self.show_inbreeding.setEnabled(valid)
        self.show_partners.setEnabled(valid and self._task is None)
        self.degree_label.setText(tr('von Grad:') if active_range else tr('Grad:'))
        if self.until.currentData() < self.degree.currentData():
            blocker = QSignalBlocker(self.until)
            self.until.setCurrentIndex(self.until.findData(self.degree.currentData()))
            del blocker
        self.calculate_button.setEnabled(valid and self._task is None)
        self.cancel_button.setEnabled(self._task is not None)
        self.copy_button.setEnabled(self._hits is not None and self._task is None)
        self.open_window_button.setEnabled(self.copy_button.isEnabled())
        if self._result_window is not None:
            self._window_copy.setEnabled(self.copy_button.isEnabled())

    def set_context(self, doc, start):
        if doc is self.doc and start == self.start: return
        self.cancel(silent=True)
        self.doc,self.start = doc,start
        self._reset_results()
        self._set_message('Bitte eine Startperson markieren und Berechnen drücken.')
        self.retranslate()

    def _query_changed(self, *_):
        self.cancel(silent=True)
        self._reset_results()
        self._set_message('Suchauswahl geändert. Bitte Berechnen drücken.')
        self._controls()
        self._refresh_inbreeding()

    def _reset_results(self):
        self._hits = None
        self._search_settings = None
        self._dna_ready = False
        self._partners = None
        self._partner_dna_ready = False
        self._partner_graphs = ()
        self._clear_graph()
        self.results.clear()
        self._table_model.set_rows(())
        if self._result_window is not None:
            self._window_results.clear()

    def _set_message(self, source, *args):
        self._message = source,args
        self.status.setText(tr(source,*args))
        if self._result_window is not None:
            self._window_status.setText(self.status.text())

    def calculate(self, *_):
        if self.doc is None or self.start not in self.doc.people: return
        self.cancel(silent=True)
        self._reset_results()
        settings = self.settings()
        self._search_settings = settings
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
            self._ensure_partners()

    def _show_hits(self, hits, dna_ready):
        self._hits = tuple(hits)
        self._dna_ready = dna_ready
        self._refresh_inbreeding()
        self._ensure_partners()

    def _partner_option_changed(self, _checked):
        self._refresh_inbreeding()
        self._ensure_partners()

    def _ensure_partners(self):
        if not self.show_partners.isChecked() or not self._hits or self._task is not None:
            return
        dna = self.calculate_dna.isChecked()
        if self._partners is not None and (not dna or self._partner_dna_ready):
            return
        people = tuple(dict.fromkeys(hit.person_xref for hit in self._hits))
        def received(partners):
            self._partners = partners
            self._partner_dna_ready = dna
            graphics = {partner.person_xref: partner.connection for entries in partners.values()
                        for partner in entries if partner.connection is not None}
            self._partner_graphs = tuple(sorted(graphics.items()))
            self._refresh_inbreeding()
        self._run_search(
            {'kind': 'relative_partners', 'args': (self.doc, self.start, people, dna)},
            'Ehepartner und ihre Verwandtschaft werden ermittelt …',
            received,
        )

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
        if self._result_window is not None:
            self._result_window.close()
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
            if self.show_partners.isChecked() and self._partners is not None:
                people += tuple(partner.person_xref for entries in self._partners.values() for partner in entries)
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

    def _update_sort_choices(self):
        available = {
            'dna': self._dna_ready and any(_sortable_dna_value(hit.dna_relatedness) is not None
                                            for hit in self._hits or ()),
            'inbreeding': self.show_inbreeding.isChecked() and any(
                self._inbreeding.coefficient(hit.person_xref) is not None for hit in self._hits or ()),
        }
        for key, enabled in available.items():
            self.sort_order.model().item(self.sort_order.findData(key)).setEnabled(enabled)
            if not enabled and self.sort_order.currentData() == key:
                with QSignalBlocker(self.sort_order):
                    self.sort_order.setCurrentIndex(self.sort_order.findData('degree'))

    def _table_columns(self):
        columns = [0, 1]
        if self.calculate_dna.isChecked():
            columns.append(2)
        if self.show_inbreeding.isChecked():
            columns.append(3)
        if self.show_partners.isChecked():
            columns.extend((4, 5))
            if self.calculate_dna.isChecked():
                columns.append(6)
            if self.show_inbreeding.isChecked():
                columns.append(7)
            columns.append(8)
        return columns

    def _sort_order_changed(self, *_):
        self._header_sort = None
        self._render_results()

    def _sort_selection(self, columns):
        if self._header_sort is not None:
            key, direction = self._header_sort
            if any(COLUMNS[column][0] == key for column in columns):
                return key, direction
            self._header_sort = None
        key = self.sort_order.currentData()
        return key, Qt.DescendingOrder if key in ('dna', 'inbreeding') else Qt.AscendingOrder

    def _sort_by_header(self, column):
        key = COLUMNS[column][0]
        active_key, direction = self._sort_selection(self._table_columns())
        descending = active_key == key and direction == Qt.AscendingOrder
        self._header_sort = key, Qt.DescendingOrder if descending else Qt.AscendingOrder
        self._render_results()

    def _new_results_table(self, window=None):
        table = RelativeResultsTable(self._table_model)
        table.horizontalHeader().sectionClicked.connect(self._sort_by_header)
        table.link_clicked.connect(lambda url: self._open_graph(url, window=window))
        return table

    def _copy_results(self, browser):
        if self.result_view.currentData() == 'table':
            copy_table(self._table_model.clipboard_document(self._table_columns()))
        else:
            copy_browser(browser)

    def _name_key(self, pid):
        given, surname = map(_name_sort_key, name_parts(self.doc.people[pid]))
        return not surname, surname, given, pid

    def _sorted_people(self, grouped, order, direction):
        def sort_value(pid):
            if order == 'given':
                return self._name_key(pid)[2] or None
            if order == 'birth':
                year = birth_year(self.doc.people[pid].birth_date)
                return int(year) if year else None
            if order == 'dna':
                return _sortable_dna_value(grouped[pid][0][1].dna_relatedness)
            if order == 'inbreeding':
                return self._inbreeding.coefficient(pid)
            if order == 'degree':
                if self._header_sort is not None:
                    return min((hit.degree, hit.up + hit.down) for _, hit in grouped[pid])
                return min(hit.degree for _, hit in grouped[pid])
            if order.startswith('partner'):
                partners = (self._partners or {}).get(pid, ())
                if not partners:
                    return None
                partner = partners[0]
                if order == 'partner_dna':
                    return _sortable_dna_value(partner.dna_relatedness)
                if order == 'partner_couple_dna':
                    return _sortable_dna_value(partner.couple_relatedness)
                if order == 'partner_inbreeding':
                    return self._inbreeding.coefficient(partner.person_xref)
                if order == 'partner_degree':
                    if partner.connection:
                        steps = [len(path) - 1 for path in partner.connection.paths]
                        return sum(steps), max(steps)
                    return (0, 0) if partner.person_xref == self.start else None
                return self._name_key(partner.person_xref)[:3]
            no_surname, surname, given, _ = self._name_key(pid)
            if self._header_sort is not None:
                return (surname or given, given) if surname or given else None
            return (surname, given) if not no_surname else None

        names = sorted(grouped, key=self._name_key)
        known, missing = [], []
        for pid in names:
            value = sort_value(pid)
            if value is None:
                missing.append(pid)
            else:
                known.append((value, pid))
        known.sort(key=lambda result: result[0], reverse=direction == Qt.DescendingOrder)
        return [pid for _, pid in known] + missing

    def _render_results(self, *_):
        table_view = self.result_view.currentData() == 'table'
        self.result_pages.setCurrentIndex(0 if table_view else 1)
        self._update_sort_choices()
        columns = self._table_columns()
        order, direction = self._sort_selection(columns)
        sort_column = next((column for column in columns if COLUMNS[column][0] == order), None)
        self.result_table.set_columns(columns, sort_column, direction)
        if self._result_window is not None:
            self._window_table.set_columns(columns, sort_column, direction)
        if self._hits is None:
            self.results.clear()
            self._sync_results_window('')
            return
        grouped = defaultdict(list)
        for index,hit in enumerate(self._hits): grouped[hit.person_xref].append((index,hit))
        show_partners = self.show_partners.isChecked()
        text_with_partners = bool(grouped) and show_partners and not table_view
        sections = []
        table_rows = []
        partner_links = {pid: index for index, (pid, _) in enumerate(self._partner_graphs)}
        if text_with_partners:
            sections.append('<table width="100%" cellspacing="0" cellpadding="5">')
            sections.append(self._result_row([html.escape(tr('Gefundene Person')), html.escape(tr('Ehepartner'))], heading=True))
        for pid in self._sorted_people(grouped, order, direction):
            rows = self._person_result_lines(pid, grouped[pid][0][1].dna_relatedness, compact=table_view)
            relationships = []
            for index, hit in sorted(grouped[pid], key=lambda item: item[1].degree):
                term = _term(hit.up, hit.down, self.doc.people[pid].sex.upper(),
                             half_cousin=hit.half_cousin)
                relationships.append(self._graph_link(term, 'relative-graph', index))
            partners = (self._partners or {}).get(pid, ()) if show_partners else ()
            if table_view:
                partner_cells = [self._partner_result_cells(partner, partner_links, compact=True) for partner in partners]
                partner_columns = (tuple('<br>'.join(value or '-' for value in column)
                                         for column in zip(*partner_cells))
                                   if partner_cells else ('', '', '', '', '-'))
                table_rows.append((rows[0], '<br>'.join(relationships), *rows[1:], *partner_columns))
            else:
                hit = '<p>' + '<br>'.join(filter(None, (*rows, *relationships))) + '</p>'
                if text_with_partners:
                    partner_html = ''.join('<p>' + '<br>'.join(filter(None, (name, dna, coefficient, couple_dna, relation))) + '</p>'
                                           for name, relation, dna, coefficient, couple_dna in (
                                               self._partner_result_cells(partner, partner_links) for partner in partners)) or '-'
                    sections.append(self._result_row([hit, partner_html]))
                else:
                    sections.append(hit + '<hr>')
        if text_with_partners:
            sections.append('</table>')
        if table_view:
            self._table_model.set_rows(table_rows)
        scrollbar = self.results.verticalScrollBar()
        scroll = scrollbar.value()
        content = ''.join(sections)
        if not table_view:
            self.results.setHtml(content)
            scrollbar.setValue(scroll)
        self._sync_results_window(content)
        if self._task is None:
            if grouped: self._set_message('Treffer: {0} Personen · {1} Beziehungen',len(grouped),len(self._hits))
            else: self._set_message('Keine passenden Verwandten gefunden.')

    def _person_result_lines(self, pid, relatedness, *, compact=False):
        name = '<b>' + html.escape(analysis_person_label(self.doc, pid)) + '</b>'
        dna = _dna_caption(relatedness, compact=compact) if self.calculate_dna.isChecked() and relatedness else ''
        value = self._inbreeding.caption(pid, compact=compact) if self.show_inbreeding.isChecked() else ''
        return name, html.escape(dna), html.escape(value)

    def _partner_result_cells(self, partner, links, *, compact=False):
        pid = partner.person_xref
        name, dna, coefficient = self._person_result_lines(pid, partner.dna_relatedness, compact=compact)
        if partner.connection is not None:
            up, down = (len(path) - 1 for path in partner.connection.paths)
            term = _term(up, down, self.doc.people[pid].sex.upper(),
                         half_sibling=partner.half_sibling, half_cousin=partner.half_cousin)
            relation = self._graph_link(term, 'relative-partner-graph', links[pid])
        elif pid == self.start:
            relation = html.escape(tr('Bezugsperson selbst'))
        else:
            relation = html.escape(tr('Keine ermittelt' if compact else 'Keine biologische Verwandtschaft zur Bezugsperson ermittelt'))
        couple_dna = pedigree_percentage(partner.couple_relatedness, include_unit=False)
        if not compact:
            couple_dna = f'{tr(COUPLE_DNA_HEADER)}: {couple_dna}'
        return name, relation, dna, coefficient, html.escape(couple_dna)

    @staticmethod
    def _graph_link(term, scheme, index):
        return (f'<u>{html.escape(term)}</u> · '
                f'<a href="{scheme}:{index}">{html.escape(tr("Grafik anzeigen"))}</a>')

    @staticmethod
    def _result_row(cells, *, heading=False):
        cell = 'th' if heading else 'td'
        border = '1px solid #8a94a3'
        parts = []
        for index, content in enumerate(cells):
            divider = f'border-right:{border};' if index < len(cells) - 1 else ''
            parts.append(f'<{cell} width="50%" valign="top" style="{divider}border-bottom:{border}">{content}</{cell}>')
        return '<tr>' + ''.join(parts) + '</tr>'

    def _clear_graph(self):
        self.stack.setCurrentIndex(0)
        self._graph_cache.clear()
        self._current_graph = None
        if self._viewer is not None:
            self.graph_layout.removeWidget(self._viewer)
            self._viewer.deleteLater()
            self._viewer = None

    def _open_results_window(self):
        if self._hits is None:
            return
        if self._result_window is None:
            flags = Qt.Window | Qt.WindowMinMaxButtonsHint | Qt.WindowCloseButtonHint
            self._result_window = QDialog(self.window(), flags)
            self._result_window.resize(1000, 680)
            body = QVBoxLayout(self._result_window)
            self._window_search_context = QLabel()
            self._window_search_context.setTextFormat(Qt.PlainText)
            self._window_search_context.setTextInteractionFlags(Qt.TextSelectableByMouse)
            self._window_search_context.setWordWrap(True)
            body.addWidget(self._window_search_context)
            toolbar = QHBoxLayout()
            self._window_status = QLabel()
            self._window_status.setTextFormat(Qt.PlainText)
            self._window_status.setWordWrap(True)
            toolbar.addWidget(self._window_status, 1)
            self._window_copy = QPushButton()
            self._window_copy.clicked.connect(lambda: self._copy_results(self._window_results))
            toolbar.addWidget(self._window_copy)
            body.addLayout(toolbar)
            self._window_results = QTextBrowser()
            self._window_results.setOpenLinks(False)
            self._window_results.setOpenExternalLinks(False)
            self._window_results.anchorClicked.connect(lambda url: self._open_graph(url, window=self._result_window))
            self._window_table = self._new_results_table(self._result_window)
            self._window_table.setToolTip(self.result_table.toolTip())
            self._window_pages = QStackedWidget()
            self._window_pages.addWidget(self._window_table)
            self._window_pages.addWidget(self._window_results)
            body.addWidget(self._window_pages, 1)
        self._render_results()
        self._result_window.show()
        self._result_window.raise_()
        self._result_window.activateWindow()

    def _search_context_text(self):
        settings = self._search_settings
        if self._hits is None or settings is None:
            return ''
        kind = next(caption for value, caption, _ in RELATIONS if value == settings.kind)
        first_level = generation_caption(settings.kind, settings.generation)
        last_generation = settings.last_generation
        levels = first_level
        if last_generation is not None and last_generation != settings.generation:
            levels = tr('{0} bis {1}', first_level, generation_caption(settings.kind, last_generation))
        options = [f"{tr('Verwandtschaft:')} {tr(kind)}", f"{tr('Generationsstufe:')} {levels}"]
        if settings.kind not in DIRECT:
            degrees = str(settings.first_degree)
            if settings.last_degree != settings.first_degree:
                degrees = tr('{0} bis {1}', degrees, settings.last_degree)
            options.append(f"{tr('Grad:')} {degrees}")
        options.extend((
            f"{tr('Beide anzeigen:')} {tr('Ja' if settings.both else 'Nein')}",
            f"{tr('Ehepartner anzeigen:')} {tr('Ja' if self.show_partners.isChecked() else 'Nein')}",
        ))
        person = tr('Bezugsperson: {0}', analysis_person_label(self.doc, self.start))
        return person + '\n' + ' · '.join(options)

    def _sync_results_window(self, content):
        if self._result_window is None:
            return
        self._result_window.setWindowTitle(tr('Verwandtensuche – Ergebnisse'))
        context = self._search_context_text()
        self._window_search_context.setText(context)
        self._window_search_context.setVisible(bool(context))
        self._window_status.setText(self.status.text())
        self._window_copy.setText(self.copy_button.text())
        self._window_copy.setToolTip(self.copy_button.toolTip())
        self._window_copy.setEnabled(self.copy_button.isEnabled())
        table_view = self.result_view.currentData() == 'table'
        self._window_pages.setCurrentIndex(0 if table_view else 1)
        self._window_table.setToolTip(self.result_table.toolTip())
        if table_view:
            return
        scrollbar = self._window_results.verticalScrollBar()
        scroll = scrollbar.value()
        self._window_results.setHtml(content)
        scrollbar.setValue(scroll)

    def _open_graph(self, url, *, window=None):
        scheme = url.scheme()
        if scheme not in ('relative-graph', 'relative-partner-graph') or self._hits is None:
            return
        try: index=int(url.path())
        except ValueError: return
        if scheme == 'relative-partner-graph':
            if not self.show_partners.isChecked() or not 0 <= index < len(self._partner_graphs):
                return
            connection = self._partner_graphs[index][1]
        else:
            if not 0 <= index < len(self._hits):
                return
            connection = self._hits[index].connection
        token=self._token
        try:
            layout=build_connection_layout(self.doc,connection,self.options())
            # Graphic settings are part of the key; search never alters them.
            key=(scheme,index,layout.options)
            if key not in self._graph_cache:
                job=LayoutCalculationDialog(layout,window or self)
                try:
                    job.exec()
                    if job.cancel_requested: return
                    if job.error: raise RuntimeError(job.error)
                    if job.geometry is None or token != self._token: return
                    self._graph_cache[key]=(layout,job.geometry)
                finally: job.deleteLater()
            layout,geometry=self._graph_cache[key]
            viewer=self.preview_factory(layout,geometry,window or self.graph_page,window is None)
        except Exception as exc:
            self._set_message('Grafik konnte nicht erstellt werden: {0}',str(exc))
            return
        if window is not None:
            viewer.view.person_clicked.connect(lambda pid: self.person_details(pid, viewer))
            viewer.exec()
            viewer.deleteLater()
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
        self.copy_button.setToolTip(tr('Kopiert alle Treffer ohne Grafiklinks. In der Listenansicht stehen die Spalten mit Überschriften zum Einfügen in Excel oder LibreOffice Calc bereit.'))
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
        with QSignalBlocker(self.result_view):
            for index, (_, caption) in enumerate(_RESULT_VIEWS):
                self.result_view.setItemText(index, tr(caption))
        for widget,caption in ((self.kind_label,'Verwandtschaft:'),
            (self.generation_range,'Bereich'),(self.generation_until_label,'bis Stufe:'),
            (self.both,'Beide anzeigen'),(self.range,'Bereich'),(self.until_label,'bis Grad:'),
            (self.sort_label,'Sortierung nach:'),(self.calculate_dna,'DNA-Gleichheit berechnen'),
            (self.show_inbreeding,CHECKBOX),
            (self.show_partners,'Ehepartner anzeigen'),
            (self.view_label,'Ansicht:'),
            (self.open_window_button,'Öffnen als neues Fenster'),
            (self.calculate_button,'Berechnen'),(self.cancel_button,'Abbrechen'),
            (self.back_button,'Zurück zur Trefferliste'),(self.large_button,'Große Ansicht')):
            widget.setText(tr(caption))
        tooltips=(
            (self.kind,'Sucht biologische Verwandte der markierten Startperson im gesamten geladenen GEDCOM. Verändert keine Netzwerkregeln.'),
            (self.generation,'Zusätzliche Generationen: Opa → Uropa → Urur-Opa; Onkel → Großonkel → Urgroßonkel. Unabhängig vom Cousin- oder Onkel-Grad. Bei Cousins gilt dieselbe Generation.'),
            (self.generation_range,'Sucht alle Generationsstufen von der unteren bis zur oberen Auswahl. Beide Grenzen zählen mit. Bei Cousins und Cousinen gilt dieselbe Generation.'),
            (self.generation_until,'Letzte Generationsstufe des Suchbereichs, einschließlich. Lässt sich mit einem Gradbereich kombinieren.'),
            (self.degree,'Verwandtschaftsgrad: Cousin 1. Grades ist ein Kind von Onkel oder Tante. Onkel 2. Grades ist ein Cousin eines Elternteils. Bei direkten Vorfahren und Nachfahren nicht anwendbar.'),
            (self.until,'Oberer Grad des Suchbereichs, einschließlich. Lässt sich mit einem Generationsbereich kombinieren.'),
            (self.range,'Sucht alle Grade von der unteren bis zur oberen Auswahl, einschließlich.'),
            (self.both,'Bezieht beide Geschlechter ein, etwa Opa und Oma oder Onkel und Tante. Personen mit unbekanntem Geschlecht werden nicht zugeordnet.'),
            (self.sort_order,'Sortiert die fertige Trefferliste. Bei mehreren Graden zählt der niedrigste. Geburtsjahre stehen aufsteigend, fehlende Jahre zuletzt nach Nachnamen. DNA-Werte und F-Coeff. stehen absteigend, fehlende Werte zuletzt.'),
            (self.calculate_dna,'Berechnet den erwarteten autosomalen Verwandtschaftskoeffizienten aus allen dokumentierten biologischen Linien. Der Wert kann von einem DNA-Test abweichen. Fehlende Eltern gelten als unverwandt.'),
            (self.show_inbreeding,TOOLTIP),
            (self.show_partners,'Zeigt die im GEDCOM eingetragenen Partner rechts neben jedem Treffer. Die nächste biologische Verwandtschaft bezieht sich auf die markierte Bezugsperson und kann außerhalb des Suchfilters liegen. Die DNA- und Koeffizientenoptionen gelten auch für die Partner.'),
            (self.result_view,'Wechselt zwischen Textansicht und einer Tabellenzeile pro Treffer. Sortierung, Grafiklinks und Zusatzwerte bleiben in beiden Ansichten verfügbar.'),
            (self.open_window_button,'Öffnet die Treffer samt Bezugsperson und Suchkriterien in einem eigenen maximierbaren Fenster. Kopieren und Grafiklinks stehen dort ebenfalls zur Verfügung.'),
            (self.calculate_button,'Startet die Suche auf Klick. Je Person, Grad und Generationsstufe wird ein passender biologischer Weg gespeichert.'),
            (self.cancel_button,'Bricht die laufende Verwandtensuche ab. Eine erneute Berechnung kann anschließend gestartet werden.'),
            (self.results,'Jede Person erscheint einmal. Für jeden passenden Grad und jede passende Generationsstufe steht ein Grafiklink zur Verfügung. Bloße gemeinsame obere Fortsetzungen zählen nicht zusätzlich.'),
            (self.result_table,'Ziehe am Rand einer Spaltenüberschrift, um die Breite zu ändern. Klicks auf die Überschrift wechseln zwischen aufsteigender und absteigender Sortierung. Bei mehreren Partnern zählt der erste angezeigte Partner.'),
            (self.back_button,'Kehrt zur unveränderten Trefferliste zurück.'),
            (self.large_button,'Öffnet die fertige Verbindungsgrafik mit Zoom sowie SVG- und PDF-Export. Es wird kein neues Layout berechnet.'),
            (self.status,'Zeigt den Suchstatus und die Anzahl verschiedener Personen und passender Beziehungen. Keine Treffer ist ein reguläres Ergebnis.'),
        )
        for widget,source in tooltips: widget.setToolTip(tr(source))
        self._generation_items()
        self._controls()
        self._refresh_inbreeding()
        if self._hits is None: self.status.setText(tr(self._message[0],*self._message[1]))
