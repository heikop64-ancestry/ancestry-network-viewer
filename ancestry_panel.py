"""Lazy analysis tabs, independent of the main network's selection rules."""
from __future__ import annotations

import html
from PySide6.QtCore import QObject, Qt, QTimer, QSignalBlocker, Signal
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QComboBox, QProgressBar, QStackedWidget, QTreeWidget, QTreeWidgetItem,
    QHeaderView, QTabWidget, QDialog, QTextBrowser, QApplication, QSplitter)

from ancestry_task import AncestryTask
from genealogy.ancestry_analysis import AncestryCircle, RelatedPartnership
from genealogy.analysis_graph import analysis_person_label, build_analysis_layout
from genealogy.kinship import _term
from genealogy.pedigree_format import pedigree_decimal_places, pedigree_percentage
from genealogy.relationships import biological_parent_edges
from i18n import tr, language, source_text
from inbreeding_display import InbreedingDisplay
from layout_process import LayoutCalculationDialog


class AncestryAnalysisPanel(QObject):
    circle_selection_changed = Signal()
    TITLES = {'implex': 'Ahnenimplex', 'partners': 'Verwandtenpartnerschaften',
              'circles': 'Heiratskreise'}
    RELATIONSHIP_DESCRIPTION = 'Beziehungen: Vergleicht die markierte Startperson mit anderen ausgewählten Startpersonen.\nHier stehen die Verwandtschaftsgrade und die durchblätterbaren Wege über gemeinsame Vorfahren.\nVerwandtensuche sucht gezielt im gesamten GEDCOM; die Analyse-Reiter untersuchen die Abstammung einer einzelnen Startperson.'
    DESCRIPTIONS = {
        'implex': 'Ahnenimplex: Dieselbe Person kommt über mehrere Abstammungswege als Vorfahr vor.\nEine Person kann mehrere Ahnenpositionen belegen, bleibt aber eine GEDCOM-Person.\nHier findest du Mehrfachvorfahren und die Zählung je Generation. Fehlende Ahnen sind Forschungslücken und keine Wiederholungen.',
        'partners': 'Verwandtenpartnerschaften: Zwei als Partner eingetragene Personen haben gemeinsame biologische Vorfahren.\nHier werden die betreffenden Paare in der Abstammung der Startperson sowie eigene verwandte Partner aufgelistet, auch ohne Heiratseintrag.\nDie Paarzeile nennt die nächste Verwandtschaft; die jüngsten Paare stehen oben.',
        'circles': 'Heiratskreise: Die Partnerverbindung und die getrennten Abstammungszweige zu gemeinsamen Vorfahren bilden einen Kreis.\nKlappe ein Partnerpaar auf und wähle darunter eine Vorfahrengruppe. Kreis anzeigen zeichnet genau diese Verbindung.\nPro Vorfahrengruppe wird ein exemplarischer Weg gezeigt; gemeinsame ältere Elternfortsetzungen zählen nicht erneut.',
    }
    RUN_TOOLTIPS = {
        'implex': 'Zählt für die markierte Startperson die Ahnenpositionen und verschiedenen Personen je Generation und ermittelt mehrfach erreichte Vorfahren. Eine Grafik entsteht erst über Wege anzeigen.',
        'partners': 'Ermittelt biologisch verwandte Partnerpaare im gewählten Ahnenbereich sowie eigene verwandte Partnerschaften. Die Liste zeigt die nächste Verwandtschaft und ist chronologisch sortiert. Dabei wird keine Grafik erzeugt.',
        'circles': 'Lädt die Liste verwandter Partnerpaare für die markierte Startperson. Erst das Aufklappen eines Paars ermittelt dessen Verbindungswege; Kreis anzeigen erzeugt anschließend die ausgewählte Grafik.',
    }
    DEPTH_TOOLTIPS = {
        'implex': 'Begrenzt die gezählten Ahnenpositionen: −5 zählt Abstammungswege bis zu fünf Elternschritten von der Startperson. Alle zählt die erreichbare Abstammung vollständig. Diese Einstellung verändert keine Netzwerkregel.',
        'partners': 'Begrenzt den Ahnenbereich, in dem verwandte Partnerpaare gesucht werden. −5 berücksichtigt Personen, die innerhalb von fünf Elternschritten erreichbar sind. Eigene Partner werden mit entsprechend begrenzter Abstammung untersucht. Ältere Paare können außerhalb des Suchbereichs liegen.',
        'circles': 'Begrenzt den Ahnenbereich für die Suche nach Heiratskreisen relativ zur markierten Startperson. Nur Verbindungen im untersuchten Bereich werden angeboten. Kein Treffer bei begrenzter Tiefe schließt ältere Kreise nicht aus.',
    }
    STATUS_TOOLTIPS = {
        'implex': 'Zeigt den Stand der Ahnenimplex-Auswertung. Mehrfachvorfahren sind eindeutig identifizierte Personen mit mehreren Ahnenpositionen. Die Generationstabelle trennt besetzte Positionen, verschiedene Personen und unbekannte Positionen.',
        'partners': 'Zeigt den Stand der Suche nach verwandten Partnerpaaren und den untersuchten Ahnenbereich. Ein Paar zählt einmal, auch wenn mehrere GEDCOM-Familiennummern dazu vorliegen. Eine abgebrochene Suche ist kein Ergebnis ohne Treffer.',
        'circles': 'Zeigt den Stand der Kreissuche für das aufgeklappte Partnerpaar. Die Zahl der Vorfahrengruppen bezeichnet ermittelte exemplarische Wegepaare, nicht sämtliche denkbaren Wegkombinationen. Die Grafik wird gesondert auf Klick erzeugt.',
    }
    NOTES = {
        'implex': 'Ahnenpositionen sind Plätze in der Abstammung. Wege anzeigen lädt bei Bedarf höchstens 100 Wege als gekennzeichneten Auszug; die statistische Zählung bleibt vollständig.',
        'partners': 'Jedes Partnerpaar erscheint einmal, auch ohne Heiratseintrag. Verbindungen ermitteln führt zu seinen gemeinsamen Vorfahren und Heiratskreisen.',
        'circles': 'Pro Vorfahrengruppe wird ein exemplarischer, geprüfter Verbindungsweg gezeigt. Die Grafik entsteht erst durch Kreis anzeigen.',
    }
    TOOLTIPS = {
        'Untersuchen': 'Berechnet die Analyse erneut für die markierte Startperson und die hier gewählte Vorfahrentiefe. Die Personenauswahl des Hauptnetzwerks wird nicht geändert.',
        'Abbrechen': 'Ein Klick beendet die laufende Analyse. Bereits fertige Ergebnisse bleiben erhalten; ein Abbruch bedeutet nicht, dass keine Treffer existieren.',
        'Wege anzeigen': 'Zeichnet die Abstammungswege zum ausgewählten Mehrfachvorfahren. Bei sehr vielen Wegen wird ein ausdrücklich gekennzeichneter Auszug von höchstens 100 Wegen geladen.',
        'Wege als Liste': 'Zeigt die zuletzt geladenen Abstammungswege zeilenweise mit Namen, Lebensjahren und Kekulé-Nummern. Zuerst Wege anzeigen verwenden.',
        'Verbindungen ermitteln': 'Wechselt zum Reiter Heiratskreise und untersucht das ausgewählte Partnerpaar. Dabei wird noch keine Grafik erzeugt.',
        'Kreis anzeigen': 'Erzeugt die Detailgrafik des ausgewählten Eintrags unter einem Partnerpaar. Beide Abstammungszweige und die Partnerverbindung werden gezeigt.',
        'Zurück zur Liste': 'Kehrt zur Ergebnisliste zurück. Die fertige Grafik bleibt zwischengespeichert.',
        'Vorheriger Kreis': 'Zeigt den vorherigen ermittelten Verbindungsweg desselben Partnerpaars.',
        'Nächster Kreis': 'Zeigt den nächsten ermittelten Verbindungsweg desselben Partnerpaars. Eine noch nicht berechnete Grafik wird erst jetzt erzeugt.',
        'Großansicht': 'Öffnet die fertige Grafik in einem vergrößerbaren Fenster mit SVG- und PDF-Export. Es wird kein neues Routing berechnet.',
    }

    def __init__(self, tabs, options, preview_factory, person_details, parent=None):
        super().__init__(parent)
        self.tabs = tabs
        self.options = options
        self.preview_factory = preview_factory
        self.person_details = person_details
        self.doc = None
        self.start = None
        self.limit = None
        self.pages = {}
        self.summary_cache = {}
        self.circle_cache = {}
        self.graph_cache = {}
        self.bindings = []
        self.tooltip_bindings = []
        self._task = None
        self._task_context = None
        self._token = 0
        self._tasks = set()
        self._inbreeding = InbreedingDisplay(self)
        self._inbreeding.changed.connect(self._refresh_circle_inbreeding)
        # Do not let a generic tab-container tooltip shadow the active page.
        tabs.setToolTip('')
        tabs.tabBar().setToolTip('')
        self._tooltip(tabs.widget(0), self.RELATIONSHIP_DESCRIPTION)
        tabs.setTabToolTip(0, tr(self.RELATIONSHIP_DESCRIPTION))
        for kind, title in self.TITLES.items():
            page = QWidget()
            self._tooltip(page, self.DESCRIPTIONS[kind])
            root = QVBoxLayout(page)
            root.setContentsMargins(0, 4, 0, 0)
            name = QLabel()
            name.setTextFormat(Qt.PlainText)
            name.setWordWrap(True)
            self._tooltip(name, self.DESCRIPTIONS[kind])
            root.addWidget(name)
            row = QHBoxLayout()
            caption = QLabel(tr('Vorfahrentiefe:'))
            self.bindings.append((caption, 'Vorfahrentiefe:'))
            row.addWidget(caption)
            depth = QComboBox()
            depth.addItem(tr('Alle'), None)
            for value in range(1, 16):
                depth.addItem(f'−{value}', value)
            self._tooltip(depth, self.DEPTH_TOOLTIPS[kind])
            depth.currentIndexChanged.connect(lambda _index, box=depth: self._depth_changed(box.currentData()))
            row.addWidget(depth)
            run = self._button('Untersuchen', lambda _checked=False, k=kind: self._ensure_summary(k, force=True),
                               tooltip=self.RUN_TOOLTIPS[kind])
            row.addWidget(run)
            cancel = self._button('Abbrechen', self.cancel)
            cancel.setEnabled(False)
            row.addWidget(cancel)
            copy_button=self._button('Inhalte kopieren',lambda _checked=False,k=kind:self._copy_contents(k),
                tooltip='Kopiert die vollständige Ergebnisliste als Text, unabhängig von Auswahl, Scrollposition oder aufgeklappten Zeilen. Bei Heiratskreisen werden fehlende Untereinträge im Hintergrund ermittelt; Abbrechen ist möglich.')
            row.addWidget(copy_button)
            row.addStretch(1)
            root.addLayout(row)
            progress = QProgressBar()
            progress.setRange(0, 0)
            progress.hide()
            root.addWidget(progress)
            stack = QStackedWidget()
            root.addWidget(stack, 1)
            self.pages[kind] = dict(widget=page, name=name, depth=depth, run=run,
                                    cancel=cancel, progress=progress, stack=stack, contexts={},copy=copy_button)
            tabs.addTab(page, tr(title))
            tabs.setTabToolTip(tabs.indexOf(page), tr(self.DESCRIPTIONS[kind]))
        tabs.currentChanged.connect(self._activate)
        self._activate()

    def _button(self, source, callback, tooltip=None):
        button = QPushButton(tr(source))
        button.clicked.connect(callback)
        self.bindings.append((button, source))
        tip = tooltip or self.TOOLTIPS.get(source)
        if tip:
            self._tooltip(button, tip)
        return button

    def _tooltip(self, widget, source):
        widget.setToolTip(tr(source))
        self.tooltip_bindings.append((widget, source))

    def _kind(self):
        current = self.tabs.currentWidget()
        return next((kind for kind, page in self.pages.items() if page['widget'] is current), None)

    def current_circle(self):
        if self._kind() != 'circles':
            return None
        ctx = self.pages['circles']['contexts'].get((self.start, self.limit))
        item = ctx['tree'].currentItem() if ctx else None
        value = item.data(0, Qt.UserRole) if item else None
        return value if isinstance(value, AncestryCircle) else None

    def set_context(self, doc, start):
        if doc is self.doc and start == self.start:
            return
        self.cancel(silent=True)
        if doc is not self.doc:
            self.summary_cache.clear()
            self.circle_cache.clear()
            self.graph_cache.clear()
            for page in self.pages.values():
                for ctx in page['contexts'].values():
                    page['stack'].removeWidget(ctx['widget'])
                    ctx['widget'].deleteLater()
                page['contexts'].clear()
        self.doc, self.start = doc, start
        self._activate()

    def _depth_changed(self, value):
        if value == self.limit:
            return
        self.cancel(silent=True)
        self.limit = value
        for page in self.pages.values():
            blocker = QSignalBlocker(page['depth'])
            page['depth'].setCurrentIndex(page['depth'].findData(value))
            del blocker
        self._activate()

    def _context(self, kind):
        page = self.pages[kind]
        key = self.start, self.limit
        if key not in page['contexts']:
            ctx = self._build_context(kind, key)
            page['contexts'][key] = ctx
            page['stack'].addWidget(ctx['widget'])
        ctx = page['contexts'][key]
        page['stack'].setCurrentWidget(ctx['widget'])
        return ctx

    def _build_context(self, kind, key):
        widget = QWidget()
        root = QVBoxLayout(widget)
        root.setContentsMargins(0, 0, 0, 0)
        status = QLabel()
        status.setTextFormat(Qt.PlainText)
        status.setWordWrap(True)
        self._tooltip(status, self.STATUS_TOOLTIPS[kind])
        root.addWidget(status)
        stack = QStackedWidget()
        root.addWidget(stack, 1)
        listing = QWidget()
        body = QVBoxLayout(listing)
        body.setContentsMargins(0, 0, 0, 0)
        stack.addWidget(listing)
        graphic = QWidget()
        graphic_layout = QVBoxLayout(graphic)
        graphic_layout.setContentsMargins(0, 0, 0, 0)
        graph_row = QHBoxLayout()
        graph_row.addWidget(self._button('Zurück zur Liste', lambda: stack.setCurrentIndex(0)))
        previous = self._button('Vorheriger Kreis', lambda: self._move_circle(ctx, -1))
        following = self._button('Nächster Kreis', lambda: self._move_circle(ctx, 1))
        if kind == 'circles':
            graph_row.addWidget(previous)
            graph_row.addWidget(following)
        graph_row.addWidget(self._button('Großansicht', lambda: self._large_view(ctx)))
        graph_row.addStretch(1)
        graphic_layout.addLayout(graph_row)
        graph_title = QLabel()
        graph_title.setTextFormat(Qt.PlainText)
        graph_title.setWordWrap(True)
        graphic_layout.addWidget(graph_title)
        stack.addWidget(graphic)
        ctx = dict(widget=widget, key=key, kind=kind, status=status, state='new',
                   message=('Noch nicht untersucht.', ()), summary=None, stack=stack,
                   graphic=graphic, graphic_layout=graphic_layout, viewer=None,
                   graph_title=graph_title, graph_key=None, graph_states={},
                   previous=previous, following=following, circle=None, paths=None)
        tree = QTreeWidget()
        tree.setAlternatingRowColors(True)
        tree.setUniformRowHeights(True)
        tree.header().setSectionResizeMode(QHeaderView.Interactive)
        tree.header().setStretchLastSection(False)
        tree.setColumnWidth(0, 360)
        ctx['tree'] = tree
        if kind == 'implex':
            self._tooltip(tree, 'Jede Zeile ist eine mehrfach erreichte GEDCOM-Person. Mehrere Ahnenpositionen sind mehrere Abstammungswege zu derselben Person, keine zusätzlichen Personen.')
            subtabs = QTabWidget()
            ctx['subtabs'] = subtabs
            subtabs.addTab(tree, tr('Mehrfachvorfahren'))
            stats = QTreeWidget()
            stats.setRootIsDecorated(False)
            stats.setAlternatingRowColors(True)
            self._tooltip(stats, 'Die Zahlen gelten je Generation. Bekannte Positionen, verschiedene Personen und fehlende Positionen werden getrennt gezählt; Forschungslücken sind kein Ahnenimplex.')
            stats.header().setSectionResizeMode(QHeaderView.Interactive)
            ctx['stats'] = stats
            subtabs.addTab(stats, tr('Generationen'))
            subtabs.setTabToolTip(0, tree.toolTip())
            subtabs.setTabToolTip(1, stats.toolTip())
            body.addWidget(subtabs, 1)
            tree.itemDoubleClicked.connect(lambda item, _col: self._person_item(item))
            button = self._button('Wege anzeigen', lambda: self._show_ancestor(ctx))
        elif kind == 'partners':
            self._tooltip(tree, 'Listet biologisch verwandte Partnerpaare in der Abstammung sowie eigene verwandte Partner. Eine dokumentierte Partnerschaft genügt; ein Heiratseintrag ist nicht erforderlich. Sortiert nach dem Geburts- oder Taufjahr des jüngeren Partners: jüngste zuerst, unbekannte Jahre zuletzt.')
            body.addWidget(tree, 1)
            tree.setRootIsDecorated(False)
            button = self._button('Verbindungen ermitteln', lambda: self._open_pair(ctx))
            tree.itemDoubleClicked.connect(lambda _item, _col: self._open_pair(ctx))
        else:
            self._tooltip(tree, 'Partnerpaar aufklappen, um eigenständige Verbindungen zu gemeinsamen Vorfahren zu ermitteln. Danach einen untergeordneten Eintrag wählen und Kreis anzeigen anklicken.')
            tree.itemExpanded.connect(lambda item: self._expand_pair(ctx, item))
            tree.itemDoubleClicked.connect(lambda item, _col: self._show_circle(ctx, item.data(0, Qt.UserRole))
                                          if isinstance(item.data(0, Qt.UserRole), AncestryCircle) else None)
            button = self._button('Kreis anzeigen', lambda: self._show_circle(ctx))
            ctx['circle_coefficients'] = self._inbreeding.graph_list(maximum_height=None)
            body.addWidget(self._coefficient_splitter(tree, ctx['circle_coefficients']), 1)
            ctx['graph_coefficients'] = self._inbreeding.graph_list(maximum_height=None)
            graph_content = QWidget()
            ctx['graphic_layout'] = QVBoxLayout(graph_content)
            ctx['graphic_layout'].setContentsMargins(0, 0, 0, 0)
            graphic_layout.addWidget(self._coefficient_splitter(
                graph_content, ctx['graph_coefficients'], coefficients_first=True), 1)
            stack.currentChanged.connect(self._refresh_circle_inbreeding)
        button.setEnabled(False)
        ctx['action'] = button
        tree.itemSelectionChanged.connect(lambda: self._selection_changed(ctx))
        row = QHBoxLayout()
        row.addWidget(button)
        if kind == 'implex':
            row.addWidget(self._button('Wege als Liste', lambda: self._paths_list(ctx)))
        row.addStretch(1)
        body.addLayout(row)
        note = QLabel(tr(self.NOTES[kind]))
        note.setWordWrap(True)
        self.bindings.append((note, self.NOTES[kind]))
        body.addWidget(note)
        self._message(ctx, 'Noch nicht untersucht.')
        return ctx

    def _coefficient_splitter(self, content, coefficients, *, coefficients_first=False):
        splitter = QSplitter(Qt.Vertical)
        splitter.setChildrenCollapsible(False)
        splitter.setHandleWidth(8)
        splitter.setObjectName('circleCoefficientSplitter')
        splitter.setStyleSheet(
            'QSplitter#circleCoefficientSplitter::handle { background: palette(midlight); }'
            'QSplitter#circleCoefficientSplitter::handle:hover { background: palette(mid); }')
        if coefficients_first:
            splitter.addWidget(coefficients)
            splitter.addWidget(content)
        else:
            splitter.addWidget(content)
            splitter.addWidget(coefficients)
        splitter.setStretchFactor(splitter.indexOf(content), 1)
        splitter.setSizes([110, 320] if coefficients_first else [320, 110])
        self._tooltip(splitter.handle(1), 'Ziehen, um die Höhe der Inzuchtkoeffizientenliste zu ändern.')
        return splitter

    def _message(self, ctx, source, *values):
        ctx['message'] = source, values
        ctx['status'].setText(tr(source, *values))

    def _activate(self, *_):
        valid = self.doc is not None and self.start in self.doc.people
        for kind, page in self.pages.items():
            page['name'].setText(analysis_person_label(self.doc, self.start) if valid else tr('Startperson auswählen'))
            page['depth'].setEnabled(valid)
            page['copy'].setEnabled(valid and (self.start,self.limit) in self.summary_cache and self._task is None)
            page['run'].setEnabled(valid and not (self._task_context is not None
                and self._task_context['kind'] == kind))
        kind = self._kind()
        if kind is not None:
            ctx = self._context(kind)
            if valid and ctx['state'] == 'new':
                self._ensure_summary(kind)
        self._refresh_circle_inbreeding()
        self.circle_selection_changed.emit()

    def _busy(self, kind, busy):
        page = self.pages[kind]
        page['progress'].setVisible(busy)
        page['cancel'].setEnabled(busy)
        page['run'].setEnabled(not busy and self.doc is not None and self.start in self.doc.people)
        page['copy'].setEnabled(not busy and (self.start,self.limit) in self.summary_cache)

    def _copy_contents(self,kind):
        if self.doc is None or self.start not in self.doc.people:return
        ctx=self._context(kind)
        if ctx['summary'] is None:return
        def received(text):
            QApplication.clipboard().setText(text)
            self._message(ctx,'Inhalte in die Zwischenablage kopiert.')
        self._request(ctx, 'analysis_text',
                      (self.doc, *ctx['key'], kind, ctx['summary'], pedigree_decimal_places()), received)

    def refresh_coefficient_display(self):
        for kind, column in (('partners', 3), ('circles', 4)):
            for ctx in self.pages[kind]['contexts'].values():
                tree = ctx['tree']
                for index in range(tree.topLevelItemCount()):
                    item = tree.topLevelItem(index)
                    pair = item.data(0, Qt.UserRole)
                    item.setText(column, pedigree_percentage(pair.relatedness, include_unit=False))
                    details = self.circle_cache.get((ctx['key'], pair.first, pair.second))
                    if details is None:
                        continue
                    for child_index in range(item.childCount()):
                        child = item.child(child_index)
                        circle = child.data(0, Qt.UserRole)
                        if isinstance(circle, AncestryCircle) and len(circle.ancestors) == 2:
                            value = details.relatedness[circle.ancestors]
                            child.setText(column, pedigree_percentage(value, include_unit=False))
        self._refresh_circle_inbreeding()

    def cancel(self, _checked=False, silent=False):
        self._token += 1
        if self._task is not None:
            self._task.cancel()
            if self._task_context is not None:
                ctx = self._task_context
                ctx['state'] = 'ready' if ctx['summary'] is not None else 'cancelled'
                self._message(ctx, 'Analyse abgebrochen. Bereits vorhandene Ergebnisse bleiben erhalten.')
                self._busy(ctx['kind'], False)
            self._task = None
            self._task_context = None

    def shutdown(self):
        self._inbreeding.shutdown()
        self.cancel(silent=True)
        for task in tuple(self._tasks):
            task.cancel()
            task.process.waitForFinished(1000)

    def _request(self, ctx, kind, args, callback):
        self.cancel(silent=True)
        token = self._token
        task = AncestryTask({'kind': kind, 'args': args}, self)
        self._task, self._task_context = task, ctx
        self._tasks.add(task)
        ctx['state'] = 'running'
        self._message(ctx, 'Analyse läuft im Hintergrund …')
        self._busy(ctx['kind'], True)
        def finish(result=None, error=None, cancelled=False):
            self._tasks.discard(task)
            task.deleteLater()
            if token != self._token:
                return
            self._task = None
            self._task_context = None
            self._busy(ctx['kind'], False)
            if error:
                ctx['state'] = 'error'
                self._message(ctx, 'Analyse fehlgeschlagen: {0}', error)
            elif cancelled:
                ctx['state'] = 'cancelled'
                self._message(ctx, 'Analyse abgebrochen. Bereits vorhandene Ergebnisse bleiben erhalten.')
            else:
                ctx['state'] = 'ready'
                callback(result)
        task.succeeded.connect(finish)
        task.failed.connect(lambda error: finish(error=error))
        task.cancelled.connect(lambda: finish(cancelled=True))
        task.start()

    def _ensure_summary(self, kind, force=False):
        if self.doc is None or self.start not in self.doc.people:
            return
        ctx = self._context(kind)
        key = ctx['key']
        if key in self.summary_cache and not force:
            self._render(ctx, self.summary_cache[key])
            return
        def received(summary):
            self.summary_cache[key] = summary
            for view_kind, page in self.pages.items():
                other = page['contexts'].get(key)
                if other is not None:
                    self._render(other, summary)
        self._request(ctx, 'summary', (self.doc, *key), received)

    def _render(self, ctx, summary):
        tree = ctx['tree']
        current = tree.currentItem().data(0, Qt.UserRole) if tree.currentItem() else None
        scroll = tree.verticalScrollBar().value()
        expanded = {tree.topLevelItem(i).data(0, Qt.UserRole) for i in range(tree.topLevelItemCount())
                    if tree.topLevelItem(i).isExpanded()}
        blocker = QSignalBlocker(tree)
        tree.clear()
        ctx['summary'], ctx['state'] = summary, 'ready'
        self.pages[ctx['kind']]['copy'].setEnabled(True)
        kind = ctx['kind']
        if kind == 'implex':
            tree.setHeaderLabels([tr('Vorfahr / Lebensdaten'), tr('Ahnenpositionen'), tr('Generation(en)')])
            for column, tip in enumerate((
                'Eine eindeutige GEDCOM-Person mit bekannten Lebensjahren. Ein Doppelklick öffnet ihre Personendetails.',
                'Anzahl der verschiedenen Abstammungswege zu dieser Person im untersuchten Bereich, über alle angezeigten Generationen summiert. Eine Person kann mehrere Ahnenpositionen belegen.',
                '−3: 2 bedeutet: Diese Person besetzt in Generation −3 zwei Ahnenpositionen. Dieselbe Person kann auch in verschiedenen Generationen vorkommen.')):
                tree.headerItem().setToolTip(column, tr(tip))
            for ancestor in summary.repeated:
                item = QTreeWidgetItem([analysis_person_label(self.doc, ancestor.person), str(ancestor.total),
                    ', '.join(f'−{depth}: {count}' for depth, count in ancestor.positions)])
                item.setData(0, Qt.UserRole, ancestor.person)
                item.setToolTip(0, tr('Mehrfach erreichter Vorfahr: {0}\nGEDCOM-ID: {1}\nDoppelklick öffnet die Personendetails; Wege anzeigen zeichnet die Verbindung.',
                                     analysis_person_label(self.doc, ancestor.person), ancestor.person))
                item.setToolTip(1, tr('Diese Person belegt {0} Ahnenpositionen. Sie wird als eine Person geführt.', ancestor.total))
                item.setToolTip(2, tr('Die Zahl hinter dem Doppelpunkt nennt die besetzten Positionen in dieser Generation.'))
                tree.addTopLevelItem(item)
                if ancestor.person == current:
                    tree.setCurrentItem(item)
            stats = ctx['stats']
            stats.clear()
            stats.setHeaderLabels([tr('Generation'), tr('Möglich'), tr('Bekannt'), tr('Verschiedene Personen'),
                                   tr('Wiederholungen'), tr('Unbekannte Positionen')])
            tips = (
                'Exakte Anzahl der Elternschritte von der Startperson: −1 Eltern, −2 Großeltern, −3 Urgroßeltern.',
                'Theoretische Anzahl der Ahnenpositionen: 2 hoch Generation. Das ist keine Anzahl bekannter Personen.',
                'Besetzte Ahnenpositionen in dieser Generation. Dieselbe Person kann mehrfach zählen, wenn mehrere Abstammungswege zu ihr führen.',
                'Anzahl eindeutiger GEDCOM-Personen in dieser Generation. Jede Person zählt hier nur einmal.',
                'Bekannte Positionen minus verschiedene Personen. Diese zusätzlichen Belegungen weisen auf Ahnenimplex hin.',
                'Mögliche Positionen minus bekannte Positionen. Hier fehlen Elterninformationen; diese Lücken sind keine nachgewiesenen Wiederholungen.')
            for column, tip in enumerate(tips):
                stats.headerItem().setToolTip(column, tr(tip))
            for row in summary.generations:
                item = QTreeWidgetItem(stats, [f'−{row.depth}', str(row.possible), str(row.known), str(row.unique),
                                             str(row.known - row.unique), str(max(0, row.possible - row.known))])
                for column, tip in enumerate(tips):
                    item.setToolTip(column, tr(tip))
            ctx['subtabs'].setTabText(0, tr('Mehrfachvorfahren'))
            ctx['subtabs'].setTabText(1, tr('Generationen'))
            ctx['subtabs'].setTabToolTip(0, tree.toolTip())
            ctx['subtabs'].setTabToolTip(1, stats.toolTip())
        else:
            columns = [tr('Partnerpaar / gemeinsame Vorfahren'), tr('Verwandtschaft'), tr('Familie(n)')]
            if kind == 'circles':
                columns.extend(('F / %', tr('DNA-Gleichheit Ehe') + ' / %'))
            else:
                columns.append(tr('DNA-Gleichheit der Ehe / %'))
            dna_column = len(columns) - 1
            tree.setHeaderLabels(columns)
            for column, tip in enumerate((
                'Dokumentiertes Partnerpaar. Im Reiter Heiratskreise stehen darunter die geprüften gemeinsamen Vorfahrengruppen.',
                'Beim Partnerpaar steht die nächste biologische Verwandtschaft. Untergeordnete Verbindungswege können einen anderen Grad haben.',
                'GEDCOM-Familiennummern dieses Partnerpaars. Mehrere Datensätze desselben Paars werden zusammengefasst.')):
                tree.headerItem().setToolTip(column, tr(tip))
            if kind == 'circles':
                tree.headerItem().setToolTip(3, tr('Inzuchtkoeffizient F in der Reihenfolge der Namen. In der Paarzeile gehört jeder Wert einem Partner, in der Kreiszeile einem gemeinsamen Vorfahren.'))
            tree.headerItem().setToolTip(dna_column, tr('DNA-Gleichheit zwischen den beiden Personen der Zeile, geschätzt aus allen biologischen Linien im GEDCOM. Die Hälfte dieses Werts ist das erwartete F eines gemeinsamen Kindes. Bei einem einzelnen Vorfahren bleibt die Zelle leer.'))
            for partnership in summary.partnerships:
                label = ' ↔ '.join(analysis_person_label(self.doc, pid) for pid in (partnership.first, partnership.second))
                term = _term(*partnership.distances, self.doc.people[partnership.second].sex)
                item = QTreeWidgetItem([label, term, ', '.join(partnership.families)])
                font = item.font(1)
                font.setUnderline(True)
                item.setFont(1, font)
                item.setData(0, Qt.UserRole, partnership)
                item.setToolTip(0, label + '\n' + tr('Dieses Partnerpaar besitzt gemeinsame biologische Vorfahren. Aufklappen oder Verbindungen ermitteln zeigt die einzelnen Verbindungen.'))
                item.setToolTip(1, term + '\n' + tr('Nächste biologische Beziehung dieses Partnerpaars; weitere Verbindungen können andere Grade ergeben.'))
                item.setToolTip(2, tr('Dokumentierte GEDCOM-Familien: {0}', ', '.join(partnership.families)))
                item.setText(dna_column, pedigree_percentage(partnership.relatedness, include_unit=False))
                tree.addTopLevelItem(item)
                if partnership == current:
                    tree.setCurrentItem(item)
                if kind == 'circles':
                    key = (ctx['key'], partnership.first, partnership.second)
                    if key in self.circle_cache:
                        self._fill_circles(ctx, item, self.circle_cache[key])
                    else:
                        QTreeWidgetItem(item, [tr('Aufklappen, um Verbindungen zu ermitteln.')])
                    if partnership in expanded:
                        item.setExpanded(True)
        del blocker
        def find(parent):
            for number in range(parent.childCount()):
                item = parent.child(number)
                if current is not None and item.data(0, Qt.UserRole) == current:
                    return item
                nested = find(item)
                if nested is not None:
                    return nested
            return None
        selected = find(tree.invisibleRootItem())
        if selected is not None:
            tree.setCurrentItem(selected)
        tree.verticalScrollBar().setValue(scroll)
        if tree.currentItem() is None and tree.topLevelItemCount():
            tree.setCurrentItem(tree.topLevelItem(0))
        if not ctx.get('columns_sized'):
            widths = (450, 140, 200) if kind == 'implex' else (450, 220, 110)
            if kind == 'circles':
                widths += (180, 125)
                tree.header().moveSection(3, 1)
                tree.header().moveSection(4, 2)
            elif kind == 'partners':
                widths += (180,)
            for column, width in enumerate(widths):
                tree.setColumnWidth(column, width)
            if kind == 'implex':
                for column, width in enumerate((85, 100, 100, 170, 140, 190)):
                    ctx['stats'].setColumnWidth(column, width)
            ctx['columns_sized'] = True
        self._selection_changed(ctx)
        bound = tr('Alle erreichbaren Generationen') if summary.limit is None else tr('Untersucht bis Generation −{0}', summary.limit)
        self._message(ctx, '{0} · {1} Mehrfachvorfahren · {2} verwandte Partnerpaare',
                      bound, len(summary.repeated), len(summary.partnerships))
        if summary.unusual_parent_count:
            self._message(ctx, '{0} · Hinweis: Bei einzelnen Personen sind mehr als zwei biologische Eltern eingetragen.', bound)

    def _selection_changed(self, ctx):
        item = ctx['tree'].currentItem()
        value = item.data(0, Qt.UserRole) if item else None
        expected = str if ctx['kind'] == 'implex' else RelatedPartnership if ctx['kind'] == 'partners' else AncestryCircle
        ctx['action'].setEnabled(isinstance(value, expected))
        if ctx['kind'] == 'circles':
            self._refresh_circle_inbreeding()
            self.circle_selection_changed.emit()

    def _refresh_circle_inbreeding(self, *_):
        page = self.pages['circles']
        ctx = page['contexts'].get((self.start, self.limit)) if self._kind() == 'circles' else None
        if ctx is None:
            self._inbreeding.request(self.doc, ())
            return
        showing_graph = ctx['stack'].currentIndex() == 1
        if showing_graph:
            layout = self.graph_cache.get(ctx['graph_key'])
            people = tuple(node.xref for node in layout[0].nodes) if layout else ()
            browser = ctx['graph_coefficients']
        else:
            item = ctx['tree'].currentItem()
            circle = item.data(0, Qt.UserRole) if item else None
            people = tuple(dict.fromkeys((*circle.pair, *(pid for path in circle.paths for pid in path),
                                          *circle.ancestors))) if isinstance(circle, AncestryCircle) else ()
            browser = ctx['circle_coefficients']
        rows = []
        tree = ctx['tree']
        for i in range(tree.topLevelItemCount()):
            root = tree.topLevelItem(i)
            pair = root.data(0, Qt.UserRole)
            rows.append((root, (pair.first, pair.second)))
            for j in range(root.childCount()):
                child = root.child(j)
                circle = child.data(0, Qt.UserRole)
                if isinstance(circle, AncestryCircle):
                    rows.append((child, circle.ancestors))
        self._inbreeding.request(self.doc, (*people, *(pid for _, ids in rows for pid in ids)))
        for row, ids in rows:
            row.setText(3, ' / '.join(self._inbreeding.caption(pid, compact=True, include_unit=False)
                                      for pid in ids))
            row.setToolTip(3, '\n'.join(f'{analysis_person_label(self.doc, pid)} · {self._inbreeding.caption(pid)}'
                                        for pid in ids))
        self._inbreeding.render_graph_list(browser, self.doc, people, columns=True)

    def _person_item(self, item):
        pid = item.data(0, Qt.UserRole)
        if isinstance(pid, str):
            self.person_details(pid, self.pages['implex']['widget'])

    def _open_pair(self, ctx):
        item = ctx['tree'].currentItem()
        value = item.data(0, Qt.UserRole) if item else None
        if not isinstance(value, RelatedPartnership):
            return
        self.tabs.setCurrentWidget(self.pages['circles']['widget'])
        target = self._context('circles')
        if target['summary'] is None:
            self._render(target, ctx['summary'])
        for i in range(target['tree'].topLevelItemCount()):
            candidate = target['tree'].topLevelItem(i)
            if candidate.data(0, Qt.UserRole) == value:
                target['tree'].setCurrentItem(candidate)
                if candidate.isExpanded():
                    self._expand_pair(target, candidate)
                else:
                    candidate.setExpanded(True)
                break

    def _expand_pair(self, ctx, item):
        value = item.data(0, Qt.UserRole)
        if not isinstance(value, RelatedPartnership):
            return
        key = ctx['key'], value.first, value.second
        if key in self.circle_cache:
            return
        def received(details):
            self.circle_cache[key] = details
            # A language change may have rebuilt the tree while the process ran.
            for number in range(ctx['tree'].topLevelItemCount()):
                root = ctx['tree'].topLevelItem(number)
                if root.data(0, Qt.UserRole) == value:
                    self._fill_circles(ctx, root, details)
                    break
            self._message(ctx, '{0} Vorfahrengruppen mit getrennten Abstammungswegen gefunden.', len(details.circles))
        self._request(ctx, 'circles', (self.doc, *ctx['key'], (value.first, value.second)), received)

    def _fill_circles(self, ctx, item, details):
        item.takeChildren()
        circles = details.circles
        for number, circle in enumerate(circles, 1):
            roots = ' ↔ '.join(analysis_person_label(self.doc, pid) for pid in circle.ancestors)
            term = _term(len(circle.paths[0]) - 1, len(circle.paths[1]) - 1, self.doc.people[circle.pair[1]].sex)
            child = QTreeWidgetItem(item, [f'{number}. {roots}', term])
            child.setData(0, Qt.UserRole, circle)
            if len(circle.ancestors) == 2:
                child.setText(4, pedigree_percentage(details.relatedness[circle.ancestors], include_unit=False))
            child.setToolTip(0, roots + '\n' + tr('Zweiglängen: {0}/{1} Generationen.', len(circle.paths[0]) - 1, len(circle.paths[1]) - 1)
                            + '\n' + tr('Ein exemplarischer Verbindungsweg zu dieser gemeinsamen Vorfahrengruppe. Die beiden Zweige teilen unterhalb der Vorfahren keine Person. Ältere gemeinsame Elternfortsetzungen zählen nicht erneut.'))
            child.setToolTip(1, term + '\n' + tr('Verwandtschaftsgrad entlang genau dieser beiden Wege. Er kann von der nächsten Verwandtschaft des Partnerpaars abweichen.'))
            font = child.font(1)
            font.setUnderline(True)
            child.setFont(1, font)
        if not circles:
            QTreeWidgetItem(item, [tr('Keine weitere eigenständige Verbindung im untersuchten Ahnenbereich.')])
        if circles:
            ctx['tree'].setCurrentItem(item.child(0))

    def _show_ancestor(self, ctx):
        item = ctx['tree'].currentItem()
        pid = item.data(0, Qt.UserRole) if item else None
        if not isinstance(pid, str):
            return
        def received(result):
            ctx['paths'] = result
            title = analysis_person_label(self.doc, result.ancestor)
            if result.truncated:
                title += ' · ' + tr('Auszug: höchstens {0} Wege; weitere Wege vorhanden.', len(result.paths))
            self._show_graph(ctx, result.paths, title, ('ancestor', result.ancestor))
        self._request(ctx, 'paths', (self.doc, *ctx['key'], pid), received)

    def _show_circle(self, ctx, circle=None):
        if circle is None or isinstance(circle, bool):
            item = ctx['tree'].currentItem()
            circle = item.data(0, Qt.UserRole) if item else None
        if not isinstance(circle, AncestryCircle):
            return
        key = ctx['key'], *circle.pair
        details = self.circle_cache.get(key)
        circles = details.circles if details is not None else ()
        number = circles.index(circle) if circle in circles else 0
        title = ' ↔ '.join(analysis_person_label(self.doc, pid) for pid in circle.pair)
        title += ' · ' + tr('Kreis {0} von {1}', number + 1, len(circles))
        if self._show_graph(ctx, circle.paths, title, ('circle', circle), pair=circle.pair, ancestors=circle.ancestors):
            ctx['circle'] = circle
            ctx['previous'].setEnabled(number > 0)
            ctx['following'].setEnabled(number < len(circles) - 1)
            for root_index in range(ctx['tree'].topLevelItemCount()):
                root = ctx['tree'].topLevelItem(root_index)
                for child_index in range(root.childCount()):
                    child = root.child(child_index)
                    if child.data(0, Qt.UserRole) == circle:
                        ctx['tree'].setCurrentItem(child)

    def _show_graph(self, ctx, paths, title, identity, **kwargs):
        options = self.options()
        key = ctx['key'], identity, options
        if key not in self.graph_cache:
            try:
                layout = build_analysis_layout(self.doc, paths, options, ctx['key'][0], **kwargs)
            except Exception as exc:
                self._message(ctx, 'Grafik konnte nicht erstellt werden: {0}', str(exc))
                return False
            job = LayoutCalculationDialog(layout, self.pages[ctx['kind']]['widget'])
            job.exec()
            if job.cancel_requested:
                self._message(ctx, 'Grafikerstellung abgebrochen. Die Liste bleibt erhalten.')
                job.deleteLater()
                return False
            if job.error or job.geometry is None:
                self._message(ctx, 'Grafik konnte nicht erstellt werden: {0}', job.error)
                job.deleteLater()
                return False
            self.graph_cache[key] = layout, job.geometry
            job.deleteLater()
        self._save_graph_state(ctx)
        layout, geometry = self.graph_cache[key]
        try:
            viewer = self.preview_factory(layout, geometry, ctx['graphic_layout'].parentWidget(), True)
        except Exception as exc:
            self._message(ctx, 'Grafik konnte nicht erstellt werden: {0}', str(exc))
            return False
        if ctx['viewer'] is not None:
            ctx['graphic_layout'].removeWidget(ctx['viewer'])
            ctx['viewer'].deleteLater()
        viewer.view.person_clicked.connect(lambda pid: self.person_details(pid, ctx['graphic']))
        ctx['viewer'], ctx['graph_key'] = viewer, key
        ctx['graphic_layout'].addWidget(viewer, 1)
        ctx['graph_title'].setText(title)
        already_showing_graph = ctx['stack'].currentIndex() == 1
        ctx['stack'].setCurrentIndex(1)
        if ctx['kind'] == 'circles' and already_showing_graph:
            self._refresh_circle_inbreeding()
        if key in ctx['graph_states']:
            transform, center = ctx['graph_states'][key]
            QTimer.singleShot(0, lambda: (viewer.view.setTransform(transform), viewer.view.centerOn(center)))
        return True

    def _save_graph_state(self, ctx):
        viewer = ctx['viewer']
        if viewer is not None:
            view = viewer.view
            ctx['graph_states'][ctx['graph_key']] = view.transform(), view.mapToScene(view.viewport().rect().center())

    def _move_circle(self, ctx, step):
        circle = ctx['circle']
        if circle is not None:
            details = self.circle_cache.get((ctx['key'], *circle.pair))
            circles = details.circles if details is not None else ()
            if circle in circles:
                index = max(0, min(len(circles) - 1, circles.index(circle) + step))
                self._show_circle(ctx, circles[index])

    def _large_view(self, ctx):
        if ctx['graph_key'] in self.graph_cache:
            layout, geometry = self.graph_cache[ctx['graph_key']]
            dialog = self.preview_factory(layout, geometry, self.pages[ctx['kind']]['widget'], False)
            dialog.view.person_clicked.connect(lambda pid: self.person_details(pid, dialog))
            dialog.exec()
            dialog.deleteLater()

    def _paths_list(self, ctx):
        if ctx['paths'] is None:
            self._message(ctx, 'Bitte zuerst einen Mehrfachvorfahren auswählen und Wege anzeigen.')
            return
        roles = {}
        for edge in biological_parent_edges(self.doc):
            roles.setdefault((edge.child_xref, edge.parent_xref), set()).add(edge.parent_role)
        sections = []
        for number, path in enumerate(ctx['paths'].paths, 1):
            position = 1
            for child, parent in zip(path, path[1:]):
                role = roles.get((child, parent), set())
                if len(role) != 1 or position is None:
                    position = None
                    break
                position = position * 2 + (0 if 'father' in role else 1)
            caption = tr('Weg {0}', number)
            if position is not None:
                caption += ' · ' + tr('Kekulé-Nummer {0}', position)
            sections.append('<b>' + html.escape(caption) + '</b><br>' + '<br>'.join(
                html.escape(analysis_person_label(self.doc, pid)) for pid in path))
        dialog = QDialog(self.pages[ctx['kind']]['widget'])
        dialog.setWindowTitle(tr('Abstammungswege'))
        dialog.resize(700, 600)
        root = QVBoxLayout(dialog)
        browser = QTextBrowser()
        browser.setHtml('<hr>'.join(sections))
        root.addWidget(browser)
        close = QPushButton(tr('Schließen'))
        close.clicked.connect(dialog.accept)
        root.addWidget(close)
        dialog.exec()
        dialog.deleteLater()

    def retranslate(self):
        self.tabs.setTabText(0, tr('Beziehungen'))
        self.tabs.setTabToolTip(0, tr(self.RELATIONSHIP_DESCRIPTION))
        for widget, source in tuple(self.bindings):
            try:
                widget.setText(tr(source))
            except RuntimeError:
                self.bindings.remove((widget, source))
        for widget, source in tuple(self.tooltip_bindings):
            try:
                widget.setToolTip(tr(source))
            except RuntimeError:
                self.tooltip_bindings.remove((widget, source))
        for kind, page in self.pages.items():
            self.tabs.setTabText(self.tabs.indexOf(page['widget']), tr(self.TITLES[kind]))
            self.tabs.setTabToolTip(self.tabs.indexOf(page['widget']), tr(self.DESCRIPTIONS[kind]))
            blocker = QSignalBlocker(page['depth'])
            page['depth'].setItemText(0, tr('Alle'))
            del blocker
            for ctx in page['contexts'].values():
                message = ctx['message']
                if ctx['summary'] is not None:
                    self._render(ctx, ctx['summary'])
                if not message[0].startswith('{0} ·'):
                    self._message(ctx, message[0], *message[1])
                if ctx['viewer'] is not None:
                    for button in ctx['viewer'].findChildren(QPushButton):
                        source = source_text(button.text())
                        if source is not None:
                            button.setText(tr(source))
        self._activate()
