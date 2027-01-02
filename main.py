from __future__ import annotations
from i18n import tr, language, set_language, source_text
import sys
import hashlib
from dataclasses import asdict, dataclass, replace
from collections import defaultdict, OrderedDict
from itertools import groupby
from pathlib import Path
from legal_info import LegalInformationDialog
from PySide6.QtCore import (Qt, QSortFilterProxyModel, QAbstractTableModel, QModelIndex,
                           QTimer, QObject, Signal, QRunnable, QThreadPool, QRectF,
                           QSettings, QTranslator, QLibraryInfo, QSignalBlocker)
from PySide6.QtGui import (QAction, QActionGroup, QColor, QBrush, QFont, QPainter, QPalette,
                           QPen, QPainterPath, QPainterPathStroker, QTextDocument, QFontMetricsF,
                           QTextLength, QTextTable)
from PySide6.QtWidgets import (QApplication, QMainWindow, QWidget, QFileDialog, QMessageBox,
    QVBoxLayout, QHBoxLayout, QLineEdit, QLabel, QPushButton, QTableView, QComboBox,
    QSplitter, QGroupBox, QFormLayout, QGridLayout, QScrollArea, QStatusBar,
    QHeaderView, QAbstractItemView, QStyledItemDelegate,
    QDialog, QTabWidget, QStackedWidget, QTextBrowser, QDialogButtonBox, QGraphicsScene, QGraphicsView,
    QGraphicsItem, QGraphicsRectItem, QGraphicsTextItem, QGraphicsPathItem,
    QSizePolicy,
    QDoubleSpinBox, QPlainTextEdit, QToolButton, QStyle, QStyleOptionGroupBox)
from PySide6.QtWidgets import QCheckBox, QTableWidget, QTableWidgetItem, QColorDialog, QFontComboBox
from gedcom import import_gedcom
from gedcom.importer import _joined_text
from search_filters import birth_year, matches_person, person_places
from genealogy.exclusions import excluded_person_xrefs
from genealogy.start_rules import StartPersonRules, calculate_multiple_start_persons
from genealogy.siblings import SIBLING_GENERATIONS, SIBLING_CHILD_YEARS, SiblingSettings, calculate_siblings, extend_visible_children
from genealogy.side_lines import SideLineResult
from genealogy.start_connections import calculate_start_connections
from genealogy.mrca import (MRCASettings, MRCAPathSelection, MRCA_GENERATIONS,
                            calculate_mrca_for_starts, calculate_selected_mrca)
from genealogy.kinship import KinshipIndex, select_connection_catalog
from genealogy.relative_search import describe_relative_partner, reference_relatedness, search_relative_partners
from genealogy.analysis_graph import build_connection_layout
from genealogy.layout_adapter import build_layout_input, _birth_year_for_layout, _year
from layout_process import LayoutCalculationDialog
from ancestry_panel import AncestryAnalysisPanel
from relative_search_panel import RelativeSearchPanel
from person_group_panel import PersonGroupPanel
from ancestry_task import AncestryTask
from clipboard_export import copy_browser
from genealogy.pedigree_format import (
    DEFAULT_PEDIGREE_DECIMAL_PLACES, PEDIGREE_DECIMAL_PLACES, pedigree_decimal_places,
    pedigree_percentage, pedigree_percentage_digits, set_pedigree_decimal_places,
)
from relative_results_table import COUPLE_DNA_HEADER
from inbreeding_display import CHECKBOX, TOOLTIP, UNAVAILABLE, InbreedingDisplay, inbreeding_number
from genealogy.route_rendering import (mrca_route_edge_ids,
                                       mrca_secondary_route_edge_ids,
                                       mrca_partner_segment_styles,
                                       partnership_route_segment_keys,
                                       visible_connection_points,
                                       node_fill_color,
                                       visible_route_segments)
from genealogy.layout_model import LayoutOptions
from genealogy.svg_renderer import write_svg
from genealogy.pdf_renderer import write_pdf, print_page, DEFAULT_PRINT_MARGINS_MM, print_stroke_sizes, FixedPrintStrokes, PrintTitle, title_reference_font, title_overlaps_layout, place_print_title, MM_PER_PT
from genealogy.person_typography import reference_font, FONT_REFERENCE_PIXELS
from genealogy.spouses import SpouseResult, SpouseSettings, calculate_ancestor_spouses
from project import ProjectManager, ProjectError
from help_content import EASY, COMPLEX
from help_content_en import EASY_EN, COMPLEX_EN


_START_PERSON_PAUSED_ROLE = Qt.UserRole + 1


class _StartPersonDelegate(QStyledItemDelegate):
    def initStyleOption(self, option, index):
        super().initStyleOption(option, index)
        if index.siblingAtColumn(0).data(_START_PERSON_PAUSED_ROLE):
            muted = option.palette.color(QPalette.Disabled, QPalette.Text)
            option.palette.setColor(QPalette.Text, muted)
            option.palette.setColor(QPalette.HighlightedText, muted)
            option.palette.setColor(QPalette.Highlight, option.palette.color(QPalette.Midlight))


class StartPeopleTable(QTableWidget):
    HEADERS = ('Name', 'Geburtsjahr', 'ID')

    def __init__(self):
        super().__init__(0, len(self.HEADERS))
        self.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.setSelectionMode(QAbstractItemView.SingleSelection)
        self.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.setItemDelegate(_StartPersonDelegate(self))
        self.verticalHeader().hide()
        header = self.horizontalHeader()
        header.setSectionsMovable(True)
        header.setFirstSectionMovable(True)
        header.setSectionResizeMode(QHeaderView.Interactive)
        for column, width in enumerate((145, 90, 125)):
            self.setColumnWidth(column, width)
        self.retranslate()

    def count(self):
        return self.rowCount()

    def setCurrentRow(self, row):
        if row < 0:
            self.setCurrentIndex(QModelIndex())
            self.clearSelection()
        else:
            self.setCurrentCell(row, 0)

    def append_person(self, xref, person, *, paused=False):
        name = person.name.replace('/', '').strip() if person else ''
        fallback = None if name else (
            '(ohne Namen)' if person else '(nicht in dieser GEDCOM-Version gefunden)')
        row = self.rowCount()
        self.insertRow(row)
        name_item = QTableWidgetItem(tr(fallback) if fallback else name)
        name_item.setData(Qt.UserRole, fallback)
        self.setItem(row, 0, name_item)
        year = QTableWidgetItem(birth_year(person.birth_date) if person else '')
        year.setTextAlignment(Qt.AlignCenter)
        self.setItem(row, 1, year)
        self.setItem(row, 2, QTableWidgetItem(xref))
        self.set_person_paused(row, paused)

    def set_person_paused(self, row, paused):
        item = self.item(row, 0)
        item.setData(_START_PERSON_PAUSED_ROLE, paused)
        tooltip = item.text()
        if paused:
            tooltip += '\n' + tr('Temporär deaktiviert')
        for column in range(self.columnCount()):
            self.item(row, column).setToolTip(tooltip)
        self.viewport().update()

    def retranslate(self):
        self.setHorizontalHeaderLabels([tr(source) for source in self.HEADERS])
        for row in range(self.rowCount()):
            item = self.item(row, 0)
            source = item.data(Qt.UserRole)
            if source:
                item.setText(tr(source))
            self.set_person_paused(row, bool(item.data(_START_PERSON_PAUSED_ROLE)))


def _highlight_primary_button(button):
    calculate_font = button.font()
    calculate_font.setBold(True)
    button.setFont(calculate_font)
    button.setMinimumHeight(40)
    button.setStyleSheet("""
        QPushButton {
            background-color: #2563eb;
            color: #ffffff;
            border: 2px solid #1e50a2;
            border-radius: 6px;
            padding: 8px 16px;
        }
        QPushButton:hover { background-color: #1d4ed8; }
        QPushButton:pressed { background-color: #1e40af; }
        QPushButton:focus { border-color: #ffbf47; }
        QPushButton:disabled {
            background-color: #e5e7eb;
            color: #6b7280;
            border-color: #d1d5db;
        }
    """)


_START_RULE_DEFAULTS = {
    "ancestors": "none", "descendants": "none", "ancestor_depth": "all",
    "descendant_depth": "all",
}
_START_RULE_OPTIONS = (
    ('Alle', "all"),
    ('Keine', "none"),
    ('Mutter / Tochter (X)', "X"),
    ('Vater / Sohn (Y)', "Y"),
)
_SIBLING_MODE_OPTIONS = (
    ('Keine Geschwister', "none"),
    ('Alle Geschwister', "all"),
    ('Mit Ehe/Partnerschaft', "partnered"),
    ('Mit biologischen Kindern', "biological_children"),
    ('Mit biologischen Nachfahren', "biological_descendants"),
)


def _normalize_start_scope(value, default):
    if isinstance(value, bool):
        return "all" if value else "none"
    if isinstance(value, str):
        normalized = value.strip()
        if normalized.lower() in ("all", "none"):
            return normalized.lower()
        if normalized.upper() in ("X", "Y"):
            return normalized.upper()
    return default


def _normalize_start_depth(value):
    if value in (None, "all", "Alle"):
        return "all"
    if isinstance(value, bool):
        return "all"
    try:
        depth = int(value)
    except (TypeError, ValueError):
        return "all"
    return depth if 1 <= depth <= 15 else "all"


def _engine_scope(value):
    return {"all": True, "none": False, "X": "X", "Y": "Y"}[value]

class _PeopleTable(QTableView):
    """Reflow note rows after column edits without Qt's recursive auto sizing."""

    def __init__(self):
        super().__init__()
        self.verticalHeader().setSectionResizeMode(QHeaderView.Interactive)
        self._row_timer = QTimer(self)
        self._row_timer.setSingleShot(True)
        self._row_timer.timeout.connect(self._resize_note_rows)
        self.horizontalHeader().sectionResized.connect(self._column_resized)

    def setModel(self, model):
        super().setModel(model)
        model.modelReset.connect(self._schedule_rows)
        model.layoutChanged.connect(self._schedule_rows)
        model.rowsInserted.connect(self._schedule_rows)
        model.rowsRemoved.connect(self._schedule_rows)
        model.dataChanged.connect(self._notes_changed)
        self._schedule_rows()

    def _notes_changed(self, first, last, _roles):
        if first.column() <= 7 <= last.column():
            self._schedule_rows()

    def _column_resized(self, column, *_):
        if column == 7:
            self._schedule_rows()

    def _schedule_rows(self, *_):
        self._row_timer.start(100)

    def _resize_note_rows(self):
        model = self.model()
        if model is None:
            return
        document = QTextDocument()
        document.setDefaultFont(self.font())
        document.setDocumentMargin(0)
        width = max(1, self.columnWidth(7) - 8)
        normal_height = self.fontMetrics().height() + 8
        heights = {}
        for row in range(model.rowCount()):
            notes = model.data(model.index(row, 7), Qt.DisplayRole) or ""
            if notes not in heights:
                document.setPlainText(notes)
                document.setTextWidth(width)
                heights[notes] = max(normal_height, int(document.size().height()) + 8)
            if self.rowHeight(row) != heights[notes]:
                self.setRowHeight(row, heights[notes])


class PeopleTableModel(QAbstractTableModel):
    HEADERS = ["GEDCOM-ID", "Name", 'Geschlecht', 'Geburt', 'Geburtsort', 'Tod', 'Familien', 'Notizen',
               'Inz.-coeff.']
    INBREEDING_COLUMN = len(HEADERS) - 1
    BIRTH_COLUMN = HEADERS.index('Geburt')
    def __init__(self, people=None):
        super().__init__()
        self.people = list(people or [])
        self.note_texts = {}
        self.place_texts = {}
        self.note_records = ()
        self.inbreeding = {}
    def set_people(self, people, note_records=()):
        self.beginResetModel()
        self.people = sorted(people, key=lambda p: (p.name.casefold(), p.xref))
        self.inbreeding.clear()
        self.note_records = tuple(note_records)
        self.place_texts = {p.xref: person_places(p) for p in self.people}
        self.refresh_note_texts()
        self.endResetModel()

    def set_inbreeding(self, values):
        self.inbreeding = values
        self.refresh_inbreeding_text()

    def refresh_inbreeding_text(self):
        if self.people:
            column = self.INBREEDING_COLUMN
            self.dataChanged.emit(self.index(0, column), self.index(len(self.people) - 1, column),
                                  [Qt.DisplayRole, Qt.ToolTipRole, Qt.UserRole])
    def refresh_note_texts(self):
        shared = {record.xref: _joined_text(record) for record in self.note_records
                  if record.tag == "NOTE" and record.xref}
        self.note_texts = {
            p.xref: "\n\n".join(
                shared.get(note.linked_xref, tr('Nicht aufgelöste Notiz {0}', f'{note.linked_xref}'))
                if note.linked_xref else note.text.strip()
                for note in p.notes
                if note.linked_xref or note.text.strip())
            for p in self.people
        }
    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.people)
    def columnCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.HEADERS)
    def headerData(self, section, orientation, role=Qt.DisplayRole):
        if role == Qt.DisplayRole and orientation == Qt.Horizontal:
            return tr(self.HEADERS[section])
        if role == Qt.ToolTipRole and orientation == Qt.Horizontal and section == self.INBREEDING_COLUMN:
            return tr(TOOLTIP)
        return None
    def data(self, index, role=Qt.DisplayRole):
        if not index.isValid(): return None
        p = self.people[index.row()]
        if index.column() == self.BIRTH_COLUMN and role == Qt.UserRole:
            year = birth_year(p.birth_date)
            return int(year) if year else None
        if index.column() == self.INBREEDING_COLUMN:
            result = self.inbreeding.get(p.xref)
            coefficient = inbreeding_number(result)
            if role == Qt.UserRole:
                return coefficient
            if role == Qt.ToolTipRole:
                return tr(TOOLTIP)
            if role == Qt.DisplayRole and p.xref in self.inbreeding:
                if coefficient is None:
                    return UNAVAILABLE
                return tr('{0} % (Teilwert)' if result.partial else '{0} %', pedigree_percentage_digits(coefficient))
            return None
        notes = self.notes_for(p)
        values = [p.xref, p.name, p.sex, p.birth_date, p.birth_place, p.death_date, str(len(p.fams)), notes]
        if role == Qt.DisplayRole: return values[index.column()]
        if role == Qt.ToolTipRole:
            if index.column() == 7:
                return notes
            return tr('{0}\n{1}\nGeburt: {2} {3}\nTod: {4} {5}', f'{p.xref}', f'{p.name}', f'{p.birth_date}', f'{p.birth_place}', f'{p.death_date}', f'{p.death_place}')
        return None
    def person_at(self, row): return self.people[row]
    def notes_for(self, person):
        return self.note_texts.get(person.xref, "\n\n".join(
            n.text.strip() for n in person.notes if n.text.strip()))


import html


def _person_label(doc, xref):
    if not xref:
        return tr('unbekannt')
    person = doc.people.get(xref)
    return f"{person.name or tr('(ohne Namen)')} [{xref}]" if person else tr('{0} (nicht gefunden)', f'{xref}')


def _connection_person_label(doc, xref):
    p = doc.people[xref]
    name = p.name.replace("/", "").strip() or " ".join(filter(None, (p.given_name, p.surname))) or xref
    dates = []
    birth = _year(p.birth_date)
    if birth:
        dates.append(f"* {birth}")
    else:
        baptism = _birth_year_for_layout(doc, xref)
        if baptism:
            dates.append(tr('getauft {0}', f'{baptism}'))
    death = _year(p.death_date)
    if death:
        dates.append(f"† {death}")
    return f"{name} ({', '.join(dates)})" if dates else name


def _event_text(person, tag):
    node = person.raw_record.first(tag) if person.raw_record else None
    if not node:
        return ""
    date = node.text("DATE")
    place = node.text("PLAC")
    parts = [x for x in (date, place) if x]
    return " – ".join(parts)


def _relationship_label(value):
    value = (value or "birth").strip().lower()
    labels = {
        "birth": tr('biologisch'),
        "adopted": tr('adoptiert'),
        "foster": tr('Pflegebeziehung'),
        "sealing": tr('Siegelungsbeziehung'),
    }
    return labels.get(value, value)


class PersonDetailDialog(QDialog):
    """Read-only detail view based on the imported GEDCOM document."""

    def __init__(self, doc, person, parent=None):
        super().__init__(parent)
        self.doc = doc
        self.person = person
        self.setWindowTitle(tr('Personendetails – {0}', f'{person.name or person.xref}'))
        self.resize(820, 680)

        layout = QVBoxLayout(self)
        heading = QLabel(f"<h2>{html.escape(person.name or tr('(ohne Namen)'))}</h2>"
                         f"<span style='color:#666'>GEDCOM-ID: {html.escape(person.xref)}</span>")
        heading.setTextFormat(Qt.RichText)
        layout.addWidget(heading)

        tabs = QTabWidget()
        tabs.addTab(self._browser(self._overview_html()), tr('Stammdaten'))
        tabs.addTab(self._browser(self._family_html()), tr('Familie'))
        tabs.addTab(self._browser(self._notes_media_html()), tr('Notizen & Medien'))
        layout.addWidget(tabs, 1)

        buttons = QDialogButtonBox(QDialogButtonBox.Close)
        self.add_start_button = buttons.addButton(
            tr('Zu Startpersonen hinzufügen'), QDialogButtonBox.ActionRole)
        self.add_start_button.clicked.connect(self._add_as_start_person)
        self._refresh_add_start_button()
        buttons.rejected.connect(self.reject)
        buttons.accepted.connect(self.accept)
        layout.addWidget(buttons)

    def _start_person_owner(self):
        owner = self.parentWidget()
        while owner is not None:
            if (getattr(owner, 'doc', None) is self.doc
                    and callable(getattr(owner, 'add_start_person', None))):
                return owner
            owner = owner.parentWidget()
        return None

    def _refresh_add_start_button(self):
        owner = self._start_person_owner()
        available = owner is not None and self.person.xref in owner.doc.people
        selected = available and self.person.xref in owner.selected_ids
        self.add_start_button.setVisible(owner is not None)
        self.add_start_button.setEnabled(available and not selected)
        self.add_start_button.setText(tr('Bereits als Startperson ausgewählt') if selected
                                      else tr('Zu Startpersonen hinzufügen'))
        self.add_start_button.setToolTip(tr(
            'Übernimmt diese Person mit den Standardregeln in die Startpersonenliste. '
            'Die Grafik wird erst nach Ahnen-Netzwerk Berechnen neu erstellt.'))

    def _add_as_start_person(self):
        owner = self._start_person_owner()
        if owner is not None:
            owner.add_start_person(self.person.xref, preserve_graph=True)
        self._refresh_add_start_button()

    def _browser(self, content):
        browser = QTextBrowser()
        browser.setOpenExternalLinks(False)
        browser.setHtml(content)
        return browser

    def _section(self, title, rows):
        out = [f"<h3>{html.escape(title)}</h3><table width='100%' cellspacing='5'>"]
        if not rows:
            out.append(tr('<tr><td><i>Keine Angaben vorhanden</i></td></tr>'))
        for label, value in rows:
            out.append("<tr><td width='155' valign='top'><b>" +
                       html.escape(str(label)) + "</b></td><td>" +
                       html.escape(str(value)).replace("\\n", "<br>") + "</td></tr>")
        out.append("</table>")
        return "".join(out)

    def _overview_html(self):
        p = self.person
        rows = [
            ("Name", p.name), (tr('Vorname'), p.given_name), (tr('Nachname'), p.surname),
            (tr('Geschlecht'), p.sex), (tr('Geburt'), p.birth_date),
            (tr('Geburtsort'), p.birth_place), (tr('Taufe'), _event_text(p, "BAPM") or _event_text(p, "CHR")),
            (tr('Tod'), p.death_date), (tr('Sterbeort'), p.death_place),
            (tr('Begräbnis'), _event_text(p, "BURI")),
        ]
        rows = [(k, v or "–") for k, v in rows]
        return self._section(tr('Personenstammdaten'), rows)

    def _family_html(self):
        p = self.person
        chunks = []

        # Parent entries, preserving biological vs social relationship labels.
        parent_rows = []
        for fam_id in p.famc:
            fam = self.doc.families.get(fam_id)
            if not fam:
                parent_rows.append((tr('Familie'), tr('{0} (nicht gefunden)', f'{fam_id}')))
                continue
            rel = fam.child_relationships.get(p.xref)
            father_rel = rel.father_relationship if rel else "birth"
            mother_rel = rel.mother_relationship if rel else "birth"
            if fam.husband_xref:
                parent_rows.append((tr('Vater'), f"{_person_label(self.doc, fam.husband_xref)} – {_relationship_label(father_rel)}"))
            if fam.wife_xref:
                parent_rows.append((tr('Mutter'), f"{_person_label(self.doc, fam.wife_xref)} – {_relationship_label(mother_rel)}"))
        chunks.append(self._section(tr('Eltern'), parent_rows))

        # Partnerships and children for each family in which this person is a spouse.
        partner_rows, child_rows = [], []
        for fam_id in p.fams:
            fam = self.doc.families.get(fam_id)
            if not fam:
                partner_rows.append((tr('Familie'), tr('{0} (nicht gefunden)', f'{fam_id}')))
                continue
            partner_id = fam.wife_xref if fam.husband_xref == p.xref else fam.husband_xref
            if partner_id:
                partner_rows.append((tr('Partner/in'), _person_label(self.doc, partner_id)))
            marriage = " – ".join(x for x in (fam.marriage_date, fam.marriage_place) if x)
            if marriage:
                partner_rows.append((tr('Partnerschaft'), marriage))
            for child_id in fam.child_xrefs:
                child = self.doc.people.get(child_id)
                rel = fam.child_relationships.get(child_id)
                if fam.husband_xref == p.xref:
                    relation = rel.father_relationship if rel else "birth"
                elif fam.wife_xref == p.xref:
                    relation = rel.mother_relationship if rel else "birth"
                else:
                    relation = "unknown"
                child_rows.append((tr('Kind'), f"{_person_label(self.doc, child_id)} – {_relationship_label(relation)}"))

        chunks.append(self._section(tr('Ehen und Partnerschaften'), partner_rows))
        chunks.append(self._section(tr('Kinder'), child_rows))

        # Biological siblings only: at least one shared parent is marked birth for both children.
        sibling_ids = set()
        for fam_id in p.famc:
            fam = self.doc.families.get(fam_id)
            if not fam:
                continue
            current_rel = fam.child_relationships.get(p.xref)
            current_f = current_rel.father_relationship if current_rel else "birth"
            current_m = current_rel.mother_relationship if current_rel else "birth"
            for sibling_id in fam.child_xrefs:
                if sibling_id == p.xref or sibling_id not in self.doc.people:
                    continue
                sibling_rel = fam.child_relationships.get(sibling_id)
                sibling_f = sibling_rel.father_relationship if sibling_rel else "birth"
                sibling_m = sibling_rel.mother_relationship if sibling_rel else "birth"
                shared_bio_parent = (
                    bool(fam.husband_xref) and current_f == "birth" and sibling_f == "birth"
                ) or (
                    bool(fam.wife_xref) and current_m == "birth" and sibling_m == "birth"
                )
                if shared_bio_parent:
                    sibling_ids.add(sibling_id)
        sibling_rows = [(tr('Geschwister'), _person_label(self.doc, sid))
                        for sid in sorted(sibling_ids, key=lambda x: (self.doc.people[x].name.casefold(), x))]
        chunks.append(self._section(tr('Biologische Geschwister'), sibling_rows))
        return "".join(chunks)

    def _notes_media_html(self):
        p = self.person
        notes = []
        for note in p.notes:
            label = tr('Notiz (GEDCOM-Ebene {0})', f'{note.level}')
            notes.append((label, note.text or tr('(leere Notiz)')))
        chunks = [self._section(tr('Notizen'), notes)]

        media_rows = []
        for media_id in p.media_refs:
            obj = self.doc.media.get(media_id)
            if obj:
                desc = " | ".join(x for x in (obj.title, obj.file_path, obj.form, obj.media_type) if x)
                media_rows.append((tr('Multimedia'), f"{media_id}: {desc or tr('keine Dateiangaben im GEDCOM')}"))
            else:
                media_rows.append((tr('Multimedia'), tr('{0}: Referenz nicht aufgelöst', f'{media_id}')))
        chunks.append(self._section(tr('Multimedia-Verknüpfungen'), media_rows))
        return "".join(chunks)



class CalculationResultsDialog(QDialog):
    """Read-only, sortable overview of all people in one calculation."""

    HEADERS = ["Name", "GEDCOM-ID", 'Generation(en), äußerste Pfadtiefen',
               'Startperson(en)', 'Aufnahme über']

    def __init__(self, doc, calculation, siblings, side_lines, summary, parent=None,
                 mrca=None, line_groups=None, layout_options=None, spouses=None,
                 calculation_report=""):
        super().__init__(parent)
        self.doc = doc
        self.calculation = calculation
        self.siblings = siblings
        self.side_lines = side_lines
        self.mrca = mrca
        self.spouses = spouses
        self.calculation_report = calculation_report
        self.line_groups = line_groups or []
        self.layout_options = layout_options or LayoutOptions()
        self.setWindowTitle(tr('Berechnungsergebnis – Personenübersicht'))
        self.resize(1120, 720)
        layout = QVBoxLayout(self)
        self.summary_label = QLabel(summary)
        self.summary_label.setWordWrap(True)
        layout.addWidget(self.summary_label)

        self.table = QTableWidget(0, len(self.HEADERS), self)
        self.table.setHorizontalHeaderLabels([tr(label) for label in self.HEADERS])
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setSortingEnabled(False)
        self.table.setWordWrap(False)
        layout.addWidget(self.table, 1)

        rows = self._build_rows(doc, calculation, siblings, side_lines, mrca, spouses)
        self.table.setRowCount(len(rows))
        for row_index, values in enumerate(rows):
            for column, value in enumerate(values):
                item = QTableWidgetItem(value)
                if column == 1:
                    item.setData(Qt.UserRole, value)
                self.table.setItem(row_index, column, item)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(4, QHeaderView.Stretch)
        self.table.setSortingEnabled(True)
        self.table.cellDoubleClicked.connect(self._open_person_details)

        buttons_row = QHBoxLayout()
        self.layout_button = QPushButton(tr('Layoutvorschau / Export…'))
        _highlight_primary_button(self.layout_button)
        self.layout_button.clicked.connect(self._open_layout_preview)
        buttons_row.addWidget(self.layout_button)
        buttons_row.addStretch(1)
        buttons = QDialogButtonBox(QDialogButtonBox.Close)
        buttons.rejected.connect(self.reject)
        buttons.accepted.connect(self.accept)
        buttons_row.addWidget(buttons)
        layout.addLayout(buttons_row)

    def _open_layout_preview(self):
        name_memberships = defaultdict(list)
        male_memberships = defaultdict(list)
        for group in self.line_groups:
            key = "name_line_ids" if group.get("kind") == "name" else "male_line_ids"
            for xref in group.get("members", ()):
                if key == "name_line_ids":
                    name_memberships[xref].append(group.get("id", ""))
                else:
                    male_memberships[xref].append(group.get("id", ""))
        try:
            layout_input = build_layout_input(
                self.doc, self.calculation, siblings=self.siblings,
                side_lines=self.side_lines, mrca=self.mrca, spouses=self.spouses,
                options=self.layout_options,
                name_line_memberships=name_memberships,
                male_line_memberships=male_memberships,
            )
            self.layout_button.setEnabled(False)
            job = LayoutCalculationDialog(layout_input, self)
            try:
                job.exec()
            finally:
                self.layout_button.setEnabled(True)
                job.deleteLater()
            if job.cancel_requested:
                return
            if job.error:
                raise RuntimeError(job.error)
            geometry = job.geometry
            if geometry is None:
                return
        except Exception as exc:
            QMessageBox.critical(self, tr('Layout konnte nicht erstellt werden'), str(exc))
            return
        preview = LayoutPreviewDialog(
            layout_input, geometry, self,
            calculation_report=self.calculation_report,
        )
        preview.view.person_clicked.connect(self._preview_person_details)
        preview.exec()

    def _preview_person_details(self, xref):
        person = self.doc.people.get(xref)
        if person is not None:
            PersonDetailDialog(self.doc, person, self).exec()

    @staticmethod
    def _build_rows(doc, calculation, siblings, side_lines, mrca=None, spouses=None):
        affiliations: dict[str, set[str]] = defaultdict(set)
        generations: dict[str, dict[str, set[int]]] = defaultdict(lambda: defaultdict(set))
        reasons: dict[str, dict[str, set[str]]] = defaultdict(lambda: defaultdict(set))
        people = calculation.people | siblings.people | side_lines.people
        if mrca is not None:
            people.update(mrca.people)
        if spouses is not None:
            people.update(spouses.people)

        for start_xref, result in calculation.start_results.items():
            for person_xref in result.people:
                affiliations[person_xref].add(start_xref)
                if person_xref == start_xref:
                    reasons[person_xref][start_xref].add(tr('Startperson'))
            for direction, traversal in result.traversals.items():
                signed = -1 if direction == "ancestors" else 1
                bounds = traversal.path_depth_bounds(targets=result.people)
                direction_label = tr('Vorfahren') if direction == "ancestors" else tr('Nachfahren')
                for person_xref, (shortest, longest) in bounds.items():
                    generations[person_xref][start_xref].update(
                        (signed * shortest, signed * longest))
                    if person_xref != start_xref:
                        reasons[person_xref][start_xref].add(direction_label)

        # Sibling selection always carries a full ancestor graph. Use it to
        # show path depths even when ordinary ancestor rules are switched off.
        for start_xref, selected in siblings.start_results.items():
            people.update(selected.people)
            traversal = selected.source_traversal
            if traversal:
                bounds = traversal.path_depth_bounds(targets=selected.people)
                for person_xref, (shortest, longest) in bounds.items():
                    affiliations[person_xref].add(start_xref)
                    generations[person_xref][start_xref].update((-shortest, -longest))
                    if person_xref != start_xref:
                        reasons[person_xref][start_xref].add(tr('Ahnenpfad zum Geschwisterzweig'))
            sibling_ids = set(selected.provenance)
            sibling_generations: dict[str, set[int]] = defaultdict(set)
            for sibling_xref, origins in selected.provenance.items():
                for origin in origins:
                    affiliations[sibling_xref].add(start_xref)
                    sibling_generations[sibling_xref].add(origin.ancestor_generation)
                    generations[sibling_xref][start_xref].add(origin.ancestor_generation)
                    reasons[sibling_xref][start_xref].add(
                        tr('Geschwister von {0}', f'{origin.ancestor_xref}'))
                    generations[origin.ancestor_xref][start_xref].add(origin.ancestor_generation)
                    generations[origin.shared_parent_xref][start_xref].add(
                        origin.ancestor_generation - 1)
                    affiliations[origin.ancestor_xref].add(start_xref)
                    affiliations[origin.shared_parent_xref].add(start_xref)
                    reasons[origin.shared_parent_xref][start_xref].add(
                        tr('Gemeinsamer biologischer Elternteil'))

            for edge in selected.partner_edges:
                sibling_xref = edge.person_xref if edge.person_xref in sibling_ids else edge.partner_xref
                partner_xref = edge.partner_xref if sibling_xref == edge.person_xref else edge.person_xref
                affiliations[partner_xref].add(start_xref)
                reasons[partner_xref][start_xref].add(tr('Partner/in eines Geschwisters'))
                generations[partner_xref][start_xref].update(sibling_generations.get(sibling_xref, ()))
            for edge in selected.parent_edges:
                if edge.parent_xref not in sibling_ids or edge.child_xref == edge.parent_xref:
                    continue
                child_xref = edge.child_xref
                affiliations[child_xref].add(start_xref)
                reasons[child_xref][start_xref].add(tr('Biologisches Kind eines Geschwisters'))
                generations[child_xref][start_xref].update(
                    generation + 1 for generation in sibling_generations.get(edge.parent_xref, ()))

        # Side-line paths consist of ancestor routes; their full source graph
        # is also available above through the per-start sibling traversal.
        for start_xref, selected_people in side_lines.per_start_people.items():
            traversal = None if side_lines.start_connections else siblings.start_results.get(start_xref)
            traversal = traversal.source_traversal if traversal else None
            if traversal:
                bounds = traversal.path_depth_bounds(targets=selected_people)
                for person_xref, (shortest, longest) in bounds.items():
                    generations[person_xref][start_xref].update((-shortest, -longest))
            for person_xref in selected_people:
                affiliations[person_xref].add(start_xref)
                reasons[person_xref][start_xref].add(tr(
                    'Verbindung der Startpersonen' if side_lines.start_connections else 'Verbindende Seitenlinie'))

        if mrca is not None:
            for pair in mrca.pairs.values():
                for person_xref in pair.people:
                    affiliations[person_xref].update((pair.first_start_xref, pair.second_start_xref))
                    first_other = doc.people.get(pair.second_start_xref)
                    second_other = doc.people.get(pair.first_start_xref)
                    first_name = first_other.name if first_other and first_other.name else pair.second_start_xref
                    second_name = second_other.name if second_other and second_other.name else pair.first_start_xref
                    reasons[person_xref][pair.first_start_xref].add(tr('MRCA-Verbindung mit {0}', f'{first_name}'))
                    reasons[person_xref][pair.second_start_xref].add(tr('MRCA-Verbindung mit {0}', f'{second_name}'))

        if spouses is not None:
            for start_xref, depths in spouses.ancestor_generations.items():
                for person_xref, depth in depths.items():
                    affiliations[person_xref].add(start_xref)
                    generations[person_xref][start_xref].add(-depth)
                    reasons[person_xref][start_xref].add(tr('Ahnenpfad zur Partnerergänzung'))
            for partner_xref, sources in spouses.provenance.items():
                for source_xref in sources:
                    source_person = doc.people.get(source_xref)
                    source_name = (source_person.name if source_person and source_person.name
                                   else source_xref)
                    source_starts = affiliations.get(source_xref, {source_xref})
                    for start_xref in source_starts:
                        affiliations[partner_xref].add(start_xref)
                        reasons[partner_xref][start_xref].add(
                            tr('Ehepartner/Partner von {0}', f'{source_name}')
                        )
                        generations[partner_xref][start_xref].update(
                            generations[source_xref].get(start_xref, ()))

        def signed(value):
            return f"−{abs(value)}" if value < 0 else str(value)

        def person_name(xref):
            person = doc.people.get(xref)
            return person.name if person and person.name else xref

        output = []
        for xref in sorted(people, key=lambda pid: (person_name(pid).casefold(), pid)):
            generation_text = []
            for start_xref in sorted(affiliations[xref]):
                depths = generations[xref].get(start_xref, set())
                if not depths:
                    continue
                low, high = min(depths), max(depths)
                value = signed(low) if low == high else tr('{0} bis {1}', f'{signed(low)}', f'{signed(high)}')
                start_person = doc.people.get(start_xref)
                start_label = start_person.name if start_person and start_person.name else start_xref
                generation_text.append(f"{start_label}: {value}")
            start_labels = []
            reason_labels = []
            for start_xref in sorted(affiliations[xref]):
                start_person = doc.people.get(start_xref)
                start_labels.append((start_person.name if start_person and start_person.name
                                     else start_xref) + f" [{start_xref}]")
                reason_labels.extend(sorted(reasons[xref].get(start_xref, ())))
            output.append((person_name(xref), xref,
                           "; ".join(generation_text) or "—",
                           "; ".join(start_labels) or "—",
                           "; ".join(dict.fromkeys(reason_labels)) or "—"))
        return output

    def _open_person_details(self, row, _column):
        item = self.table.item(row, 1)
        person = self.doc.people.get(item.text()) if item else None
        if person:
            PersonDetailDialog(self.doc, person, self).exec()


class ZoomGraphicsView(QGraphicsView):
    """Graphics view with cursor-centered wheel zoom and bounded scaling."""

    person_clicked = Signal(str)

    def __init__(self, scene, parent=None):
        super().__init__(scene, parent)
        self._zoom_factor = 1.0
        self._route_click_start = None
        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.AnchorUnderMouse)

    def zoom_by(self, factor):
        current = self.transform().m11()
        target = max(0.03, min(12.0, current * factor))
        actual = target / current if current else 1.0
        self.scale(actual, actual)
        self._zoom_factor = target
        return target

    def wheelEvent(self, event):
        steps = event.angleDelta().y() / 120.0
        if steps:
            self.zoom_by(1.2 ** steps)
            event.accept()
            return
        super().wheelEvent(event)

    def mousePressEvent(self, event):
        self._route_click_start = event.position().toPoint()
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event):
        press_position = self._route_click_start
        release_position = event.position().toPoint()
        super().mouseReleaseEvent(event)
        self._route_click_start = None
        if (event.button() != Qt.LeftButton or press_position is None
                or (release_position - press_position).manhattanLength()
                > QApplication.startDragDistance()):
            return
        scene_position = self.mapToScene(release_position)
        for item in self.scene().items(scene_position):
            if isinstance(item, _InspectableRouteSegment):
                item.inspect_callback(item)
                break
            if isinstance(item.data(0), str):
                self.person_clicked.emit(item.data(0))
                break


class LayoutDebugInfoDialog(QDialog):
    """Separate, copyable operational report for one rendered layout."""

    def __init__(self, report, parent=None, title='Layout-Debuginfo / Operationsprotokoll',
                 report_factory=None):
        super().__init__(parent, Qt.Window)
        self.source_title = source_text(title) or title
        self.report_factory = report_factory
        self.setWindowTitle(tr(title))
        self.resize(900, 680)
        root = QVBoxLayout(self)
        self.report_edit = QPlainTextEdit(self)
        self.report_edit.setReadOnly(True)
        self.report_edit.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self.report_edit.setPlainText(report)
        root.addWidget(self.report_edit, 1)
        buttons = QHBoxLayout()
        copy_button = QPushButton(tr('Protokoll kopieren'))
        copy_button.clicked.connect(
            lambda: QApplication.clipboard().setText(self.report_edit.toPlainText())
        )
        buttons.addWidget(copy_button)
        save_button = QPushButton(tr('Protokoll speichern…'))
        save_button.clicked.connect(self._save_report)
        buttons.addWidget(save_button)
        buttons.addStretch(1)
        close_button = QPushButton(tr('Schließen'))
        close_button.clicked.connect(self.close)
        buttons.addWidget(close_button)
        root.addLayout(buttons)

    def retranslate(self):
        self.setWindowTitle(tr(self.source_title))
        for button in self.findChildren(QPushButton):
            source = source_text(button.text())
            if source is not None:
                button.setText(tr(source))
        if self.report_factory is not None:
            position = self.report_edit.verticalScrollBar().value()
            self.report_edit.setPlainText(self.report_factory())
            self.report_edit.verticalScrollBar().setValue(position)

    def _save_report(self):
        path, _selected_filter = QFileDialog.getSaveFileName(
            self, tr('Protokoll speichern'), tr('Ahnen-Netz-Debug.txt'),
            tr('Textdateien (*.txt);;Alle Dateien (*)'),
        )
        if not path:
            return
        try:
            Path(path).write_text(self.report_edit.toPlainText(), encoding="utf-8")
        except OSError as exc:
            QMessageBox.critical(self, tr('Protokoll konnte nicht gespeichert werden'), str(exc))


class _InspectableRouteSegment(QGraphicsPathItem):
    """A visible route segment with a forgiving click target and provenance."""

    def __init__(self, path, pen, segment_index, color_name, dashed,
                 first, second, edge_ids, inspect_callback):
        super().__init__(path)
        self.segment_index = segment_index
        self.color_name = color_name
        self.dashed = dashed
        self.first = first
        self.second = second
        self.edge_ids = tuple(edge_ids)
        self.inspect_callback = inspect_callback
        self.base_pen = QPen(pen)
        self.setPen(pen)
        # Let QGraphicsView keep its normal hand-pan behavior. It resolves a
        # click against this item's expanded shape after the gesture ends.
        self.setAcceptedMouseButtons(Qt.NoButton)
        self.setAcceptHoverEvents(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable, True)
        self.setData(0, segment_index)
        self.setData(1, self.edge_ids)
        self.setToolTip(tr('Kante untersuchen: ') + ", ".join(self.edge_ids))

    def shape(self):
        # Lines are often only 1–2 px wide. Expand hit testing without changing
        # their appearance so the route can be selected reliably at normal zoom.
        stroker = QPainterPathStroker()
        stroker.setWidth(max(9.0, self.pen().widthF() + 6.0))
        return stroker.createStroke(self.path())

    def boundingRect(self):
        padding = max(9.0, self.pen().widthF() + 6.0) / 2.0
        return super().boundingRect().adjusted(-padding, -padding, padding, padding)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.inspect_callback(self)
            event.accept()
            return
        super().mousePressEvent(event)

    def set_inspected(self, inspected):
        pen = QPen(self.base_pen)
        if inspected:
            pen.setColor(QColor("#ff8c00"))
            pen.setWidthF(max(pen.widthF() + 2.0, 3.0))
        self.prepareGeometryChange()
        self.setPen(pen)


def _print_page_text(page):
    return tr('PDF: {0} × {1} mm | Schrift: {2} pt ({3} mm)',
              f'{page.width_mm:.1f}', f'{page.height_mm:.1f}',
              f'{page.font_pt:.2f}', f'{page.font_mm:.2f}') + ' | ' + tr(
                  'Nutzbare Zeichenfläche: {0} × {1} mm',
                  f'{page.usable_width_mm:.1f}', f'{page.usable_height_mm:.1f}')


def _add_print_title_items(scene, title_geometry, coordinate_scale=1.0,
                           offset_x=0.0, offset_y=0.0, color=Qt.black):
    """Use the same explicit line baselines as the vector exporters."""
    t = title_geometry
    font = title_reference_font(t.title)
    ascent = QFontMetricsF(font).ascent()
    factor = t.title.font_pt / FONT_REFERENCE_PIXELS * coordinate_scale
    items = []
    for line in t.lines:
        if not line.text:
            continue
        item = scene.addSimpleText(line.text, font)
        item.setBrush(QBrush(color))
        item.setScale(factor)
        item.setPos(offset_x + line.baseline_x * coordinate_scale,
                    offset_y + line.baseline_y * coordinate_scale - ascent * factor)
        items.append(item)
    return items[0] if len(items) == 1 else scene.createItemGroup(items)


class PrintFormatDialog(QDialog):
    """Fit an existing vector layout proportionally to a paper envelope."""

    def __init__(self, layout_input, geometry, target_mm=None, parent=None, *,
                 margins_mm=DEFAULT_PRINT_MARGINS_MM, monochrome=False, fixed_strokes=None, print_title=None):
        super().__init__(parent)
        self.layout_input, self.geometry = layout_input, geometry
        self._page_key = None
        self._base_page = None
        self._title_segments = None
        self._title_points = None
        self.setWindowTitle(tr('Druckformat (PDF / SVG)'))
        root = QVBoxLayout(self)
        form = QFormLayout()
        self.fit_format = QCheckBox(tr('An maximales Druckformat anpassen'))
        self.fit_format.setChecked(target_mm is not None)
        form.addRow(self.fit_format)
        self.width_mm, self.height_mm = QDoubleSpinBox(), QDoubleSpinBox()
        natural = print_page(layout_input, geometry)
        defaults = (5000.0, 1050.0) if natural.width_mm >= natural.height_mm else (1050.0, 5000.0)
        for field, value, label in zip((self.width_mm, self.height_mm), target_mm or defaults,
                                       (tr('Maximale Breite:'), tr('Maximale Höhe:'))):
            field.setRange(10.0, 5080.0)
            field.setDecimals(1)
            field.setSingleStep(10.0)
            field.setSuffix(' mm')
            field.setValue(value)
            form.addRow(label, field)
            field.valueChanged.connect(self._refresh)
        self.individual_margins = QCheckBox(tr('Ränder individuell einstellen'))
        self.individual_margins.setChecked(len(set(margins_mm)) > 1)
        self.uniform_margin = QDoubleSpinBox()
        self.margin_fields = [QDoubleSpinBox() for _ in range(4)]
        for field, value in zip([self.uniform_margin, *self.margin_fields],
                                [margins_mm[0], *margins_mm]):
            field.setRange(0.0, 2500.0)
            field.setDecimals(1)
            field.setSingleStep(5.0)
            field.setSuffix(' mm')
            field.setValue(value)
            field.valueChanged.connect(self._refresh)
        form.addRow(tr('Druckrand pro Seite:'), self.uniform_margin)
        form.addRow(self.individual_margins)
        for label, field in zip((tr('Links:'), tr('Oben:'), tr('Rechts:'), tr('Unten:')), self.margin_fields):
            form.addRow(label, field)
        self.individual_margins.toggled.connect(self._toggle_margins)
        self.margin_form = form
        self.monochrome = QCheckBox(tr('Farben für Plot auf S/W'))
        self.monochrome.setChecked(monochrome)
        self.monochrome.setToolTip(tr('Nur beim Export: schwarze Linien, Rahmen und Texte; weiße Personenboxen.'))
        form.addRow(self.monochrome)
        self.fixed_strokes_enabled = QCheckBox(tr('Feste Linienstärken und Punktgrößen im Druck (mm)'))
        self.fixed_strokes_enabled.setChecked(fixed_strokes is not None)
        self.fixed_strokes_enabled.setToolTip(tr('Nur beim Export: physische Größen bleiben bei jeder Druckskalierung konstant. MRCA-Hervorhebungen bleiben dicker.'))
        form.addRow(self.fixed_strokes_enabled)
        self.fixed_stroke_fields = {}
        values = fixed_strokes or FixedPrintStrokes()
        for key, label in (('child', 'Kindkante im Druck:'), ('partner', 'Partnerkante im Druck:'),
                           ('box', 'Boxrahmen im Druck:'), ('start', 'Startpersonenrahmen im Druck:'),
                           ('junction', 'Verbindungspunkt-Durchmesser im Druck:')):
            field = QDoubleSpinBox()
            field.setRange(0.01, 5.0 if key == 'junction' else 2.0)
            field.setDecimals(2)
            field.setSingleStep(0.05)
            field.setSuffix(' mm')
            field.setValue(getattr(values, key))
            self.fixed_stroke_fields[key] = field
            field.valueChanged.connect(self._refresh)
            form.addRow(tr(label), field)
        self.fixed_strokes_enabled.toggled.connect(self._toggle_fixed_strokes)
        self.title_enabled = QCheckBox(tr('Titelzeile drucken'))
        self.title_enabled.setChecked(print_title is not None)
        form.addRow(self.title_enabled)
        defaults = print_title or PrintTitle("Titel")
        self.title_text = QLineEdit(print_title.text if print_title else "")
        self.title_text.setPlaceholderText(tr('Eigener Titel'))
        self.title_hint = QLabel(tr('Zeilenumbruch: :: (z. B. Stammbaum::Familie Plaas)'))
        self.title_hint.setStyleSheet('color: #808080;')
        self.title_hint.setWordWrap(True)
        self.title_alignment = QComboBox()
        self.title_alignment.addItem(tr('Zentriert'), 'center')
        self.title_alignment.addItem(tr('Linksbündig'), 'left')
        self.title_alignment.setCurrentIndex(self.title_alignment.findData(defaults.alignment))
        self.title_font = QFontComboBox()
        self.title_font.setCurrentFont(QFont(defaults.family))
        self.title_size = QDoubleSpinBox()
        self.title_size.setRange(1.0, 1000.0)
        self.title_size.setDecimals(1)
        self.title_size.setSuffix(' pt')
        self.title_size.setValue(defaults.font_pt)
        self.title_bold = QCheckBox(tr('Fett'))
        self.title_bold.setChecked(defaults.bold)
        size_row = QWidget()
        size_layout = QHBoxLayout(size_row)
        size_layout.setContentsMargins(0, 0, 0, 0)
        size_layout.addWidget(self.title_size, 1)
        size_layout.addWidget(self.title_bold)
        self.title_x, self.title_y = QDoubleSpinBox(), QDoubleSpinBox()
        for field, value in ((self.title_x, defaults.x_percent), (self.title_y, defaults.y_percent)):
            field.setRange(0, 100)
            field.setDecimals(1)
            field.setSuffix(' %')
            field.setValue(value)
        self.title_x.setToolTip(tr('0 % = links, 50 % = Mitte, 100 % = rechts'))
        self.title_y.setToolTip(tr('0 % = oben, 50 % = Mitte, 100 % = unten'))
        position_row = QWidget()
        position_layout = QHBoxLayout(position_row)
        position_layout.setContentsMargins(0, 0, 0, 0)
        position_layout.addWidget(QLabel('X:'))
        position_layout.addWidget(self.title_x)
        position_layout.addWidget(QLabel('Y:'))
        position_layout.addWidget(self.title_y)
        self.title_position = QLabel()
        self.title_position.setWordWrap(True)
        self.title_rows = (self.title_text, self.title_hint, self.title_alignment, self.title_font, size_row, position_row, self.title_position)
        for label, field in zip(('Titeltext:', '', 'Titelausrichtung:', 'Titelschriftart:', 'Titelschriftgröße:', 'Titelposition:', ''), self.title_rows):
            form.addRow(tr(label), field)
        self.title_enabled.toggled.connect(self._toggle_title)
        for field in (self.title_size, self.title_x, self.title_y):
            field.valueChanged.connect(self._refresh)
        self.title_text.textChanged.connect(self._refresh)
        self.title_alignment.currentIndexChanged.connect(self._refresh)
        self.title_font.currentFontChanged.connect(self._refresh)
        self.title_bold.toggled.connect(self._refresh)
        form_container = QWidget()
        form_container.setLayout(form)
        form_scroll = QScrollArea()
        form_scroll.setWidgetResizable(True)
        form_scroll.setFrameShape(QScrollArea.NoFrame)
        form_scroll.setMinimumHeight(190)
        form_scroll.setWidget(form_container)
        root.addWidget(form_scroll, 1)
        self.title_preview_scene = QGraphicsScene(self)
        self.title_preview = QGraphicsView(self.title_preview_scene)
        self.title_preview.setMinimumHeight(120)
        self.title_preview.setMaximumHeight(155)
        self.title_preview.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing)
        self.title_preview.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.title_preview.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.title_preview.setToolTip(tr('Titelposition in der Druckfläche (schematische Vorschau)'))
        root.addWidget(self.title_preview)
        self.result_label = QLabel()
        self.result_label.setWordWrap(True)
        root.addWidget(self.result_label)
        self.stroke_label = QLabel()
        self.stroke_label.setWordWrap(True)
        root.addWidget(self.stroke_label)
        self.warning_label = QLabel()
        self.warning_label.setWordWrap(True)
        root.addWidget(self.warning_label)
        note = QLabel(tr('Die Ränder liegen innerhalb des Druckformats. Die Zeichnung wird proportional skaliert. Die Schriftgröße bezeichnet den Schriftkegel, nicht die tatsächliche Buchstabenhöhe.'))
        note.setWordWrap(True)
        root.addWidget(note)
        self.fit_format.toggled.connect(self._refresh)
        self.buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        root.addWidget(self.buttons)
        self._show_margin_fields()
        self._show_fixed_stroke_fields()
        self._show_title_fields()
        self._refresh()
        self.resize(650, 740 if self.title_enabled.isChecked() else 480)
        QTimer.singleShot(0, self._fit_title_preview)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, 'title_preview'):
            self._fit_title_preview()

    def _fit_title_preview(self):
        if self.title_enabled.isChecked() and not self.title_preview_scene.sceneRect().isEmpty():
            self.title_preview.fitInView(self.title_preview_scene.sceneRect(), Qt.KeepAspectRatio)

    def target_mm(self):
        return (self.width_mm.value(), self.height_mm.value()) if self.fit_format.isChecked() else None

    def margins_mm(self):
        if self.individual_margins.isChecked():
            return tuple(field.value() for field in self.margin_fields)
        return (self.uniform_margin.value(),) * 4

    def fixed_strokes(self):
        if not self.fixed_strokes_enabled.isChecked():
            return None
        return FixedPrintStrokes(**{key: field.value() for key, field in self.fixed_stroke_fields.items()})

    def print_title(self):
        if not self.title_enabled.isChecked():
            return None
        return PrintTitle(self.title_text.text().strip(), self.title_font.currentFont().family(),
                          self.title_size.value(), self.title_x.value(), self.title_y.value(),
                          self.title_bold.isChecked(), self.title_alignment.currentData())

    def _show_title_fields(self):
        for field in self.title_rows:
            self.margin_form.setRowVisible(field, self.title_enabled.isChecked())
        self.title_preview.setVisible(self.title_enabled.isChecked())

    def _toggle_title(self, *_):
        self._show_title_fields()
        self._refresh()
        if self.title_enabled.isChecked():
            height = min(780, self.screen().availableGeometry().height() - 70)
            self.resize(max(650, self.width()), max(self.height(), height))
        self._fit_title_preview()

    def _update_title_preview(self, page, overlaps):
        scene = self.title_preview_scene
        scene.clear()
        if page.title_geometry is None:
            return
        scene.setSceneRect(0, 0, page.width_pt, page.height_pt)
        scene.addRect(scene.sceneRect(), QPen(Qt.NoPen), QBrush(Qt.white))
        scene.addRect(page.margins_pt[0], page.margins_pt[1],
                      page.usable_width_mm / MM_PER_PT, page.usable_height_mm / MM_PER_PT,
                      QPen(QColor("#aaaaaa"), 0, Qt.DashLine))
        def xy(x, y):
            return (page.margins_pt[0] + page.ink_inset_pt + (x-page.left)*page.scale,
                    page.margins_pt[1] + page.ink_inset_pt + (y-page.top)*page.scale)
        paths = QPainterPath()
        for _, _, a, b, _ in self._title_segments:
            paths.moveTo(*xy(a.x, a.y))
            paths.lineTo(*xy(b.x, b.y))
        scene.addPath(paths, QPen(QColor("#94a0aa"), 0))
        boxes = QPainterPath()
        for _, r in self.geometry.node_rects:
            x, y = xy(r.x, r.y)
            boxes.addRect(x, y, r.width*page.scale, r.height*page.scale)
        scene.addPath(boxes, QPen(QColor("#84929e"), 0), QBrush(QColor("#dce4ea")))
        color = QColor("#b00020" if overlaps else "#000000")
        _add_print_title_items(scene, page.title_geometry, color=color)
        self.title_preview.fitInView(scene.sceneRect(), Qt.KeepAspectRatio)

    def _show_fixed_stroke_fields(self):
        for field in self.fixed_stroke_fields.values():
            self.margin_form.setRowVisible(field, self.fixed_strokes_enabled.isChecked())

    def _toggle_fixed_strokes(self, *_):
        self._show_fixed_stroke_fields()
        self._refresh()
        self.adjustSize()

    def _show_margin_fields(self):
        individual = self.individual_margins.isChecked()
        for field in self.margin_fields:
            self.margin_form.setRowVisible(field, individual)
        self.uniform_margin.setEnabled(not individual)

    def _toggle_margins(self, individual):
        if individual:
            for field in self.margin_fields:
                with QSignalBlocker(field):
                    field.setValue(self.uniform_margin.value())
        self._show_margin_fields()
        self._refresh()

    def _refresh(self, *_):
        enabled = self.fit_format.isChecked()
        self.width_mm.setEnabled(enabled)
        self.height_mm.setEnabled(enabled)
        try:
            title = self.print_title()
            key = (self.target_mm(), self.margins_mm(), self.fixed_strokes())
            if key != self._page_key:
                self._base_page = print_page(self.layout_input, self.geometry, key[0],
                                             margins_mm=key[1], fixed_strokes=key[2])
                self._page_key = key
            page = place_print_title(self._base_page, title) if title else self._base_page
        except ValueError as exc:
            self.result_label.clear()
            self.stroke_label.clear()
            self.title_position.clear()
            self.title_preview_scene.clear()
            self.warning_label.setText(str(exc))
            self.buttons.button(QDialogButtonBox.Ok).setEnabled(False)
            return
        self.buttons.button(QDialogButtonBox.Ok).setEnabled(True)
        self.result_label.setText(_print_page_text(page))
        sizes = print_stroke_sizes(self.layout_input, page)
        self.stroke_label.setText(tr(
            'Effektive Standard-Linienbreiten bei 100 % Druckgröße:\n'
            'Kindkante: {0} mm | Partnerkante: {1} mm\n'
            'Boxrahmen / Startperson (PDF): {2} / {3} mm; (SVG): {4} / {5} mm\n'
            'Verbindungspunkte (Durchmesser): {6} mm',
            *(f'{sizes[key]:.2f}' for key in ('child', 'partner', 'box_pdf', 'start_pdf',
                                            'box_svg', 'start_svg', 'junction'))))
        warnings = []
        self.title_position.clear()
        if page.title_geometry:
            t = page.title_geometry
            self.title_position.setText(tr('Position vom Papierrand: X {0} mm, Y {1} mm',
                                        f'{t.x*MM_PER_PT:.1f}', f'{t.y*MM_PER_PT:.1f}'))
            if self._title_segments is None:
                self._title_segments = visible_route_segments(self.layout_input, self.geometry)
                self._title_points = visible_connection_points(self.layout_input, self.geometry,
                                                                segments=self._title_segments)
            overlaps = title_overlaps_layout(self.layout_input, self.geometry, page,
                                             segments=self._title_segments, points=self._title_points)
            if overlaps:
                warnings.append(tr('Achtung: Titel kann Personenboxen oder Linien verdecken. Position oder Schriftgröße anpassen.'))
            self._update_title_preview(page, overlaps)
        else:
            self.title_preview_scene.clear()
        if page.font_pt < 6.5:
            warnings.append(tr('Hinweis: Schrift unter 6,5 pt; einen Probedruck prüfen.'))
        if min(sizes['child'], sizes['partner']) < 0.15:
            warnings.append(tr('Hinweis: Standard-Kanten unter 0,15 mm; einen Probedruck prüfen.'))
        if sizes['box_pdf'] < 0.10:
            warnings.append(tr('Hinweis: PDF-Boxrahmen unter 0,10 mm.'))
        if sizes['junction'] < 0.5:
            warnings.append(tr('Hinweis: Verbindungspunkte unter 0,50 mm Durchmesser.'))
        if page.fixed_strokes is not None:
            spacing_mm = page.stroke_mm(self.layout_input.options.parallel_line_spacing)
            max_ink = max(sizes['child'], sizes['partner'], sizes['junction'])
            if self.layout_input.options.highlight_mrca_connections:
                max_ink = max(max_ink, 2 * sizes['child'], 2 * sizes['partner'])
            if max_ink >= spacing_mm:
                warnings.append(tr('Hinweis: Drucklinien oder Punkte erreichen den skalierten Linienabstand. Kleinere Druckwerte oder mehr Linienabstand im Layout wählen.'))
        self.warning_label.setText('\n'.join(warnings))


class LayoutPreviewDialog(QDialog):
    """Interactive view and exporters for one already-computed layout."""

    def __init__(self, layout_input, geometry, parent=None, calculation_report="", embedded=False):
        super().__init__(parent, Qt.Widget if embedded else Qt.Dialog)
        if embedded:
            self.setWindowFlags(Qt.Widget)
        self.embedded = embedded
        self.layout_input = layout_input
        self.geometry = geometry
        self.print_margins_mm = DEFAULT_PRINT_MARGINS_MM
        self.print_monochrome = False
        self.print_fixed_strokes = None
        self.print_title = None
        self.print_title_item = None
        natural_page = print_page(layout_input, geometry, margins_mm=self.print_margins_mm)
        default_target = ((5000.0, 1050.0) if natural_page.width_mm >= natural_page.height_mm
                          else (1050.0, 5000.0))
        self.print_target_mm = (default_target if natural_page.width_mm > default_target[0]
                                or natural_page.height_mm > default_target[1] else None)
        self.calculation_report = calculation_report
        self.setWindowTitle(tr('Stammbaum – Layoutvorschau'))
        self.resize(1200, 800)
        root = QVBoxLayout(self)
        if geometry.diagnostics:
            notice = QLabel(tr('Layout-Hinweis: ') + " · ".join(geometry.diagnostics))
            notice.setWordWrap(True)
            root.addWidget(notice)
        self.scene = QGraphicsScene(self)
        self.route_inspector_dialog = None
        self.route_items = []
        self._populate_scene()
        self.debug_dialog = None
        self.view = ZoomGraphicsView(self.scene)
        self.view.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing)
        self.view.setDragMode(QGraphicsView.ScrollHandDrag)
        root.addWidget(self.view, 1)
        actions = QHBoxLayout()
        zoom_out_button = QPushButton("−")
        zoom_out_button.setToolTip(tr('Verkleinern'))
        zoom_out_button.clicked.connect(lambda: self.view.zoom_by(1 / 1.25))
        actions.addWidget(zoom_out_button)
        zoom_in_button = QPushButton("+")
        zoom_in_button.setToolTip(tr('Vergrößern'))
        zoom_in_button.clicked.connect(lambda: self.view.zoom_by(1.25))
        actions.addWidget(zoom_in_button)
        zoom_actual_button = QPushButton("100 %")
        zoom_actual_button.setToolTip(tr('Originalgröße'))
        zoom_actual_button.clicked.connect(self._zoom_actual_size)
        actions.addWidget(zoom_actual_button)
        fit_button = QPushButton(tr('Alles einpassen'))
        fit_button.clicked.connect(self._fit_scene)
        actions.addWidget(fit_button)
        svg_button = QPushButton(tr('SVG speichern…'))
        svg_button.clicked.connect(self._save_svg)
        if not embedded:
            actions.addWidget(svg_button)
        else:
            svg_button.deleteLater()
        pdf_button = QPushButton(tr('PDF speichern…'))
        pdf_button.clicked.connect(self._save_pdf)
        if not embedded:
            print_button = QPushButton(tr('Druckformat.'))
            print_button.clicked.connect(self._edit_print_format)
            actions.addWidget(print_button)
            actions.addWidget(pdf_button)
            actions.addWidget(QLabel(tr('Linie anklicken: Kanten-ID und Route anzeigen')))
        else:
            pdf_button.deleteLater()
        actions.addStretch(1)
        close_button = QPushButton(tr('Schließen'))
        close_button.clicked.connect(self.accept)
        if not embedded:
            actions.addWidget(close_button)
        else:
            close_button.deleteLater()
        root.addLayout(actions)
        if not embedded:
            self.print_summary = QLabel(_print_page_text(print_page(self.layout_input, self.geometry, self.print_target_mm, margins_mm=self.print_margins_mm)))
            self.print_summary.setWordWrap(True)
            root.addWidget(self.print_summary)
        if self.layout_input.options.debug_info:
            QTimer.singleShot(0, self._show_debug_info)
        QTimer.singleShot(0, self._fit_scene)

    def reject(self):
        if not self.embedded:
            super().reject()

    def _show_debug_info(self):
        if self.debug_dialog is not None:
            self.debug_dialog.raise_()
            self.debug_dialog.activateWindow()
            return
        self.debug_dialog = LayoutDebugInfoDialog(
            self._build_debug_report(), self
        )
        self.debug_dialog.show()

    def _build_debug_report(self):
        nodes = {node.xref: node for node in self.layout_input.nodes}
        rects = dict(self.geometry.node_rects)
        segments = getattr(self, "visible_segments", ())
        lines = [
            tr('LAYOUT-DEBUG-INFOPROTOKOLL'),
            "",
        ]
        if self.calculation_report:
            lines.extend((self.calculation_report, "", "=" * 72, ""))
        lines.extend([
            tr('1. Eingabe'),
            f"Engine: {self.layout_input.options.engine}",
            *self._routing_duration_lines(),
            tr('Personenknoten im LayoutInput: {0}', f'{len(self.layout_input.nodes)}'),
            tr('Kanten im LayoutInput: {0}', f'{len(self.layout_input.edges)}'),
            tr('Eingabekanten:'),
        ])
        for edge in self.layout_input.edges:
            lines.append(
                tr('  EDGE {0} | {1} | {2} -> {3} | Familie={4} | Provenienz={5}', f'{edge.edge_id}', f'{edge.relationship_type}', f'{edge.source_xref}', f'{edge.target_xref}', f"{edge.family_xref or '-'}", f"{','.join(edge.provenance) or '-'}")
            )
        lines.extend((
            "",
            tr('2. Platzierung und gezeichnete Personenboxen'),
            tr('Platzierte Boxen (LayoutResult): {0}', f'{len(self.geometry.node_rects)}'),
            tr('Tatsächlich zur Vorschau hinzugefügte Boxen: {0}', f"{getattr(self, 'drawn_box_count', 0)}"),
        ))
        for xref, rect in self.geometry.node_rects:
            node = nodes.get(xref)
            label = (node.label.replace("\n", " / ") if node else xref)
            lines.append(
                tr('  BOX {0} | {1} | x={2}, y={3}, Breite={4}, Höhe={5}', f'{xref}', f'{label}', f'{rect.x:.2f}', f'{rect.y:.2f}', f'{rect.width:.2f}', f'{rect.height:.2f}')
            )
        unplaced = sorted(set(nodes) - set(rects))
        if unplaced:
            lines.append(tr('Nicht platzierte Personen: ') + ", ".join(unplaced))

        lines.extend(("", tr('3. Kanten und berechnete Routen'),
                      tr('Layout-Routen: {0}', f'{len(self.geometry.routes)}')))
        for route in self.geometry.routes:
            points = " -> ".join(f"({point.x:.2f}, {point.y:.2f})"
                                  for point in route.points)
            lines.append(f"  ROUTE {route.edge_id}: {points}")
        lines.extend(("", tr('4. Sichtbare Zeichenoperationen'),
                      tr('Gezeichnete Liniensegmente: {0}', f"{getattr(self, 'drawn_segment_count', 0)}"),
                      tr('Gezeichnete Knoten-/Eingangspunkte: {0}', f"{getattr(self, 'drawn_marker_count', 0)}")))
        partner_segments = partnership_route_segment_keys(
            self.layout_input, self.geometry
        )
        red_partner_segments, teal_partner_segments = mrca_partner_segment_styles(
            self.layout_input, self.geometry
        )
        for segment_index, (color, dashed, first, second, edge_ids) in enumerate(segments, 1):
            segment_key = tuple(sorted((
                (round(first.x, 3), round(first.y, 3)),
                (round(second.x, 3), round(second.y, 3)),
            )))
            highlighted = bool(
                getattr(self, "highlighted_edge_ids", frozenset()).intersection(edge_ids)
            )
            secondary_mrca = bool(
                getattr(self, "secondary_mrca_edge_ids", frozenset()).intersection(edge_ids)
            )
            highlighted = highlighted or segment_key in red_partner_segments
            secondary_mrca = secondary_mrca or segment_key in teal_partner_segments
            rendered_color = (
                tr('MRCA {0}/fett', f'{self.layout_input.options.mrca_edge_color}') if highlighted
                else tr('grün-blau MRCA') if secondary_mrca
                else tr('Partnerfarbe {0}', f'{color}') if segment_key in partner_segments
                else color
            )
            lines.append(
                tr('  SEGMENT #{0} {1},{2} -> {3},{4} | Farbe={5} | gestrichelt={6} | Kanten={7}', f'{segment_index:04d}', f'{first.x:.2f}', f'{first.y:.2f}', f'{second.x:.2f}', f'{second.y:.2f}', f'{rendered_color}', f"{(tr('ja') if dashed else tr('nein'))}", f"{','.join(edge_ids)}")
            )
        lines.extend(("", tr('5. Layout-Hinweise')))
        lines.extend(f"  {message}" for message in self.geometry.diagnostics)
        if not self.geometry.diagnostics:
            lines.append(tr('  Keine Hinweise.'))
        return "\n".join(lines)

    def _routing_duration_lines(self):
        durations = self.geometry.routing_attempt_seconds
        if not durations:
            return []
        return [tr('Routingdauer gesamt (ohne Platzierung): {0} s', f'{sum(durations):.2f}'),
                tr('Routingversuche: {0}', len(durations))] + [
            tr('  Routingversuch {0}: {1} s', index, f'{duration:.2f}')
            for index, duration in enumerate(durations, 1)
        ]

    def _populate_scene(self):
        nodes = {node.xref: node for node in self.layout_input.nodes}
        rects = dict(self.geometry.node_rects)
        segments = visible_route_segments(self.layout_input, self.geometry)
        self.visible_segments = segments
        highlighted_edge_ids = mrca_route_edge_ids(self.layout_input)
        self.highlighted_edge_ids = highlighted_edge_ids
        secondary_mrca_edge_ids = mrca_secondary_route_edge_ids(self.layout_input)
        self.secondary_mrca_edge_ids = secondary_mrca_edge_ids
        partner_segments = partnership_route_segment_keys(
            self.layout_input, self.geometry
        )
        red_partner_segments, teal_partner_segments = mrca_partner_segment_styles(
            self.layout_input, self.geometry
        )
        self.drawn_segment_count = 0
        for color_name, dashed, first, second, edge_ids in segments:
            segment_key = tuple(sorted((
                (round(first.x, 3), round(first.y, 3)),
                (round(second.x, 3), round(second.y, 3)),
            )))
            highlighted = bool(highlighted_edge_ids.intersection(edge_ids))
            secondary_mrca = bool(secondary_mrca_edge_ids.intersection(edge_ids))
            highlighted = highlighted or segment_key in red_partner_segments
            secondary_mrca = secondary_mrca or segment_key in teal_partner_segments
            color = QColor(
                self.layout_input.options.mrca_edge_color if highlighted
                else "#168b8b" if secondary_mrca
                else color_name
            )
            is_partner = segment_key in partner_segments
            base_width = (self.layout_input.options.partner_edge_width if is_partner
                          else self.layout_input.options.child_edge_width)
            pen = QPen(color, max(base_width, 3.4) if highlighted
                       else max(base_width, 2.2) if secondary_mrca
                       else base_width)
            if dashed:
                pen.setStyle(Qt.DashLine)
            path = QPainterPath()
            path.moveTo(first.x + 20, first.y + 20)
            path.lineTo(second.x + 20, second.y + 20)
            item = _InspectableRouteSegment(
                path, pen, len(self.route_items) + 1, color_name, dashed,
                first, second, edge_ids, self._inspect_route_segment,
            )
            self.scene.addItem(item)
            self.route_items.append(item)
            self.drawn_segment_count += 1
        self.drawn_box_count = 0
        for xref, rect in self.geometry.node_rects:
            node = nodes[xref]
            box = self.scene.addRect(
                rect.x + 20, rect.y + 20, rect.width, rect.height,
                QPen(QColor("#1f5a8a" if node.is_start else "#526273"),
                     1.8 if node.is_start else 1.0),
                QBrush(QColor(node_fill_color(self.layout_input, node))),
            )
            box.setData(0, xref)
            box.setToolTip(node.label + '\n' + xref)
            text = self.scene.addSimpleText(node.label or xref, reference_font())
            font_scale = self.layout_input.options.font_size_pt / FONT_REFERENCE_PIXELS
            text.setScale(font_scale)
            text.setBrush(QBrush(QColor("#17212b")))
            bounds = text.boundingRect()
            text.setPos(rect.x + 20 + rect.width / 2 - bounds.center().x() * font_scale,
                        rect.y + 20 + rect.height / 2 - bounds.center().y() * font_scale)
            text.setZValue(1)
            text.setData(0, xref)
            self.drawn_box_count += 1
        # Draw connection/branch dots above node borders and labels.
        self.connection_points = visible_connection_points(
            self.layout_input, self.geometry, segments=segments
        )
        self.drawn_marker_count = len(self.connection_points)
        point_diameter = self.layout_input.options.junction_point_diameter
        for point in self.connection_points:
            marker = self.scene.addEllipse(
                point.x + 20.0 - point_diameter / 2.0,
                point.y + 20.0 - point_diameter / 2.0,
                point_diameter, point_diameter,
                QPen(Qt.NoPen), QBrush(QColor("#000000")),
            )
            marker.setZValue(3)
        nominal_bounds = QRectF(0, 0, self.geometry.canvas_width + 40,
                                self.geometry.canvas_height + 40)
        # Graphviz routes and node labels can extend slightly beyond the
        # nominal canvas. Include their actual painted bounds so the view's
        # scrollbars can always reach the last visible item when zoomed in.
        scene_bounds = nominal_bounds.united(self.scene.itemsBoundingRect())
        self.scene.setSceneRect(scene_bounds.adjusted(-24, -24, 24, 24))
        self.base_scene_rect = self.scene.sceneRect()

    def _inspect_route_segment(self, selected_item):
        selected_ids = set(selected_item.edge_ids)
        for item in self.route_items:
            item.set_inspected(bool(selected_ids.intersection(item.edge_ids)))

        edges = {edge.edge_id: edge for edge in self.layout_input.edges}
        nodes = {node.xref: node for node in self.layout_input.nodes}
        routes = {route.edge_id: route for route in self.geometry.routes}
        rects = dict(self.geometry.node_rects)
        lines = [
            tr('GEKLICKTES ROUTENSEGMENT'),
            f"Segment-ID: #{selected_item.segment_index:04d}",
            f"Segment: ({selected_item.first.x:.2f}, {selected_item.first.y:.2f}) -> "
            f"({selected_item.second.x:.2f}, {selected_item.second.y:.2f})",
            f"Engine: {self.layout_input.options.engine}",
            *self._routing_duration_lines(),
            tr('Geometriequelle: ') + (
                tr('kanonische sichtbare Segmente aus LayoutResult')
                if self.geometry.visible_segments
                else tr('aus Kantenrouten im Renderer rekonstruiert')
            ),
            tr('Zeichenfarbe: {0}; gestrichelt: {1}', f'{selected_item.color_name}', f"{(tr('ja') if selected_item.dashed else tr('nein'))}"),
            "",
            tr('Kanten-IDs auf diesem sichtbaren Segment:'),
        ]
        visible_by_edge = defaultdict(list)
        for index, (_color, _dashed, first, second, edge_ids) in enumerate(
                self.visible_segments, 1):
            for edge_id in edge_ids:
                visible_by_edge[edge_id].append((index, first, second))

        for edge_id in selected_item.edge_ids:
            edge = edges.get(edge_id)
            if edge is None:
                lines.extend((tr('\nKante {0}: nicht mehr im LayoutInput gefunden', f'{edge_id}'),))
                continue
            source = nodes.get(edge.source_xref)
            target = nodes.get(edge.target_xref)
            lines.extend((
                "",
                tr('Kante: {0}', f'{edge.edge_id}'),
                tr('Beziehung: {0}', f'{edge.relationship_type}'),
                tr('Von: {0} [{1}]', f"{(source.label if source else tr('(unbekannt)'))}", f'{edge.source_xref}'),
                tr('Nach: {0} [{1}]', f"{(target.label if target else tr('(unbekannt)'))}", f'{edge.target_xref}'),
                tr('Familie: {0}', f"{edge.family_xref or '—'}"),
                tr('Elternrolle: {0}', f"{edge.parent_role or '—'}"),
                tr('Provenienz: {0}', f"{', '.join(edge.provenance) or '—'}"),
            ))
            for role, xref in ((tr('Quelle'), edge.source_xref),
                               (tr('Ziel'), edge.target_xref)):
                rect = rects.get(xref)
                if rect:
                    lines.append(
                        tr('  Box {0}: x={1}, y={2}, Breite={3}, Höhe={4}', f'{role}', f'{rect.x:.2f}', f'{rect.y:.2f}', f'{rect.width:.2f}', f'{rect.height:.2f}')
                    )
            route = routes.get(edge_id)
            if route and route.points:
                points = " -> ".join(
                    f"({point.x:.2f}, {point.y:.2f})" for point in route.points
                )
                lines.append(tr('Berechnete Kantenroute: {0}', f'{points}'))
            else:
                lines.append(tr('Berechnete Kantenroute: keine edge-spezifischen Punkte'))
            visible_parts = visible_by_edge.get(edge_id, ())
            lines.append(tr('Sichtbare Segmente dieser Kante: {0}', f'{len(visible_parts)}'))
            for segment_index, first, second in visible_parts:
                lines.append(
                    f"  #{segment_index:04d}: ({first.x:.2f}, {first.y:.2f}) -> "
                    f"({second.x:.2f}, {second.y:.2f})"
                )
            related_junctions = [
                junction for junction in self.geometry.family_junctions
                if ((edge.family_xref and junction.family_xref == edge.family_xref)
                    or (edge.source_xref in junction.parent_xrefs
                        and edge.target_xref in junction.child_xrefs))
            ]
            if related_junctions:
                lines.append(tr('Zugehörige Familienknoten:'))
                for junction in related_junctions:
                    children = ", ".join(
                        f"{nodes[child].label} [{child}]" if child in nodes else child
                        for child in junction.child_xrefs
                    ) or "—"
                    lines.append(
                        tr('  Familie={0}; Punkt=({1}, {2}); Kinder={3}; Kinderkanal y={4}; blockiert={5}', f"{junction.family_xref or '—'}", f'{junction.point.x:.2f}', f'{junction.point.y:.2f}', f'{children}', f'{junction.child_lane_y:.2f}', f"{(tr('ja') if junction.child_lane_blocked else tr('nein'))}")
                    )
        if self.geometry.diagnostics:
            lines.extend(("", tr('Layout-Hinweise:'), *self.geometry.diagnostics))

        if self.route_inspector_dialog is None:
            self.route_inspector_dialog = LayoutDebugInfoDialog(
                "\n".join(lines), self, tr('Kanteninspektion – Layoutroute')
            )
        else:
            self.route_inspector_dialog.setWindowTitle(
                tr('Kanteninspektion – Segment #{0}', f'{selected_item.segment_index:04d}')
            )
            self.route_inspector_dialog.report_edit.setPlainText("\n".join(lines))
        self.route_inspector_dialog.show()
        self.route_inspector_dialog.raise_()
        self.route_inspector_dialog.activateWindow()

    def _fit_scene(self):
        self.view.resetTransform()
        self.view.fitInView(self.scene.sceneRect(), Qt.KeepAspectRatio)

    def _zoom_actual_size(self):
        self.view.resetTransform()

    def _save_svg(self):
        path, _ = QFileDialog.getSaveFileName(self, tr('SVG speichern'), tr('Ahnen-Netz.svg'), tr('SVG-Dateien (*.svg)'))
        if not path:
            return
        if not path.lower().endswith(".svg"):
            path += ".svg"
        try:
            write_svg(path, self.layout_input, self.geometry, target_mm=self.print_target_mm,
                      margins_mm=self.print_margins_mm, monochrome=self.print_monochrome,
                      fixed_strokes=self.print_fixed_strokes, print_title=self.print_title)
            QMessageBox.information(self, tr('SVG exportiert'), tr('SVG gespeichert:\n{0}', f'{path}'))
        except Exception as exc:
            QMessageBox.critical(self, tr('SVG-Export fehlgeschlagen'), str(exc))

    def _edit_print_format(self):
        dialog = PrintFormatDialog(self.layout_input, self.geometry, self.print_target_mm, self,
                                   margins_mm=self.print_margins_mm, monochrome=self.print_monochrome,
                      fixed_strokes=self.print_fixed_strokes, print_title=self.print_title)
        if dialog.exec() == QDialog.Accepted:
            self.print_target_mm = dialog.target_mm()
            self.print_margins_mm = dialog.margins_mm()
            self.print_monochrome = dialog.monochrome.isChecked()
            self.print_fixed_strokes = dialog.fixed_strokes()
            self.print_title = dialog.print_title()
            page = print_page(self.layout_input, self.geometry, self.print_target_mm,
                              margins_mm=self.print_margins_mm, fixed_strokes=self.print_fixed_strokes,
                              print_title=self.print_title)
            self.print_summary.setText(_print_page_text(page))
            self._update_print_title_item(page)

    def _update_print_title_item(self, page):
        if self.print_title_item is not None:
            self.scene.removeItem(self.print_title_item)
            self.print_title_item = None
        self.scene.setSceneRect(self.base_scene_rect)
        if page.title_geometry is None:
            return
        item = _add_print_title_items(self.scene, page.title_geometry,
                                      coordinate_scale=1 / page.scale,
                                      offset_x=20 + page.left - (page.margins_pt[0]+page.ink_inset_pt)/page.scale,
                                      offset_y=20 + page.top - (page.margins_pt[1]+page.ink_inset_pt)/page.scale)
        item.setZValue(10)
        self.print_title_item = item
        self.scene.setSceneRect(self.base_scene_rect.united(item.sceneBoundingRect().adjusted(-24,-24,24,24)))

    def _save_pdf(self):
        path, _ = QFileDialog.getSaveFileName(self, tr('PDF speichern'), tr('Ahnen-Netz.pdf'), tr('PDF-Dateien (*.pdf)'))
        if not path:
            return
        if not path.lower().endswith(".pdf"):
            path += ".pdf"
        try:
            write_pdf(path, self.layout_input, self.geometry, target_mm=self.print_target_mm,
                      margins_mm=self.print_margins_mm, monochrome=self.print_monochrome,
                      fixed_strokes=self.print_fixed_strokes, print_title=self.print_title)
            QMessageBox.information(self, tr('PDF exportiert'), tr('PDF gespeichert:\n{0}', f'{path}'))
        except Exception as exc:
            QMessageBox.critical(self, tr('PDF-Export fehlgeschlagen'), str(exc))


class LayoutSpacingDialog(QDialog):
    """Set clearances around person boxes and between parallel route lanes."""

    def __init__(self, options, parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr('Linienabstände'))
        layout = QVBoxLayout(self)
        form = QFormLayout()
        self.object_clearance = QDoubleSpinBox()
        self.object_clearance.setRange(0.0, 200.0)
        self.object_clearance.setDecimals(1)
        self.object_clearance.setSuffix(" pt")
        self.object_clearance.setValue(options.vertical_object_clearance)
        self.object_clearance.setToolTip(
            tr('Freiraum zwischen Personenfeldern und vertikalen/horizontalen Linien.')
        )
        form.addRow(tr('Vertikaler Linienabstand zu Objekten:'), self.object_clearance)
        self.parallel_spacing = QDoubleSpinBox()
        self.parallel_spacing.setRange(0.0, 200.0)
        self.parallel_spacing.setDecimals(1)
        self.parallel_spacing.setSuffix(" pt")
        self.parallel_spacing.setValue(options.parallel_line_spacing)
        self.parallel_spacing.setToolTip(
            tr('Mindestabstand für parallele Linien verschiedener Familien und für deren Knicke und Linienenden. Rechtwinklige Kreuzungen bleiben mit genügend Abstand zu Knicken und Enden möglich.')
        )
        form.addRow(tr('Abstand paralleler Linien:'), self.parallel_spacing)
        self.vertical_gap = QDoubleSpinBox()
        self.vertical_gap.setRange(1.0, 1000.0)
        self.vertical_gap.setDecimals(1)
        self.vertical_gap.setSuffix(" pt")
        self.vertical_gap.setValue(options.vertical_gap)
        self.vertical_gap.setToolTip(
            tr('Gewünschter Basisabstand zwischen Generationen. Der Maximalabstand begrenzt diesen Wert; benötigter Platz für Linienkanäle kommt zusätzlich dazu.')
        )
        form.addRow(tr('Basisabstand zwischen Generationen:'), self.vertical_gap)
        self.minimum_generation_gap = QDoubleSpinBox()
        self.minimum_generation_gap.setRange(0.0, 1000.0)
        self.minimum_generation_gap.setDecimals(1)
        self.minimum_generation_gap.setSuffix(" pt")
        self.minimum_generation_gap.setValue(options.minimum_generation_gap)
        self.minimum_generation_gap.setToolTip(
            tr('Mindestabstand zwischen Generationen, soweit Freiraum für Linien dies zulässt.')
        )
        form.addRow(tr('Minimaler Generationenabstand:'), self.minimum_generation_gap)
        self.maximum_generation_gap = QDoubleSpinBox()
        self.maximum_generation_gap.setRange(0.0, 1000.0)
        self.maximum_generation_gap.setDecimals(1)
        self.maximum_generation_gap.setSuffix(" pt")
        self.maximum_generation_gap.setValue(options.maximum_generation_gap)
        self.maximum_generation_gap.setToolTip(
            tr('Zielobergrenze für den freien Abstand zwischen Generationen. Größerer nötiger Linienfreiraum hat Vorrang.')
        )
        self.minimum_generation_gap.valueChanged.connect(
            self.maximum_generation_gap.setMinimum
        )
        self.maximum_generation_gap.setMinimum(
            max(options.minimum_generation_gap, options.vertical_gap)
        )
        self.vertical_gap.valueChanged.connect(
            self.maximum_generation_gap.setMinimum
        )
        self.maximum_generation_gap.valueChanged.connect(
            self.vertical_gap.setMaximum
        )
        self.maximum_generation_gap.valueChanged.connect(
            self.minimum_generation_gap.setMaximum
        )
        form.addRow(tr('Maximaler Generationenabstand:'), self.maximum_generation_gap)
        layout.addLayout(form)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)


class _ColorButton(QPushButton):
    def __init__(self, color, parent=None):
        super().__init__(parent)
        self.color = color
        self.clicked.connect(self._choose_color)
        self._refresh()

    def _refresh(self):
        self.setText(self.color.upper())
        self.setStyleSheet(
            f"QPushButton {{ background-color: {self.color}; }}"
        )

    def _choose_color(self):
        chosen = QColorDialog.getColor(QColor(self.color), self, tr('Farbe wählen'))
        if chosen.isValid():
            self.color = chosen.name()
            self._refresh()


class GraphicSettingsDialog(QDialog):
    """Edit rendered line styles and person box sizing/fills."""

    COLOR_FIELDS = (
        ("child_edge_color", 'Farbe der Kindkante'),
        ("partner_edge_color", 'Farbe der Partnerkante'),
        ("mrca_edge_color", 'Farbe der MRCA-Hervorhebung'),
        ("start_node_fill", 'Boxfüllung der Startperson'),
        ("mrca_node_fill", 'Boxfüllung der MRCA-Personen'),
        ("female_node_fill", 'Boxfüllung weiblicher Personen (GEDCOM F)'),
        ("male_node_fill", 'Boxfüllung männlicher Personen (GEDCOM M)'),
        ("neutral_node_fill", 'Boxfüllung ohne Geschlechtsangabe'),
    )

    def __init__(self, options, parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr('Grafik und Darstellung'))
        self.resize(500, 380)
        root = QVBoxLayout(self)
        form = QFormLayout()
        self.node_scale = QDoubleSpinBox()
        self.node_scale.setRange(0.5, 3.0)
        self.node_scale.setDecimals(2)
        self.node_scale.setSingleStep(0.1)
        self.node_scale.setSuffix(" ×")
        self.node_scale.setValue(options.node_scale)
        self.node_scale.setToolTip(
            tr('Skaliert Breite und Höhe aller Personenboxen und berücksichtigt die Größe bei der Platzierung.')
        )
        form.addRow(tr('Personenboxgröße:'), self.node_scale)
        self.font_ratio = QDoubleSpinBox()
        self.font_ratio.setRange(0.5, 2.0)
        self.font_ratio.setDecimals(2)
        self.font_ratio.setSingleStep(0.05)
        self.font_ratio.setSuffix(' ×')
        self.font_ratio.setValue(options.font_ratio)
        self.font_ratio.setToolTip(tr('Schrift relativ zur Boxgröße: 1,20 = 20 % größere Schrift. Nur zu kleine Boxen wachsen automatisch.'))
        form.addRow(tr('Schriftfaktor zur Box:'), self.font_ratio)
        self.nominal_font_label = QLabel()
        form.addRow(tr('Schrift vor PDF-Skalierung:'), self.nominal_font_label)

        def update_font_label(*_):
            self.nominal_font_label.setText(f'{9 * self.node_scale.value() * self.font_ratio.value():.2f} pt')

        self.font_ratio.valueChanged.connect(update_font_label)
        self.node_scale.valueChanged.connect(update_font_label)
        update_font_label()
        self.junction_point_diameter = QDoubleSpinBox()
        self.junction_point_diameter.setRange(1.0, 20.0)
        self.junction_point_diameter.setDecimals(1)
        self.junction_point_diameter.setSuffix(" pt")
        self.junction_point_diameter.setValue(options.junction_point_diameter)
        self.junction_point_diameter.setToolTip(
            tr('Größe der schwarzen Kindknoten-, Verzweigungs- und Box-Eingangspunkte.')
        )
        form.addRow(tr('Kindknoten-/Abzweigpunktgröße:'), self.junction_point_diameter)
        self.child_edge_width = QDoubleSpinBox()
        self.child_edge_width.setRange(0.2, 10.0)
        self.child_edge_width.setDecimals(1)
        self.child_edge_width.setSuffix(" pt")
        self.child_edge_width.setValue(options.child_edge_width)
        form.addRow(tr('Dicke der Kindkante:'), self.child_edge_width)
        self.partner_edge_width = QDoubleSpinBox()
        self.partner_edge_width.setRange(0.2, 10.0)
        self.partner_edge_width.setDecimals(1)
        self.partner_edge_width.setSuffix(" pt")
        self.partner_edge_width.setValue(options.partner_edge_width)
        form.addRow(tr('Dicke der Partnerkante:'), self.partner_edge_width)
        self.colors = {}
        for field, label in self.COLOR_FIELDS:
            button = _ColorButton(getattr(options, field), self)
            if field == "mrca_edge_color":
                button.setToolTip(
                    tr('Farbe der hervorgehobenen MRCA-Eltern-Kind-Linien. Partnerverbindungen behalten die separat eingestellte Partnerfarbe.')
                )
            elif field == "mrca_node_fill":
                button.setToolTip(tr('Füllfarbe der ausgewählten gemeinsamen Vorfahren, auch bei einem gemeinsamen Elternpaar. Gilt nicht für alle Personen des Verbindungswegs. Startpersonen behalten ihre eigene Boxfarbe.'))
            self.colors[field] = button
            form.addRow(tr(label) + ":", button)
        root.addLayout(form)
        note = QLabel(
            tr('Farbvorrang: Startperson, danach ausgewählter gemeinsamer Vorfahr (MRCA), danach GEDCOM-Geschlecht. F/M-Farben gelten auch ohne eingetragenen Ehepartner.')
        )
        note.setWordWrap(True)
        root.addWidget(note)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)


class PersonFilterProxy(QSortFilterProxyModel):
    """All nonempty criteria are AND-combined."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.criteria = {"given": "", "surname": "", "year": "", "xref": "", "notes": "", "place": ""}
        self.notes_only = False

    def set_criterion(self, field, value):
        self.criteria[field] = value.strip()
        self.invalidateFilter()

    def filterAcceptsRow(self, source_row, source_parent):
        model = self.sourceModel()
        person = model.person_at(source_row)
        return ((not self.notes_only or bool(model.notes_for(person).strip()))
                and matches_person(person, **self.criteria, note_text=model.notes_for(person),
                                   place_text=model.place_texts.get(person.xref)))

    def lessThan(self, left, right):
        if left.column() not in (PeopleTableModel.BIRTH_COLUMN, PeopleTableModel.INBREEDING_COLUMN):
            return super().lessThan(left, right)
        left_value, right_value = left.data(Qt.UserRole), right.data(Qt.UserRole)
        if left_value is None or right_value is None:
            if self.sortOrder() == Qt.AscendingOrder:
                return left_value is not None
            return right_value is not None
        return left_value < right_value


class CalculationWorkerSignals(QObject):
    completed = Signal(int, object)
    failed = Signal(int, str)


class CalculationWorker(QRunnable):
    """Run regular rules and optional independent MRCA work off the GUI thread."""

    def __init__(self, token, document, rules, sibling_settings,
                 mrca_settings=None,
                 always_show_spouses=False, spouse_settings=None, *,
                 start_connections=False, partner_bridges=False, maximum_route_points=1):
        super().__init__()
        self.token = token
        self.document = document
        self.rules = tuple(rules)
        self.sibling_settings = sibling_settings
        self.mrca_settings = mrca_settings
        self.always_show_spouses = bool(always_show_spouses)
        self.spouse_settings = spouse_settings or SpouseSettings(
            enabled=self.always_show_spouses, include_own=self.always_show_spouses)
        self.start_connections = start_connections
        self.partner_bridges = partner_bridges
        self.maximum_route_points = maximum_route_points
        self.signals = CalculationWorkerSignals()

    def run(self):
        try:
            result = calculate_multiple_start_persons(self.document, list(self.rules))
            sibling_ancestor_depths = {
                rule.person_xref: rule.ancestor_depth
                for rule in self.rules
            }
            siblings = calculate_siblings(
                self.document, result, self.sibling_settings,
                ancestor_depths=sibling_ancestor_depths,
            )
            side_lines = SideLineResult()
            if self.start_connections:
                side_lines = calculate_start_connections(
                    self.document, (rule.person_xref for rule in self.rules),
                    partner_bridges=self.partner_bridges, maximum_route_points=self.maximum_route_points)
            mrca = None
            if self.mrca_settings is not None and len(self.rules) >= 2:
                # Reuse only traversals that are complete, unrestricted ancestor
                # calculations. X/Y and disabled scopes need separate full walks.
                full_traversals = {
                    rule.person_xref: result.start_results[rule.person_xref].traversals["ancestors"]
                    for rule in self.rules
                    if rule.ancestors is True
                    and rule.ancestor_depth is None
                    and "ancestors" in result.start_results[rule.person_xref].traversals
                }
                mrca = calculate_mrca_for_starts(
                    self.document, [rule.person_xref for rule in self.rules],
                    self.mrca_settings, existing_traversals=full_traversals,
                )
            spouse_result = None
            if self.spouse_settings.enabled or self.spouse_settings.include_own:
                visible_people = set(result.people) | siblings.people | side_lines.people
                if mrca is not None:
                    visible_people.update(mrca.people)
                spouse_result = calculate_ancestor_spouses(
                    self.document, result, self.spouse_settings, sibling_ancestor_depths,
                    visible_people=visible_people, siblings=siblings)
            if self.sibling_settings.always_children_from_year is not None:
                extra_visible = {}
                for start, base in result.start_results.items():
                    extra = set(side_lines.per_start_people.get(start, ()))
                    if mrca:
                        extra.update(mrca.per_start_people.get(start, ()))
                    if spouse_result:
                        visible = base.people | siblings.start_results[start].people | extra
                        extra.update(xref for xref, causes in spouse_result.provenance.items()
                                     if causes & visible)
                    extra_visible[start] = extra
                extra_edges = set(side_lines.edges)
                if mrca:
                    extra_edges.update(mrca.edges)
                if spouse_result:
                    extra_edges.update(spouse_result.parent_edges)
                    # Ensure every actually included partner is eligible, even
                    # when the partner result has no per-start provenance.
                    covered = set(result.people) | siblings.people
                    for extra in extra_visible.values():
                        covered.update(extra)
                    remaining = spouse_result.people - covered
                    for extra in extra_visible.values():
                        extra.update(remaining)
                extend_visible_children(self.document, result, siblings, self.sibling_settings,
                                        extra_visible_by_start=extra_visible,
                                        extra_parent_edges=extra_edges)
            calculation_report = _build_calculation_debug_report(
                self.document, self.rules, result, siblings, side_lines, mrca,
                spouse_result, self.sibling_settings, self.mrca_settings,
                self.always_show_spouses, self.spouse_settings,
            )
            self.signals.completed.emit(
                self.token, (result, siblings, side_lines, mrca, spouse_result,
                             calculation_report)
            )
        except Exception as exc:
            self.signals.failed.emit(self.token, str(exc))


def _build_calculation_debug_report(document, rules, calculation, siblings,
                                    side_lines, mrca, spouses, sibling_settings,
                                    mrca_settings, always_show_spouses, spouse_settings=None):
    """Capture the exact inputs that can contribute people to the layout."""
    def name(xref):
        person = document.people.get(xref)
        label = (person.name or "").replace("/", "").strip() if person else ""
        return label or xref

    sources = [
        (tr('Normale Startregeln'), set(calculation.people), len(calculation.edges)),
        (tr('Geschwister'), set(siblings.people),
         len(siblings.parent_edges) + len(siblings.partner_edges)),
        (tr('MRCA-Korridore'), set(mrca.people) if mrca else set(),
         len(mrca.edges) if mrca else 0),
        (tr('Zusätzliche Partner'), set(spouses.people) if spouses else set(),
         len(spouses.partner_edges) + len(spouses.parent_edges) if spouses else 0),
    ]
    if side_lines.start_connections:
        sources.insert(2, (tr('Verbindungen der Startpersonen'), side_lines.people,
                           len(side_lines.edges) + len(side_lines.bridge_families)))
    sibling_search_people = {
        xref
        for item in siblings.start_results.values()
        if item.source_traversal
        for xref in item.source_traversal.person_xrefs
    }
    mrca_search_people = {
        xref
        for traversal in (mrca.source_traversals.values() if mrca else ())
        for xref in traversal.person_xrefs
    }
    union = set()
    lines = [
        tr('BERECHNUNGS- UND LAYOUT-EINGABEPROTOKOLL'),
        "",
        tr('1. Aktive Eingaben und Regeln'),
        tr('Startpersonen: {0}', f'{len(rules)}'),
    ]
    for rule in rules:
        lines.append(
            tr('  {0} | {1} | Vorfahren={2} | Vorfahrentiefe={3} | Nachfahren={4}', f'{rule.person_xref}', f'{name(rule.person_xref)}', f'{rule.ancestors!r}', f"{(-rule.ancestor_depth if rule.ancestor_depth is not None else tr('alle'))}", f'{rule.descendants!r}')
            + tr(' | Nachfahrentiefe={0}', f'+{rule.descendant_depth}' if rule.descendant_depth is not None else tr('alle'))
            + (' | ' + tr('Geschwister nie anzeigen') if rule.hide_siblings else '')
        )
    lines.extend((
        tr('Geschwister: Grenze={0}, davor={1}, danach={2}, eigene Geschwister={3}, nur aktivierte Vorfahren={4}', f'{sibling_settings.generation_boundary!r}', f'{sibling_settings.before_mode}', f'{sibling_settings.after_mode}', f"{(tr('an') if sibling_settings.include_own_siblings else tr('aus'))}", f"{(tr('an') if sibling_settings.only_selected_ancestors else tr('aus'))}"),
        tr('Ehepartner der Geschwisternachfahren: {0}', tr('an') if sibling_settings.include_descendant_partners else tr('aus')),
        tr('Partner eigener Geschwister: {0}', tr('an') if sibling_settings.include_own_siblings
           and sibling_settings.include_own_sibling_partners else tr('aus')),
        tr('Kinder immer darstellen ab: {0}', sibling_settings.always_children_from_year if sibling_settings.always_children_from_year is not None else tr('Nie')),
        (tr('Nachfahren eigener Geschwister: je Startperson gemäß ihrer Nachfahrenregel (Keine/Alle/X/Y).')
         if sibling_settings.include_own_siblings else ''),
        tr('Interner Geschwister-Suchkontext (nicht zur Anzeige): {0} Personen', f'{len(sibling_search_people)}'),
        f"MRCA: {tr('aus') if mrca_settings is None else mrca_settings.mode}",
        tr('Maximales MRCA-Gen.-Limit: {0}', f"{(mrca_settings.maximum_generation if mrca_settings else tr('alle'))}"),
        tr('MRCA aller Startpersonen: {0}', f"{(tr('an') if mrca_settings and mrca_settings.only_common_to_all else tr('aus'))}"),
        tr('Nur unabhängige MRCA-Pfade: {0}', f"{(tr('an') if mrca_settings and mrca_settings.independent_paths else tr('aus'))}"),
        tr('Interner MRCA-Suchkontext (nicht zur Anzeige): {0} Personen', f'{len(mrca_search_people)}'),
        tr('Ehepartner von Vorfahren: {0}', f"{(tr('an') if always_show_spouses else tr('aus'))}"),
        (tr('Eigene Ehepartner={0}, nur aktivierte Vorfahren={1}, Gen.-Limit={2}', f"{(tr('an') if spouse_settings.include_own else tr('aus'))}", f"{(tr('an') if spouse_settings.only_selected_ancestors else tr('aus'))}", f'{spouse_settings.generation_limit}')
         if spouse_settings else ""),
        tr('Partnerregel gilt auch für Geschwisterlinien: {0}',
           tr('an') if spouse_settings and spouse_settings.enabled
           and spouse_settings.include_sibling_lines else tr('aus')),
    ))
    if mrca_settings and mrca_settings.selected_connection:
        pin = mrca_settings.selected_connection
        lines.extend([
            tr('Fest übernommene MRCA-Verbindung: {0}', pin.label),
            tr('Übernommene Vorfahren: {0}', ', '.join(f'{name(pid)} [{pid}]' for pid in pin.ancestors)),
            *(tr('Exakter Pfad ab {0}: {1}', name(start),
                  ' → '.join(f'{name(pid)} [{pid}]' for pid in path))
              for start, path in zip(pin.starts, pin.paths)),
        ])
    if side_lines.start_connections:
        lines.append(tr('Partner als Brücke erlauben: {0}', tr('an') if side_lines.partner_bridges else tr('aus')))
        limit = side_lines.maximum_route_points
        lines.append(tr('Max. Anzahl Routenpunkte zwischen Personen: {0}',
                        limit if limit is not None else tr('Unbegrenzt')))
    lines.extend(('', tr('2. Personen- und Kantenzahlen je Berechnungsschritt')))
    for label, people, edge_count in sources:
        new_people = people - union
        union.update(people)
        lines.append(
            tr('  {0}: {1} Personen, {2} Kanten; davon neu gegenüber vorherigen Schritten: {3}; kumuliert: {4}', f'{label}', f'{len(people)}', f'{edge_count}', f'{len(new_people)}', f'{len(union)}')
        )
    lines.append(tr('Endsumme vor Layout-Kontext: {0} Personen', f'{len(union)}'))

    per_person_sources = defaultdict(list)
    for xref in calculation.people:
        per_person_sources[xref].append(tr('Normale Startregeln'))
    for start_xref, item in siblings.start_results.items():
        for xref in item.people:
            per_person_sources[xref].append(tr('Geschwister ab {0}', f'{name(start_xref)}'))
        for xref, origins in item.provenance.items():
            if any(origin.selection_range == 'own' for origin in origins):
                per_person_sources[xref].append(tr('Eigenes Geschwister (separate Option)'))
            if any(origin.selection_range != 'own' for origin in origins):
                per_person_sources[xref].append(tr('Direkt ausgewähltes Geschwister'))
        for edge in sorted(item.year_child_edges):
            per_person_sources[edge.child_xref].append(tr('Kinder-Jahresregel: {0} ({1})',
                name(edge.parent_xref), item.year_parent_years[edge.parent_xref]))
    for start_xref, people in side_lines.per_start_people.items():
        for xref in people:
            per_person_sources[xref].append(tr(
                'Verbindung ab {0}' if side_lines.start_connections else 'Seitenlinie ab {0}', name(start_xref)))
    if mrca:
        for start_xref, people in mrca.per_start_people.items():
            for xref in people:
                per_person_sources[xref].append(tr('MRCA ab {0}', f'{name(start_xref)}'))
    if spouses:
        for xref in spouses.people:
            causes = sorted(spouses.provenance.get(xref, ()))
            per_person_sources[xref].append(
                tr('Zusatzpartner') + (tr(' von ') + ", ".join(name(item) for item in causes)
                                    if causes else "")
            )

    lines.extend(("", tr('3. Herkunft jeder Person im Layout-Kandidatenbestand')))
    for xref in sorted(per_person_sources, key=lambda item: (name(item).casefold(), item)):
        labels = ", ".join(sorted(set(per_person_sources[xref])))
        lines.append(f"  {xref} | {name(xref)} | {labels}")

    if mrca:
        lines.extend(("", tr('4. MRCA-Auswahl je Startpersonenpaar')))
        for pair_key, pair in sorted(mrca.pairs.items()):
            lines.append(
                tr('  {0} <-> {1}: {2} ausgewählte MRCA(s), {3} Personen im Paar-Korridor, {4} Kanten', f'{name(pair.first_start_xref)}', f'{name(pair.second_start_xref)}', f'{len(pair.connections)}', f'{len(pair.people)}', f'{len(pair.edges)}')
            )
            for connection in pair.connections:
                lines.append(
                    tr('    MRCA {0} | {1} | Abstände {2}/{3}', f'{connection.ancestor_xref}', f'{name(connection.ancestor_xref)}', f'{connection.first_distance}', f'{connection.second_distance}')
                )
        lines.append(
            tr('Gemeinsame Vorfahren aller Startpersonen: ')
            + (", ".join(
                f"{xref} ({name(xref)})"
                for xref in sorted(mrca.common_to_all_ancestor_xrefs)
            ) or tr('keiner'))
        )
    return "\n".join(lines)


@dataclass(frozen=True)
class _RelationshipInfoLine:
    name: str
    relation: str
    caption: str = ''
    muted: bool = False


@dataclass(frozen=True)
class _KinshipGraphLink:
    token: str
    caption: str


@dataclass(frozen=True)
class _KinshipPathSection:
    heading: str | _KinshipGraphLink
    people: tuple[str, ...]
    common_ancestors: bool = False


_KINSHIP_OVERVIEW = (-1, 0)
_KINSHIP_OVERVIEW_PAGE_SIZE = 200


class _StartPersonInfo(QTextBrowser):
    path_separator = "<!--path-separator-->"
    ancestor_separator = "<!--ancestor-separator-->"
    path_rule = ('<table width="100%" cellspacing="0" cellpadding="0"><tr>'
                 '<td height="2" bgcolor="#000000" '
                 'style="font-size:1px; line-height:2px;">&#160;</td></tr></table>')

    def __init__(self):
        super().__init__()
        self._template = ""
        self._rendered_html = None
        self._column_widths = {}
        self._resize_tables = {}
        self._column_drag = None
        self.viewport().setMouseTracking(True)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOn)
        self.setOpenLinks(False)
        self.setOpenExternalLinks(False)
        self._render_timer = QTimer(self)
        self._render_timer.setSingleShot(True)
        self._render_timer.timeout.connect(self._render_info)

    def show_info(self, template):
        self._template = template
        self._render_info()

    def _render_info(self):
        rendered = self._template.replace(self.path_separator, self.path_rule)
        rendered = rendered.replace(self.ancestor_separator, '<hr width="100%">')
        if rendered == self._rendered_html:
            return
        if self.verticalScrollBar().isSliderDown() or self._column_drag is not None:
            self._render_timer.start(100)
            return
        pos = self.verticalScrollBar().value()
        self._rendered_html = rendered
        self.setHtml(rendered)
        self._resize_tables.clear()
        for table in self.document().rootFrame().childFrames():
            if not isinstance(table, QTextTable):
                continue
            fmt = table.format()
            if fmt.border() != 2 or not fmt.headerRowCount() or table.columns() < 2:
                continue
            constraints = fmt.columnWidthConstraints()
            shared = bool(constraints) and all(width.type() == QTextLength.PercentageLength for width in constraints)
            schema = shared, table.columns()
            self._resize_tables.setdefault(schema, []).append(table)
        for schema in self._resize_tables.keys() & self._column_widths.keys():
            self._apply_column_widths(schema)
        self.verticalScrollBar().setValue(pos)

    def _apply_column_widths(self, schema):
        widths = [QTextLength(QTextLength.PercentageLength, width)
                  for width in self._column_widths[schema]]
        for table in self._resize_tables[schema]:
            fmt = table.format()
            fmt.setColumnWidthConstraints(widths)
            table.setFormat(fmt)

    def _column_handle(self, position):
        x = position.x() + self.horizontalScrollBar().value()
        y = position.y() + self.verticalScrollBar().value()
        layout = self.document().documentLayout()
        for schema, tables in self._resize_tables.items():
            for table in tables:
                rect = layout.frameBoundingRect(table)
                if not rect.contains(x, y):
                    continue
                fmt = table.format()
                row = fmt.headerRowCount() - 1
                headers = [layout.blockBoundingRect(table.cellAt(row, column).firstCursorPosition().block())
                           for column in range(table.columns())]
                if not headers[0].top() - fmt.cellPadding() <= y <= max(block.bottom() for block in headers):
                    continue
                borders = [block.left() - fmt.cellPadding() - 0.5 for block in headers]
                borders.append(borders[0] + rect.width())
                for column, border in enumerate(borders[1:-1]):
                    if abs(x - border) <= 4:
                        widths = [100 * (right - left) / rect.width()
                                  for left, right in zip(borders, borders[1:])]
                        return schema, column, rect.width(), widths
        return None

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton and (handle := self._column_handle(event.position())):
            self._column_drag = event.position().x(), *handle
            self.viewport().setCursor(Qt.SplitHCursor)
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._column_drag is not None:
            origin, schema, column, width, original = self._column_drag
            delta = (event.position().x() - origin) / width * 100
            minimum = min(40 / width * 100, original[column], original[column + 1])
            delta = max(minimum - original[column], min(delta, original[column + 1] - minimum))
            widths = original.copy()
            widths[column] += delta
            widths[column + 1] -= delta
            self._column_widths[schema] = widths
            self._apply_column_widths(schema)
            event.accept()
            return
        if self.viewport().cursor().shape() == Qt.SplitHCursor:
            self.viewport().unsetCursor()
        super().mouseMoveEvent(event)
        if self._column_handle(event.position()):
            self.viewport().setCursor(Qt.SplitHCursor)

    def mouseReleaseEvent(self, event):
        if self._column_drag is not None and event.button() == Qt.LeftButton:
            self._column_drag = None
            self.viewport().unsetCursor()
            event.accept()
            return
        super().mouseReleaseEvent(event)


class _SearchPanel(QGroupBox):
    """Title-bar controls keep the filters, results and person actions together."""

    def __init__(self, relationship=False):
        super().__init__(tr('Markierte Startperson – Beziehungen') if relationship else tr('Personensuche'))
        self._relationship_panel = relationship
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        self.content = QWidget()
        self.content_scroll = QScrollArea()
        self.content_scroll.setWidgetResizable(True)
        self.content_scroll.setFrameShape(QScrollArea.NoFrame)
        self.content_scroll.setWidget(self.content)
        layout.addWidget(self.content_scroll)
        self.collapse_button = QToolButton(self)
        self.collapse_button.setCheckable(True)
        self.collapse_button.setAutoRaise(False)
        self.collapse_button.setFocusPolicy(Qt.StrongFocus)
        self.collapse_button.setFixedSize(28, 24)
        self.collapse_button.setStyleSheet("""
            QToolButton {
                background-color: #c4ccd7;
                border: 1px solid #64748b;
                border-radius: 3px;
            }
            QToolButton:hover { background-color: #aebccd; }
            QToolButton:checked { background-color: #b1bfd0; }
            QToolButton:pressed { background-color: #94a7bd; }
            QToolButton:focus { border: 2px solid #2563eb; }
        """)
        self.maximize_button = QToolButton(self)
        self.maximize_button.setCheckable(True)
        self.maximize_button.setAutoRaise(False)
        self.maximize_button.setFocusPolicy(Qt.StrongFocus)
        self.maximize_button.setFixedSize(28, 24)
        self.maximize_button.setStyleSheet(self.collapse_button.styleSheet())
        self.retranslate_toggle()
        if relationship:
            self.collapse_button.hide()

    def retranslate_toggle(self):
        collapsed = self.collapse_button.isChecked()
        caption = (tr('Suchbereich wieder aufklappen') if collapsed else
                   tr('Suchbereich einschließlich Suchergebnisse einklappen'))
        self.collapse_button.setToolTip(caption)
        self.collapse_button.setAccessibleName(caption)
        icon = QStyle.SP_TitleBarNormalButton if collapsed else QStyle.SP_TitleBarMinButton
        self.collapse_button.setIcon(self.style().standardIcon(icon))
        maximized = self.maximize_button.isChecked()
        caption = (tr('Vorherige Größe der Personensuche wiederherstellen') if maximized else
                   tr('Personensuche und Trefferliste auf die ganze Höhe des linken Bereichs vergrößern'))
        if self._relationship_panel:
            caption = (tr('Vorherige Größe der Beziehungsansicht wiederherstellen') if maximized else
                       tr('Beziehungsansicht auf die ganze Höhe des linken Bereichs vergrößern'))
        self.maximize_button.setToolTip(caption)
        self.maximize_button.setAccessibleName(caption)
        icon = QStyle.SP_TitleBarNormalButton if maximized else QStyle.SP_TitleBarMaxButton
        self.maximize_button.setIcon(self.style().standardIcon(icon))

    def _toggle_button_top(self):
        option = QStyleOptionGroupBox()
        self.initStyleOption(option)
        frame_rect = self.style().subControlRect(QStyle.CC_GroupBox, option,
                                                QStyle.SC_GroupBoxFrame, self)
        return max(0, frame_rect.top() + 3)

    def collapsed_height(self):
        return self._toggle_button_top() + self.collapse_button.height() + 6

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.collapse_button.move(self.width() - self.collapse_button.width() - 40,
                                  self._toggle_button_top())
        self.maximize_button.move(self.width() - self.maximize_button.width() - 8,
                                 self._toggle_button_top())
        self.collapse_button.raise_()
        self.maximize_button.raise_()


_DEFAULT_GUI_LAYOUT_OPTIONS = LayoutOptions(
    engine="family_grid_fast", indexed_routing=True,
    adjacent_extra_partners=True, debug_info=True,
)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        set_language('de')
        places = self._last_project_settings().value(
            'pedigree_decimal_places', DEFAULT_PEDIGREE_DECIMAL_PLACES, int)
        set_pedigree_decimal_places(
            places if places in PEDIGREE_DECIMAL_PLACES else DEFAULT_PEDIGREE_DECIMAL_PLACES)
        self.setWindowTitle(tr('Ahnen-Netz-Betrachter'))
        self.resize(1400, 820)
        self.doc = None
        self.current_path = None
        self.project_manager = None
        self._project_dirty = False
        self.selected_ids = []
        self.start_rules = {}
        self.sibling_settings = SiblingSettings()
        self.mrca_enabled = False
        self.mrca_mode = "all"
        self.mrca_show_connections = False
        self.mrca_only_common_to_all = False
        self.mrca_independent_paths = False
        self.mrca_maximum_generation = "all"
        self.mrca_selected_connection = None
        self._mrca_before_adoption = None
        self._mrca_adoption_notice = ''
        self._kinship_adoption_choice = None
        self.help_dialog = None
        self.legal_dialog = None
        self.kinship_generation_offset = 0
        self._kinship_navigation_positions = {}
        self._kinship_navigation_keys = ()
        self._kinship_active_key = (0, 0)
        self._kinship_scope = None
        self._kinship_index = None
        self._kinship_coefficients_cache = None
        self._kinship_catalog_cache = {}
        self._kinship_catalog_modes = {}
        self._kinship_display_cache = {}
        self._kinship_catalog_errors = {}
        self._kinship_catalog_pending = set()
        self._kinship_catalog_queue = []
        self._kinship_catalog_task = None
        self._kinship_catalog_tasks = set()
        self._kinship_catalog_epoch = 0
        self._kinship_search_keys = ()
        self._kinship_overview_page = 0
        self._kinship_overview_links = {}
        self._kinship_graph_links = {}
        self._kinship_graph_cache = OrderedDict()
        self._kinship_graph_states = {}
        self._kinship_graph_key = None
        self._kinship_graph_viewer = None
        self._kinship_inbreeding = InbreedingDisplay(self)
        self._search_inbreeding_task = None
        self._search_inbreeding_tasks = set()
        self.always_show_spouses = False
        self.spouse_settings = SpouseSettings()
        self.layout_line_groups = []
        self.layout_options = _DEFAULT_GUI_LAYOUT_OPTIONS
        self._calculation_token = 0
        self._calculation_in_progress = False
        self._calculation_workers = {}
        self.calculation_debug_dialog = None
        self._thread_pool = QThreadPool.globalInstance()
        self.model = PeopleTableModel()
        self.proxy = PersonFilterProxy(self)
        self.proxy.setSourceModel(self.model)
        self._build_ui()
        self._build_menu()
        self._ui_translations = self._capture_ui_translations()
        preferred_language = self._last_project_settings().value('language', 'de', str)
        self._set_language(preferred_language if preferred_language in ('de', 'en') else 'de', persist=False)
        self._autosave_timer = QTimer(self)
        self._autosave_timer.setInterval(10 * 60 * 1000)
        self._autosave_timer.timeout.connect(self._autosave_project_state)
        self._autosave_timer.start()
        self._update_search_count()
        self._update_enabled()

    def _build_menu(self):
        file_menu = self.menuBar().addMenu(tr('&Datei'))
        layout_menu = self.menuBar().addMenu("&Layout")
        layout_menu.setToolTipsVisible(True)
        graphic_menu = self.menuBar().addMenu(tr('&Grafik'))
        help_menu = self.menuBar().addMenu(tr('&Hilfe'))
        self.help_actions = {}
        for variant in ("Easy", "Complex"):
            action = QAction(tr('{0} – Dokumentation', f'{variant}'), self)
            action.triggered.connect(lambda _checked=False, v=variant: self.open_help(v))
            if variant == "Easy":
                action.setShortcut("F1")
            help_menu.addAction(action)
            self.help_actions[variant] = action
        self.legal_action = QAction(tr('Impressum und Lizenzen…'), self)
        self.legal_action.triggered.connect(self.open_legal_information)
        help_menu.addAction(self.legal_action)
        help_menu.addSeparator()
        language_menu = help_menu.addMenu('Sprache / Language')
        self.language_group = QActionGroup(self)
        self.language_group.setExclusive(True)
        self.language_actions = {}
        for code, label in (('de', 'Deutsch / German'), ('en', 'Englisch / English')):
            action = QAction(label, self)
            action.setCheckable(True)
            action.setData(code)
            self.language_group.addAction(action)
            language_menu.addAction(action)
            self.language_actions[code] = action
        self.language_actions['de'].setChecked(True)
        self.language_group.triggered.connect(lambda action: self._set_language(action.data()))
        self.fast_layout_action = QAction(tr('Schnellversuch'), self)
        self.fast_layout_action.setCheckable(True)
        self.fast_layout_action.setChecked(self.layout_options.engine == "family_grid_fast")
        self.fast_layout_action.setToolTip(
            tr('Begrenzt zuerst die Routensuche. Wenn dabei keine vollständig regelkonforme Darstellung bestätigt werden kann, wird dieselbe Eingabe mit der stabilen Familienknoten-Engine berechnet. Die Personen- und Regelberechnung bleibt unverändert.')
        )
        self.fast_layout_action.toggled.connect(self._fast_layout_changed)
        layout_menu.addAction(self.fast_layout_action)
        self.indexed_routing_action = QAction(tr('Kollisionsprüfung beschleunigen'), self)
        self.indexed_routing_action.setCheckable(True)
        self.indexed_routing_action.setChecked(self.layout_options.indexed_routing)
        self.indexed_routing_action.setToolTip(tr(
            'Prüft bei jedem Linienabschnitt nur mögliche Hindernisse in seiner Nähe. Abstände und Kollisionsregeln gelten weiterhin.'
        ))
        self.indexed_routing_action.toggled.connect(self._indexed_routing_changed)
        layout_menu.addAction(self.indexed_routing_action)
        self.adjacent_partners_action = QAction(tr('Zusatzpartner möglichst direkt daneben platzieren'), self)
        self.adjacent_partners_action.setCheckable(True)
        self.adjacent_partners_action.setChecked(self.layout_options.adjacent_extra_partners)
        self.adjacent_partners_action.setToolTip(
            tr('Rückt zusätzlich eingeblendete Partner ohne weitere sichtbare Verbindungen auf einen freien Platz neben ihrem Partner.')
        )
        self.adjacent_partners_action.toggled.connect(self._adjacent_partners_changed)
        layout_menu.addAction(self.adjacent_partners_action)
        self.debug_info_action = QAction(tr('Debuginfo / Operationsprotokoll'), self)
        self.debug_info_action.setCheckable(True)
        self.debug_info_action.setChecked(self.layout_options.debug_info)
        self.debug_info_action.setToolTip(
            tr('Öffnet nach Berechnung ein separates Protokoll der beteiligten Personenquellen und ergänzt dieses in der Layoutvorschau um Boxen, Kanten und Routen.')
        )
        self.debug_info_action.toggled.connect(self._debug_info_changed)
        layout_menu.addAction(self.debug_info_action)
        precision_menu = layout_menu.addMenu(tr('F/DNA runden'))
        precision_menu.setToolTipsVisible(True)
        self.pedigree_precision_group = QActionGroup(self)
        for places in PEDIGREE_DECIMAL_PLACES:
            action = QAction(str(places), self)
            action.setCheckable(True)
            action.setChecked(places == pedigree_decimal_places())
            action.setData(places)
            action.setToolTip(tr('Maximale Nachkommastellen für F und DNA-Gleichheit in allen Ansichten.'))
            self.pedigree_precision_group.addAction(action)
            precision_menu.addAction(action)
        self.pedigree_precision_group.triggered.connect(
            lambda action: self._change_pedigree_precision(action.data()))
        spacing_action = QAction(tr('Abstände…'), self)
        spacing_action.triggered.connect(self.edit_layout_spacing)
        graphic_menu.addAction(spacing_action)
        graphic_settings_action = QAction(tr('Darstellung…'), self)
        graphic_settings_action.triggered.connect(self.edit_graphic_settings)
        graphic_menu.addAction(graphic_settings_action)

        new_project_action = QAction(tr('Neues Projekt aus GEDCOM…'), self)
        new_project_action.setShortcut("Ctrl+N")
        new_project_action.triggered.connect(self.create_project_from_gedcom)
        file_menu.addAction(new_project_action)

        open_project_action = QAction(tr('Projekt öffnen…'), self)
        open_project_action.setShortcut("Ctrl+Shift+O")
        open_project_action.triggered.connect(self.open_project)
        file_menu.addAction(open_project_action)

        file_menu.addSeparator()
        self.open_last_project_action = QAction(tr('Letztes Projekt laden'), self)
        self.open_last_project_action.triggered.connect(self.open_last_project)
        file_menu.addAction(self.open_last_project_action)
        self._update_last_project_action()

        self.save_project_action = QAction(tr('Projekt speichern'), self)
        self.save_project_action.setShortcut("Ctrl+S")
        self.save_project_action.triggered.connect(self.save_project)
        self.save_project_action.setEnabled(False)
        file_menu.addAction(self.save_project_action)

        self.backup_project_action = QAction(tr('Projekt jetzt sichern…'), self)
        self.backup_project_action.triggered.connect(self.backup_project)
        self.backup_project_action.setEnabled(False)
        file_menu.addAction(self.backup_project_action)

        self.backup_dir_action = QAction(tr('Sicherungsordner festlegen…'), self)
        self.backup_dir_action.triggered.connect(self.choose_backup_directory)
        self.backup_dir_action.setEnabled(False)
        file_menu.addAction(self.backup_dir_action)

        self.source_check_action = QAction(tr('GEDCOM-Quelle prüfen / aktualisieren…'), self)
        self.source_check_action.triggered.connect(self.check_or_update_source)
        self.source_check_action.setEnabled(False)
        file_menu.addAction(self.source_check_action)

        restore_backup_action = QAction(tr('Projektsicherung wiederherstellen…'), self)
        restore_backup_action.triggered.connect(self.restore_project_backup)
        file_menu.addAction(restore_backup_action)

        file_menu.addSeparator()
        open_action = QAction(tr('GEDCOM direkt öffnen…'), self)
        open_action.setShortcut("Ctrl+O")
        open_action.triggered.connect(self.open_gedcom)
        file_menu.addAction(open_action)
        file_menu.addSeparator()
        quit_action = QAction(tr('Beenden'), self)
        quit_action.triggered.connect(self.close)
        file_menu.addAction(quit_action)

    def _capture_ui_translations(self):
        """Record only source-owned static text, before any GEDCOM values appear."""
        bindings = []
        group_search_owned = set(self.person_group_panel.findChildren(QObject)) | {self.person_group_panel}
        dynamic = {self.file_label, self.summary_label, self.search_count,
                   self.kinship_generation_label, self.kinship_connection_counter,
                   self.kinship_search_button, self.kinship_graph_title,
                   self.mrca_adoption_label}
        for obj in [self, *self.findChildren(QObject)]:
            if obj in group_search_owned:
                continue
            for getter, setter in (('text', 'setText'), ('title', 'setTitle'),
                                   ('windowTitle', 'setWindowTitle'), ('toolTip', 'setToolTip'),
                                   ('placeholderText', 'setPlaceholderText')):
                if obj in dynamic and getter == 'text':
                    continue
                if callable(getattr(obj, getter, None)) and callable(getattr(obj, setter, None)):
                    source = source_text(getattr(obj, getter)())
                    if source is not None:
                        bindings.append((obj, setter, source, None))
            if isinstance(obj, QComboBox) and obj is not self.kinship_compare_combo:
                for index in range(obj.count()):
                    source = source_text(obj.itemText(index))
                    if source is not None:
                        bindings.append((obj, 'setItemText', source, index))
        return bindings

    def _set_language(self, code, persist=True):
        set_language(code)
        app = QApplication.instance()
        # Native Windows file-dialog captions follow Windows' language instead.
        # Qt dialogs follow the application's selected language consistently.
        app.setAttribute(Qt.ApplicationAttribute.AA_DontUseNativeDialogs, True)
        if getattr(self, '_qt_translator', None) is not None:
            app.removeTranslator(self._qt_translator)
        self._qt_translator = QTranslator(self)
        translations = QLibraryInfo.path(QLibraryInfo.TranslationsPath)
        if self._qt_translator.load('qtbase_' + code, translations):
            app.installTranslator(self._qt_translator)
        app.setApplicationName(tr('Ahnen-Netz-Betrachter'))
        for action_code, action in self.language_actions.items():
            action.setChecked(action_code == code)
        for variant, action in self.help_actions.items():
            action.setText(tr('{0} – Dokumentation', variant))
        # Block text-change signals: translating captions must not alter rules.
        for obj, setter, source, index in self._ui_translations:
            blocker = QSignalBlocker(obj)
            args = (tr(source),) if index is None else (index, tr(source))
            getattr(obj, setter)(*args)
            del blocker
        self.search_panel.retranslate_toggle()
        self.relationship_group.retranslate_toggle()
        self.selected_list.retranslate()
        self.search_inbreeding_button.setAccessibleName(tr('Inz.-coeff. berechnen für alle'))
        if self.doc is None:
            self.file_label.setText(tr('Keine GEDCOM-Datei geladen'))
            self.summary_label.setText(tr('Lade eine GEDCOM-Datei, um die Personen anzuzeigen.'))
        else:
            self.file_label.setText(str(self.current_path) if self.current_path else tr('Projektquelle'))
            self._update_import_summary()
        self.model.headerDataChanged.emit(Qt.Horizontal, 0, len(self.model.HEADERS) - 1)
        self.model.refresh_note_texts()
        if self.model.rowCount():
            self.model.dataChanged.emit(self.model.index(0, 7), self.model.index(self.model.rowCount() - 1, 7))
            self.model.refresh_inbreeding_text()
        self._kinship_index = None
        self._refresh_start_person_info()
        self.ancestry_panel.retranslate()
        self.relative_search_panel.retranslate()
        self.search_tabs.setTabText(0, tr('Einzelpersonen'))
        self.search_tabs.setTabText(1, tr('Gruppensuche'))
        self.search_tabs.setTabToolTip(0, tr('Sucht einzelne Personen mit den kombinierten Namens-, Jahres- und Notizfiltern.'))
        self.search_tabs.setTabToolTip(1, tr('Sucht Personengruppen nach Geburtszeitraum und Verwandtschaft im gesamten GEDCOM, unabhängig von Startpersonen und Namensfiltern.'))
        self.person_group_panel.retranslate()
        self._update_search_count()
        self._update_project_actions()
        if self.help_dialog is not None:
            self.help_dialog.setWindowTitle(tr('Hilfe – Ahnen-Netz-Betrachter'))
            self._refresh_help_documents()
            for button in self.help_dialog.findChildren(QDialogButtonBox):
                button.button(QDialogButtonBox.Close).setText(tr('Schließen'))
        if self.legal_dialog is not None:
            self.legal_dialog.refresh()
        for dialog in self.findChildren(LayoutDebugInfoDialog):
            dialog.retranslate()
        if self._calculation_in_progress:
            status = 'Berechnung läuft im Hintergrund …'
        elif self._search_inbreeding_task is not None:
            status = 'Inzuchtkoeffizienten werden berechnet …'
        else:
            status = 'Bereit'
        self.statusBar().showMessage(tr(status))
        if persist:
            settings = self._last_project_settings()
            settings.setValue('language', code)
            settings.sync()

    def _change_pedigree_precision(self, places):
        if places == pedigree_decimal_places():
            return
        set_pedigree_decimal_places(places)
        settings = self._last_project_settings()
        settings.setValue('pedigree_decimal_places', places)
        settings.sync()
        self.model.refresh_inbreeding_text()
        self._refresh_kinship_inbreeding()
        if self.kinship_content_stack.currentIndex() != 0:
            self._render_start_person_info()
        self.relative_search_panel.refresh_coefficient_display()
        self.ancestry_panel.refresh_coefficient_display()

    def _refresh_help_documents(self):
        documents = (EASY_EN, COMPLEX_EN) if language() == 'en' else (EASY, COMPLEX)
        for index, content in enumerate(documents):
            browser = self.help_tabs.widget(index)
            position = browser.verticalScrollBar().value()
            browser.setHtml(content)
            browser.verticalScrollBar().setValue(position)

    def open_help(self, variant="Easy"):
        if self.help_dialog is None:
            self.help_dialog = QDialog(self)
            self.help_dialog.setObjectName('helpDialog')
            self.help_dialog.setWindowTitle(tr('Hilfe – Ahnen-Netz-Betrachter'))
            self.help_dialog.resize(1000, 760)
            layout = QVBoxLayout(self.help_dialog)
            self.help_tabs = QTabWidget()
            for title, content in (("Easy", EASY), ("Complex", COMPLEX)):
                browser = QTextBrowser()
                browser.setHtml(content)
                self.help_tabs.addTab(browser, title)
            layout.addWidget(self.help_tabs)
            buttons = QDialogButtonBox(QDialogButtonBox.Close)
            buttons.button(QDialogButtonBox.Close).setText(tr('Schließen'))
            buttons.rejected.connect(self.help_dialog.close)
            layout.addWidget(buttons)
        self._refresh_help_documents()
        self.help_tabs.setCurrentIndex(1 if variant == "Complex" else 0)
        self.help_dialog.show()
        self.help_dialog.raise_()
        self.help_dialog.activateWindow()

    def open_legal_information(self, *_):
        if self.legal_dialog is None:
            self.legal_dialog = LegalInformationDialog(self)
        self.legal_dialog.refresh()
        self.legal_dialog.show()
        self.legal_dialog.raise_()
        self.legal_dialog.activateWindow()

    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        top = QHBoxLayout()
        self.file_label = QLabel(tr('Keine GEDCOM-Datei geladen'))
        self.file_label.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.file_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.open_button = QPushButton(tr('GEDCOM-Datei öffnen…'))
        self.open_button.clicked.connect(self.open_gedcom)
        top.addWidget(self.file_label, 1)
        top.addWidget(self.open_button)
        root.addLayout(top)
        self.summary_label = QLabel(tr('Lade eine GEDCOM-Datei, um die Personen anzuzeigen.'))
        self.summary_label.setWordWrap(False)
        self.summary_label.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        root.addWidget(self.summary_label)
        splitter = QSplitter(Qt.Horizontal)
        self.workspace_splitter = splitter
        splitter.setHandleWidth(10)
        splitter.setChildrenCollapsible(False)
        root.addWidget(splitter, 1)
        left = QSplitter(Qt.Vertical)
        self.search_relationship_splitter = left
        left.setChildrenCollapsible(False)
        left.setHandleWidth(8)
        search_panel = _SearchPanel()
        self.search_panel = search_panel
        search_panel.collapse_button.toggled.connect(self._toggle_search_panel)
        search_panel.maximize_button.toggled.connect(self._maximize_search_panel)
        left.addWidget(search_panel)
        search_layout = QVBoxLayout(search_panel.content)
        search_layout.setContentsMargins(0, 0, 0, 0)
        self.search_tabs = QTabWidget()
        search_layout.addWidget(self.search_tabs)
        individual_search = QWidget()
        self.search_tabs.addTab(individual_search, tr('Einzelpersonen'))
        left_layout = QVBoxLayout(individual_search)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.addWidget(QLabel(tr('Personen im GEDCOM')))
        filters = QWidget()
        filters.setToolTip(tr('Trenne Suchalternativen mit OR, etwa Westermann OR Haumann. % steht für null oder mehr Zeichen, auch Leerzeichen und Bindestriche. Ausgefüllte Suchfelder müssen gemeinsam zutreffen.'))
        filter_layout = QFormLayout(filters)
        filter_layout.setRowWrapPolicy(QFormLayout.WrapLongRows)
        filter_layout.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        explanation = QLabel(tr('OR trennt Alternativen im selben Feld. % ersetzt beliebig viele Zeichen. Ausgefüllte Felder werden UND-verknüpft.'))
        explanation.setWordWrap(True)
        explanation.setMinimumWidth(0)
        filter_layout.addRow(explanation)
        self.search_fields = {}
        for field, label, placeholder in (
            ("given", tr('Vorname'), tr('z. B. Joh')),
            ("surname", tr('Nachname'), tr('z. B. Plaas')),
            ("year", tr('Geburtsjahr'), tr('z. B. 19 für 1900–1999')),
            ("xref", "GEDCOM-ID", tr('z. B. I123')),
            ("notes", tr('Notizen'), tr('Text in Notizen suchen')),
            ("place", tr('Ort'), tr('Geburts-, Tauf-, Sterbeort …')),
        ):
            edit = QLineEdit()
            edit.setMinimumWidth(50)
            edit.setPlaceholderText(placeholder)
            if field == 'notes':
                edit.setToolTip(tr('Sucht einen Textteil in den Notizen der Person, einschließlich verknüpfter GEDCOM-Notizen. Groß-/Kleinschreibung wird ignoriert.'))
            elif field == 'place':
                edit.setToolTip(tr('Sucht einen Textteil in Geburts-, Sterbe- und weiteren persönlichen Ereignisorten, etwa Taufe, Bestattung oder Wohnort. Groß-/Kleinschreibung wird ignoriert.'))
            edit.textChanged.connect(lambda value, key=field: self._change_filter(key, value))
            filter_layout.addRow(label + ":", edit)
            self.search_fields[field] = edit
        self.search_count = QLabel(tr('0 Treffer'))
        self.notes_only_checkbox = QCheckBox(tr('Nur Personen mit Notiz'))
        self.notes_only_checkbox.toggled.connect(self._notes_filter_changed)
        notes_row = QHBoxLayout()
        notes_row.addWidget(self.notes_only_checkbox)
        self.search_inbreeding_button = QToolButton()
        self.search_inbreeding_button.setText('F')
        self.search_inbreeding_button.setFixedSize(26, 26)
        self.search_inbreeding_button.setFocusPolicy(Qt.StrongFocus)
        self.search_inbreeding_button.setAccessibleName(tr('Inz.-coeff. berechnen für alle'))
        self.search_inbreeding_button.setToolTip(tr(
            'Inz.-coeff. berechnen für alle\nBerechnet den Inzuchtkoeffizienten für alle Personen der geladenen GEDCOM-Datei. Die aktuelle Suche filtert nur die angezeigten Zeilen.'))
        self.search_inbreeding_button.clicked.connect(self._calculate_search_inbreeding)
        notes_row.addWidget(self.search_inbreeding_button)
        notes_row.addStretch(1)
        filter_layout.addRow(notes_row)
        filter_layout.addRow(tr('Treffer:'), self.search_count)
        reset_button = QPushButton(tr('Suchfelder zurücksetzen'))
        reset_button.clicked.connect(self._reset_filters)
        filter_layout.addRow(reset_button)
        left_layout.addWidget(filters)
        self.table = _PeopleTable()
        self.table.setModel(self.proxy)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setSortingEnabled(True)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive)
        self.table.horizontalHeader().setStretchLastSection(False)
        for column, width in enumerate((155, 220, 85, 110, 180, 110, 75)):
            self.table.setColumnWidth(column, width)
        self.table.setColumnWidth(7, 300)
        coefficient_column = self.model.INBREEDING_COLUMN
        self.table.setColumnWidth(coefficient_column, 140)
        self.table.setColumnHidden(coefficient_column, True)
        self.table.setWordWrap(True)
        self.table.doubleClicked.connect(self.open_current_person_details)
        self.table.selectionModel().selectionChanged.connect(lambda *_: self._update_enabled())
        left_layout.addWidget(self.table, 1)
        self.add_button = QPushButton(tr('Ausgewählte Person hinzufügen →'))
        _highlight_primary_button(self.add_button)
        self.add_button.clicked.connect(self.add_current_person)
        left_layout.addWidget(self.add_button)
        self.details_button = QPushButton(tr('Personendetails öffnen'))
        self.details_button.clicked.connect(self.open_current_person_details)
        left_layout.addWidget(self.details_button)
        self.person_group_panel = PersonGroupPanel(
            None,
            lambda pid, parent: PersonDetailDialog(self.doc, self.doc.people[pid], parent).exec(),
            lambda members: self.add_start_people(members, preserve_graph=True),
            self.search_tabs)
        self.search_tabs.addTab(self.person_group_panel, tr('Gruppensuche'))
        _highlight_primary_button(self.person_group_panel.calculate_button)
        person_group = _SearchPanel(relationship=True)
        self.relationship_group = person_group
        person_group.maximize_button.toggled.connect(self._maximize_relationship_panel)
        relationship_root = QVBoxLayout(person_group.content)
        relationship_root.setContentsMargins(0, 0, 0, 0)
        self.relationship_tabs = QTabWidget()
        relationship_root.addWidget(self.relationship_tabs)
        relationship_page = QWidget()
        self.relationship_tabs.addTab(relationship_page, tr('Beziehungen'))
        person_form = QVBoxLayout(relationship_page)
        person_form.setContentsMargins(0, 4, 0, 0)
        self.kinship_controls = QGridLayout()
        self.kinship_controls.setColumnStretch(0, 1)
        self.kinship_controls.setColumnStretch(1, 1)
        person_form.addLayout(self.kinship_controls)
        self.show_kinship_path = QCheckBox(tr('Verbindung anzeigen'))
        self.show_kinship_path.setToolTip(
            tr('Öffnet zuerst die Verbindungsübersicht auf Position 0. Die Verwandtschaftsgrade verlinken auf die einzelnen Wege über gemeinsame Vorfahren.')
        )
        self.show_kinship_path.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        self.show_kinship_path.setStyleSheet(
            'QCheckBox { border: 1px solid palette(highlight); border-radius: 4px; '
            'padding: 4px 7px; spacing: 6px; }'
        )
        self.kinship_controls.addWidget(self.show_kinship_path, 0, 0)
        self.show_kinship_path.toggled.connect(self._kinship_path_visibility_changed)
        generation_row = QHBoxLayout()
        self.kinship_generation_caption = QLabel(tr('Verbindung:'))
        self.kinship_younger_button = QPushButton(tr('Vorherige'))
        self.kinship_older_button = QPushButton(tr('Nächste'))
        self.kinship_generation_label = QLabel("MRCA")
        self.kinship_generation_label.setToolTip(
            tr('MRCA−n folgt der längeren tatsächlichen Weglänge relativ zur Ausgangstiefe des jüngsten MRCA. A, B, C unterscheiden verschiedene Personenfolgen derselben Ebene, auch zum selben Vorfahrenpaar. Gemeinsame obere Elternfortsetzungen erzeugen keinen weiteren Eintrag.')
        )
        self.kinship_younger_button.setToolTip(tr('Wechselt zur vorherigen Verbindung oder Ebene. Vor der ersten Verbindung steht die Übersicht.'))
        self.kinship_older_button.setToolTip(tr('Nächste tatsächliche Verbindung; leere und bereits bekannte Ebenen werden übersprungen.'))
        generation_row.addWidget(self.kinship_generation_caption)
        generation_row.addWidget(self.kinship_younger_button)
        generation_row.addWidget(self.kinship_generation_label)
        generation_row.addWidget(self.kinship_older_button)
        generation_row.addStretch(1)
        self.kinship_controls.addLayout(generation_row, 0, 1)
        self.kinship_connection_counter = QLabel()
        search_row = QHBoxLayout()
        search_row.addWidget(self.kinship_connection_counter)
        self.kinship_overview_button = QPushButton(tr('Übersicht'))
        self.kinship_overview_button.setToolTip(tr('Zeigt die Grade der gefundenen Verbindungen. Ein Klick auf einen Grad öffnet genau diesen Weg als Einzelverbindung.'))
        self.kinship_overview_button.clicked.connect(lambda: self._set_kinship_key(_KINSHIP_OVERVIEW))
        search_row.addWidget(self.kinship_overview_button)
        self.kinship_search_button = QPushButton(tr('Abbrechen'))
        self.kinship_search_button.clicked.connect(self._kinship_search_action)
        self.kinship_search_button.setToolTip(tr('Bricht die Suche nach weiteren Verbindungswegen ab. Bereits abgeschlossene Suchen bleiben erhalten. Nach einem Abbruch kann die Suche erneut gestartet werden.'))
        self.kinship_search_button.hide()
        search_row.addWidget(self.kinship_search_button)
        self.kinship_controls.addLayout(search_row, 1, 1)
        self.kinship_equivalent_checkbox = QCheckBox(tr('Alle Verbindungen dieser Ebene anzeigen'))
        self.kinship_equivalent_checkbox.setToolTip(
            tr('Zeigt alle verschiedenen Wege der aktuellen Ebene gemeinsam. Vorherige und Nächste wechseln dann zwischen Ebenen mit neuen Wegen. Ohne Häkchen wird jede Verbindung einzeln durchlaufen. Gemeinsame Eltern mit gleichen unteren Zweigen werden zusammengefasst; andere Zweige bleiben eigene Verbindungen.')
        )
        self.kinship_equivalent_checkbox.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        self.kinship_controls.addWidget(self.kinship_equivalent_checkbox, 1, 0)
        self.kinship_equivalent_checkbox.toggled.connect(self._refresh_start_person_info)
        self.kinship_all_checkbox = QCheckBox(tr('MRCA aller Startpersonen'))
        self.kinship_all_checkbox.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        self.kinship_all_checkbox.setToolTip(tr(
            'Sucht gemeinsame Vorfahren aller Startpersonen. Die Vergleichsauswahl verkürzt nur '
            'die angezeigten Wege und ändert weder diese Suche noch die Netzwerkberechnung.'))
        self.kinship_all_checkbox.toggled.connect(self._refresh_start_person_info)
        self.kinship_controls.addWidget(self.kinship_all_checkbox, 6, 1)
        level_limit_row = QHBoxLayout()
        self.kinship_level_limit_caption = QLabel(tr('Max. Verbindungen pro MRCA-Tiefe:'))
        self.kinship_level_limit_combo = QComboBox()
        for count in (1, 2, 3, 5, 10, 20, 50, 100):
            self.kinship_level_limit_combo.addItem(str(count), count)
        self.kinship_level_limit_combo.addItem(tr('Alle'), None)
        self.kinship_level_limit_combo.setCurrentIndex(self.kinship_level_limit_combo.findData(10))
        self.kinship_level_limit_combo.setToolTip(tr('Begrenzt bei MRCA aller Startpersonen die angebotenen Verbindungen je relativer MRCA-Ebene, zum Beispiel MRCA−3. Gilt auch in der vollständigen Matrix. Zuerst werden unterschiedliche Vorfahrengruppen berücksichtigt, danach weitere Wegvarianten. Alle hebt die Grenze auf. Die Vergleichsperson filtert nur sichtbare Zweige; Netzwerkregeln und vollständige Suchergebnisse bleiben unverändert.'))
        self.kinship_level_limit_caption.setBuddy(self.kinship_level_limit_combo)
        level_limit_row.addWidget(self.kinship_level_limit_caption)
        level_limit_row.addWidget(self.kinship_level_limit_combo)
        self.kinship_controls.addLayout(level_limit_row, 2, 1)
        self.kinship_level_limit_combo.currentIndexChanged.connect(self._refresh_start_person_info)
        self.kinship_compare_caption = QLabel(tr('Vergleichsperson:'))
        compare_font = self.kinship_compare_caption.font()
        compare_font.setBold(True)
        self.kinship_compare_caption.setFont(compare_font)
        self.kinship_compare_combo = QComboBox()
        self.kinship_compare_caption.setBuddy(self.kinship_compare_combo)
        self.kinship_compare_combo.setStyleSheet("""
            QComboBox:enabled {
                border: 1px solid palette(mid);
                border-radius: 4px;
                padding: 2px 6px;
            }
            QComboBox:enabled:hover, QComboBox:enabled:focus {
                border-color: palette(highlight);
            }
        """)
        self.kinship_compare_combo.setMinimumContentsLength(12)
        self.kinship_compare_combo.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.kinship_compare_combo.setToolTip(tr(
            'Alle zeigt die Wege sämtlicher Startpersonen. Ein Name zeigt nur die Wege '
            'der markierten Person und dieser Vergleichsperson. MRCA aller Startpersonen '
            'wird trotzdem aus allen Startpersonen ermittelt.'))
        self.kinship_compare_combo.currentIndexChanged.connect(self._refresh_start_person_info)
        self.kinship_controls.addWidget(self.kinship_compare_caption, 3, 0)
        self.kinship_controls.addWidget(self.kinship_compare_combo, 3, 1)
        self.kinship_matrix_checkbox = QCheckBox(tr('Vollständige Verbindungsmatrix'))
        self.kinship_matrix_checkbox.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        self.kinship_matrix_checkbox.setToolTip(tr('Zeigt sämtliche gültigen Wegkombinationen, auch mehrere Varianten desselben Vorfahrenpaars. Ohne Häkchen erscheint pro Vorfahrengruppe der kürzeste gültige Weg. Reine gemeinsame Hoch-und-zurück-Fortsetzungen bleiben immer ausgeschlossen. Bei MRCA aller Startpersonen gilt zusätzlich Max. Verbindungen pro MRCA-Tiefe; Alle zeigt die unbegrenzte Matrix.'))
        self.kinship_controls.addWidget(self.kinship_matrix_checkbox, 2, 0)
        self.kinship_degree_caption = QLabel(tr('Max. Grad-Tiefe:'))
        self.kinship_degree_combo = QComboBox()
        self.kinship_degree_combo.addItem(tr('Alle'), None)
        for degree in range(1, 16):
            self.kinship_degree_combo.addItem(str(degree), degree)
        self.kinship_degree_combo.setToolTip(tr('Begrenzt den zugrunde liegenden Cousin-Grad der reduzierten Beziehungsansicht, nicht die Generationstiefe oder die MRCA-Ebene. 1 erlaubt Cousins/Cousinen bis zum 1. Grad, 2 bis zum 2. Grad usw. Bei Generationsversatz entspricht Onkel/Neffe 2. Grades dem Basisgrad 1, Onkel/Neffe 3. Grades dem Basisgrad 2. Direkte Verwandtschaft, Geschwister und einfache Onkel/Tanten bleiben zugelassen. Bei MRCA aller Startpersonen gilt der höchste paarweise Basisgrad. Alle hebt die Grenze auf; bei vollständiger Verbindungsmatrix wird sie nicht angewendet. Verändert keine Netzwerkregel.'))
        self.kinship_paths_caption = QLabel(tr('Max. Pfade pro Grad:'))
        self.kinship_paths_combo = QComboBox()
        for count in (1, 2, 3, 5, 10):
            self.kinship_paths_combo.addItem(str(count), count)
        self.kinship_paths_combo.addItem(tr('Alle'), None)
        self.kinship_paths_combo.setCurrentIndex(self.kinship_paths_combo.findData(3))
        self.kinship_paths_combo.setToolTip(tr('Begrenzt die Zahl unterschiedlicher Vorfahrengruppen je zugrunde liegendem Cousin-Grad. Bevorzugt werden kurze gültige Wege. Cousin 1. Grades und Onkel/Neffe 2. Grades zählen zum selben Basisgrad 1. Direkte Verwandtschaft, Geschwister und einfache Onkel/Tanten bilden Grad 0. In der vollständigen Matrix gilt diese Grenze nicht.'))
        for row, caption, combo in (
            (4, self.kinship_degree_caption, self.kinship_degree_combo),
            (5, self.kinship_paths_caption, self.kinship_paths_combo),
        ):
            limit_row = QHBoxLayout()
            caption.setBuddy(combo)
            limit_row.addWidget(caption)
            limit_row.addWidget(combo)
            self.kinship_controls.addLayout(limit_row, row, 1)
        self.kinship_show_inbreeding = QCheckBox(tr(CHECKBOX))
        self.kinship_show_inbreeding.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        self.kinship_show_inbreeding.setToolTip(tr(TOOLTIP))
        self.kinship_controls.addWidget(self.kinship_show_inbreeding, 4, 0)
        self.kinship_show_inbreeding.toggled.connect(self._refresh_kinship_inbreeding)
        self.kinship_show_dna = QCheckBox(tr('DNA-Gleichheit anzeigen'))
        self.kinship_show_dna.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        self.kinship_show_dna.setToolTip(tr('Zeigt die aus dem Stammbaum berechnete DNA-Verwandtschaft zur markierten Startperson. Bei eingeblendeten Partnern erscheint zusätzlich die DNA-Gleichheit des Paares.'))
        self.kinship_show_dna.toggled.connect(self._render_start_person_info)
        self.kinship_controls.addWidget(self.kinship_show_dna, 6, 0)
        self._kinship_inbreeding.changed.connect(self._refresh_kinship_inbreeding)
        self.kinship_matrix_checkbox.toggled.connect(self._refresh_start_person_info)
        self.kinship_degree_combo.currentIndexChanged.connect(self._refresh_start_person_info)
        self.kinship_paths_combo.currentIndexChanged.connect(self._refresh_start_person_info)
        self.kinship_younger_button.clicked.connect(lambda: self._change_kinship_generation(-1))
        self.kinship_older_button.clicked.connect(lambda: self._change_kinship_generation(1))
        self._update_kinship_navigation()
        self.start_person_info = _StartPersonInfo()
        self.start_person_info.setToolTip(tr(
            'Die Verbindungsliste erfasst unterschiedliche Personenfolgen über gemeinsame biologische Vorfahren. '
            'Dasselbe Vorfahrenpaar kann über mehrere Zweige erreichbar sein. Gemeinsame obere '
            'Fortsetzungen erzeugen keinen weiteren Weg. Der unterstrichene Grad gehört zum '
            'angezeigten Weg; die nächste Beziehung bleibt bei weiteren Verbindungen grau darüber stehen.'))
        self.start_person_info.setPlaceholderText(tr('Startperson auswählen'))
        self.start_person_info.anchorClicked.connect(self._open_kinship_graph_link)
        self.start_person_info.anchorClicked.connect(self._open_kinship_overview_link)
        self.kinship_content_stack = QStackedWidget()
        self.kinship_content_stack.addWidget(self.start_person_info)
        self.kinship_graph_page = QWidget()
        self.kinship_graph_layout = QVBoxLayout(self.kinship_graph_page)
        graph_toolbar = QHBoxLayout()
        self.kinship_graph_back = QPushButton(tr('Zurück zur Liste'))
        self.kinship_graph_back.setToolTip(tr('Kehrt zur unveränderten Verbindungsliste zurück. Die Grafik wird nur auf Klick erzeugt.'))
        self.kinship_graph_back.clicked.connect(self._back_from_kinship_graph)
        graph_toolbar.addWidget(self.kinship_graph_back)
        self.kinship_graph_large = QPushButton(tr('Große Ansicht'))
        self.kinship_graph_large.setToolTip(tr('Öffnet diese Verbindungsgrafik vergrößert mit SVG- und PDF-Export.'))
        self.kinship_graph_large.clicked.connect(self._open_large_kinship_graph)
        graph_toolbar.addWidget(self.kinship_graph_large)
        graph_toolbar.addStretch(1)
        self.kinship_graph_layout.addLayout(graph_toolbar)
        self.kinship_graph_title = QLabel()
        self.kinship_graph_title.setTextFormat(Qt.PlainText)
        self.kinship_graph_title.setWordWrap(True)
        self.kinship_graph_layout.addWidget(self.kinship_graph_title)
        self.kinship_graph_inbreeding = self._kinship_inbreeding.graph_list()
        self.kinship_graph_layout.addWidget(self.kinship_graph_inbreeding)
        self.kinship_content_stack.addWidget(self.kinship_graph_page)
        person_form.addWidget(self.kinship_content_stack, 1)
        self.copy_relationships_button=QPushButton(tr('Inhalte kopieren'))
        self.copy_relationships_button.setToolTip(tr('Kopiert den vollständigen Text der aktuellen Beziehungsansicht ohne Grafiklinks. Die Auswahl der Vergleichspersonen und Ansichtsgrenzen bleibt berücksichtigt.'))
        self.copy_relationships_button.clicked.connect(lambda:copy_browser(self.start_person_info))
        self.kinship_result_view = QComboBox()
        self.kinship_result_view.addItem(tr('Listenansicht'), 'table')
        self.kinship_result_view.addItem(tr('Textansicht'), 'text')
        self.kinship_result_view.setToolTip(tr('Wechselt die Darstellung der Beziehungen. In der Listenansicht kannst du die Spaltengrenzen in der Kopfzeile ziehen. Die Tabellen eines Wegs übernehmen dieselben Breiten.'))
        self.kinship_result_view.currentIndexChanged.connect(self._render_start_person_info)
        result_controls = QHBoxLayout()
        result_controls.addWidget(self.kinship_result_view)
        self.kinship_show_partners = QCheckBox(tr('Ehepartner anzeigen'))
        self.kinship_show_partners.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        self.kinship_show_partners.setToolTip(tr('Zeigt die eingetragenen Partner der Vergleichspersonen und der Personen auf den Verbindungswegen.'))
        self.kinship_show_partners.toggled.connect(self._render_start_person_info)
        self.kinship_controls.addWidget(self.kinship_show_partners, 5, 0)
        result_controls.addStretch(1)
        result_controls.addWidget(self.copy_relationships_button)
        person_form.addLayout(result_controls)
        self.relative_search_panel = RelativeSearchPanel(
            self.relationship_tabs, lambda: self.layout_options,
            lambda layout, result, parent, embedded: LayoutPreviewDialog(
                layout, result, parent, embedded=embedded),
            lambda pid, parent: PersonDetailDialog(self.doc, self.doc.people[pid], parent).exec(),
            self,
        )
        _highlight_primary_button(self.relative_search_panel.calculate_button)
        self.ancestry_panel = AncestryAnalysisPanel(
            self.relationship_tabs, lambda: self.layout_options,
            lambda layout, result, parent, embedded: LayoutPreviewDialog(
                layout, result, parent, embedded=embedded),
            lambda pid, parent: PersonDetailDialog(self.doc, self.doc.people[pid], parent).exec(),
            self,
        )
        left.addWidget(person_group)
        left.setStretchFactor(0, 1)
        left.setSizes([500, 220])
        left.handle(1).setToolTip(tr('Ziehen, um die Höhe von Suche und Beziehungsansicht zu ändern.'))
        splitter.addWidget(left)
        right = QWidget()
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(0, 0, 0, 0)
        group = QGroupBox(tr('Startpersonen'))
        group_layout = QVBoxLayout(group)
        self.selected_list = StartPeopleTable()
        self.selected_list.currentCellChanged.connect(
            lambda row, _column, previous_row, _previous_column:
            self._current_start_person_changed() if row != previous_row else None)
        group_layout.addWidget(self.selected_list, 1)
        buttons = QHBoxLayout()
        self.remove_button = QPushButton(tr('Entfernen'))
        self.remove_button.clicked.connect(self.remove_selected_person)
        self.clear_button = QPushButton(tr('Alle entfernen'))
        self.clear_button.clicked.connect(self.clear_selected_people)
        buttons.addWidget(self.remove_button)
        buttons.addWidget(self.clear_button)
        group_layout.addLayout(buttons)

        # List and individual rules share the upper row. Both splitters remain
        # adjustable so longer selections can receive more width or height.
        self.start_person_splitter = QSplitter(Qt.Horizontal)
        self.start_person_splitter.setHandleWidth(7)
        self.start_person_splitter.setChildrenCollapsible(False)
        self.start_person_splitter.addWidget(group)
        self.start_person_splitter.setStretchFactor(0, 1)
        self.start_person_splitter.setStretchFactor(1, 1)
        self.start_rules_splitter = QSplitter(Qt.Vertical)
        self.start_rules_splitter.setHandleWidth(7)
        self.start_rules_splitter.setChildrenCollapsible(False)
        self.start_rules_splitter.addWidget(self.start_person_splitter)
        self.rule_scroll = QScrollArea()
        self.rule_scroll.setWidgetResizable(True)
        self.rule_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.rules_panel = QWidget()
        rules_grid = QGridLayout(self.rules_panel)
        rules_grid.setContentsMargins(2, 2, 2, 2)
        rules_grid.setHorizontalSpacing(8)
        rules_grid.setVerticalSpacing(7)
        rules_grid.setColumnStretch(0, 1)
        rules_grid.setColumnStretch(1, 1)
        rules_grid.setRowStretch(0, 1)
        rules_grid.setRowStretch(1, 1)
        self.rule_scroll.setWidget(self.rules_panel)
        rule_area = QWidget()
        rule_area_layout = QVBoxLayout(rule_area)
        rule_area_layout.setContentsMargins(0, 0, 0, 0)
        self.calculate_button = QPushButton(tr('Ahnen-Netzwerk Berechnen'))
        _highlight_primary_button(self.calculate_button)
        self.calculate_button.clicked.connect(self.calculate_start_rules)
        rule_area_layout.addWidget(self.calculate_button)
        rule_area_layout.addWidget(self.rule_scroll, 1)
        self.start_rules_splitter.addWidget(rule_area)
        self.start_rules_splitter.setStretchFactor(0, 1)
        self.start_rules_splitter.setStretchFactor(1, 3)
        self.start_rules_splitter.setSizes([220, 500])
        right_layout.addWidget(self.start_rules_splitter, 1)

        rule_group = QGroupBox(tr('Regeln der markierten Startperson'))
        rule_layout = QVBoxLayout(rule_group)
        self.pause_start_person_checkbox = QCheckBox(tr('Temporär deaktivieren'))
        self.pause_start_person_checkbox.setToolTip(tr('Setzt diese Startperson bei Verbindungs- und Netzwerkberechnungen aus. Ihre Regeln bleiben gespeichert.'))
        self.pause_start_person_checkbox.toggled.connect(self._set_start_person_paused)
        rule_layout.addWidget(self.pause_start_person_checkbox)
        self.start_rule_fields = QWidget()
        rule_layout.addWidget(self.start_rule_fields)
        rule_form = QFormLayout(self.start_rule_fields)
        rule_form.setContentsMargins(0, 0, 0, 0)
        rule_form.setRowWrapPolicy(QFormLayout.WrapLongRows)
        self.ancestor_rule_combo = QComboBox()
        self.descendant_rule_combo = QComboBox()
        self.ancestor_depth_combo = QComboBox()
        self.descendant_depth_combo = QComboBox()
        self.descendant_depth_combo.addItem(tr('Alle'), "all")
        self.ancestor_depth_combo.addItem(tr('Alle'), "all")
        for depth in range(1, 16):
            self.ancestor_depth_combo.addItem(f"−{depth}", depth)
            self.descendant_depth_combo.addItem(f"+{depth}", depth)
        for label, value in _START_RULE_OPTIONS:
            self.ancestor_rule_combo.addItem(tr(label), value)
            self.descendant_rule_combo.addItem(tr(label), value)
        self.ancestor_rule_combo.setCurrentIndex(self.ancestor_rule_combo.findData(_START_RULE_DEFAULTS['ancestors']))
        self.descendant_rule_combo.setCurrentIndex(self.descendant_rule_combo.findData(_START_RULE_DEFAULTS['descendants']))
        self.ancestor_rule_combo.setToolTip(
            tr('X wählt zuerst die Mutter, Y zuerst den Vater; danach wird die Linie bis zur eingestellten Vorfahrentiefe verfolgt.'))
        self.descendant_rule_combo.setToolTip(
            tr('X wählt zuerst Töchter, Y zuerst Söhne; danach werden deren biologische Nachfahren bis zur eingestellten Nachfahrentiefe verfolgt. Bei aktivierten eigenen Geschwistern gilt dieselbe Regel auch für deren Nachfahren.'))
        rule_form.addRow(tr('Vorfahren:'), self.ancestor_rule_combo)
        self.ancestor_depth_combo.setToolTip(
            tr('−1 umfasst die Eltern, −2 auch die Großeltern usw. Bei „Alle“ wird die gesamte erreichbare Ahnenlinie berechnet.'))
        rule_form.addRow(tr('Vorfahrentiefe:'), self.ancestor_depth_combo)
        rule_form.addRow(tr('Nachfahren:'), self.descendant_rule_combo)
        self.descendant_depth_combo.setToolTip(tr('+1 umfasst Kinder, +2 auch Enkel. Bei „Alle“ werden sämtliche erreichbaren biologischen Nachfahren berechnet.'))
        rule_form.addRow(tr('Nachfahrentiefe:'), self.descendant_depth_combo)
        self.hide_siblings_checkbox = QCheckBox(tr('Geschwister nie anzeigen'))
        self.hide_siblings_checkbox.setToolTip(tr('Überspringt für diese Startperson die Geschwisterregel: eigene Geschwister, Geschwister von Vorfahren und die darüber ergänzten Familienzweige. Andere Startpersonen und Regeln können dieselben Personen weiterhin einbeziehen.'))
        rule_form.addRow(self.hide_siblings_checkbox)
        self.hide_siblings_checkbox.toggled.connect(self._start_rule_combo_changed)
        self.ancestor_rule_combo.currentIndexChanged.connect(self._start_rule_combo_changed)
        self.ancestor_depth_combo.currentIndexChanged.connect(self._start_rule_combo_changed)
        self.descendant_rule_combo.currentIndexChanged.connect(self._start_rule_combo_changed)
        self.descendant_depth_combo.currentIndexChanged.connect(self._start_rule_combo_changed)
        self.apply_all_start_rules_button = QPushButton(tr('Für alle Startpersonen übernehmen'))
        self.apply_all_start_rules_button.setToolTip(tr('Überträgt Vorfahren, Nachfahren und beide Tiefengrenzen der markierten Startperson auf alle aktiven Startpersonen. MRCA und andere Zusatzregeln bleiben unverändert. Die Netzwerkberechnung startet nicht automatisch.'))
        self.apply_all_start_rules_button.clicked.connect(self._apply_start_rules_to_all)
        rule_form.addRow(self.apply_all_start_rules_button)
        self.reset_all_start_rules_button = QPushButton(tr('Alle auf Standard zurücksetzen'))
        self.reset_all_start_rules_button.setToolTip(tr('Setzt bei allen aktiven Startpersonen Vorfahren und Nachfahren auf Keine und beide Tiefengrenzen auf Alle. MRCA und andere Zusatzregeln bleiben unverändert.'))
        self.reset_all_start_rules_button.clicked.connect(self._reset_all_start_rules)
        rule_form.addRow(self.reset_all_start_rules_button)
        self.start_person_splitter.addWidget(rule_group)
        self.start_person_splitter.setSizes([280, 280])

        sibling_group = QGroupBox(tr('Geschwister'))
        sibling_form = QFormLayout(sibling_group)
        self.sibling_boundary_combo = QComboBox()
        for value in SIBLING_GENERATIONS:
            self.sibling_boundary_combo.addItem(str(value), value)
        self.sibling_boundary_combo.addItem(tr('Alle'), "all")
        self.sibling_before_combo = QComboBox()
        self.sibling_after_combo = QComboBox()
        sibling_mode_tooltip = (
            tr('Mit biologischen Kindern verfolgt die gesamte biologische Nebenlinie und zeigt nur Personen, die selbst biologische Kinder haben. Die Kinder-Jahresregel kann auch kinderlose Kinder ergänzen. ')
            + tr('Mit biologischen Nachfahren nimmt zusätzlich die gesamte biologische Nachfahrenlinie des ausgewählten Geschwisters auf.')
        )
        self.sibling_before_combo.setToolTip(sibling_mode_tooltip)
        self.sibling_after_combo.setToolTip(sibling_mode_tooltip)
        self.sibling_before_combo.setToolTip(
            tr('Zeitlich vor der Grenze: Bei Gen.-limit -3 Generationen -4 und älter, zusätzlich durch die Vorfahrentiefe begrenzt. Bei Alle und 0 deaktiviert. ')
            + sibling_mode_tooltip)
        self.sibling_after_combo.setToolTip(
            tr('Näher an der Startperson einschließlich Grenze: Bei -3 Generationen -1 bis -3. Bei 0 gilt der Filter nur für eigene Geschwister. Bei Alle sämtliche Vorfahrengenerationen. ')
            + sibling_mode_tooltip)
        for label, value in _SIBLING_MODE_OPTIONS:
            self.sibling_before_combo.addItem(tr(label), value)
            self.sibling_after_combo.addItem(tr(label), value)
        self.sibling_own_checkbox = QCheckBox(tr('Eigene Geschwister einbeziehen'))
        self.sibling_own_checkbox.setToolTip(
            tr('Bezieht die biologischen Geschwister der Startperson auch ohne Filter ein. Deren Nachfahren folgen der Nachfahrenregel und Nachfahrentiefe der Startperson. Bei Gen.-limit 0 kann „Nach Grenze“ zusätzlich biologische Nachfahren einbeziehen.')
        )
        sibling_form.addRow(self.sibling_own_checkbox)
        self.own_sibling_partners_checkbox = QCheckBox(tr('Partner eigener Geschwister anzeigen'))
        self.own_sibling_partners_checkbox.setToolTip(tr('Ergänzt dokumentierte Ehe- und Partnerschaftspartner der eigenen Geschwister der Startpersonen, auch ohne Heiratseintrag. Verfügbar, wenn „Eigene Geschwister einbeziehen“ aktiv ist.'))
        self.own_sibling_partners_checkbox.setEnabled(False)
        sibling_form.addRow(self.own_sibling_partners_checkbox)
        self.sibling_ancestor_checkbox = QCheckBox(tr('Nur für Personen mit aktivierten Vorfahren'))
        self.sibling_ancestor_checkbox.setToolTip(
            tr('Sucht je Startperson Geschwister nur für die durch ihre Vorfahrenregel ausgewählten Vorfahren. Eigene Geschwister können separat einbezogen werden.')
        )
        sibling_form.addRow(self.sibling_ancestor_checkbox)
        sibling_form.addRow(tr('Gen.-limit:'), self.sibling_boundary_combo)
        sibling_form.addRow(tr('Vor Grenze:'), self.sibling_before_combo)
        self.sibling_before_label = sibling_form.labelForField(self.sibling_before_combo)
        sibling_form.addRow(tr('Nach Grenze:'), self.sibling_after_combo)
        self.sibling_always_children_combo = QComboBox()
        for year in SIBLING_CHILD_YEARS:
            self.sibling_always_children_combo.addItem(str(year), year)
        self.sibling_always_children_combo.addItem(tr('Nie'), None)
        self.sibling_always_children_combo.setCurrentIndex(self.sibling_always_children_combo.count() - 1)
        self.sibling_always_children_combo.setToolTip(tr('Ergänzt biologische Kinder aller bereits dargestellten Personen, wenn der Elternteil ab diesem Jahr geboren wurde. Fehlende Geburtsjahre werden aus der biologischen Familienlinie mit 30 Jahren je Generation geschätzt. Neu aufgenommene Kinder können ebenfalls Eltern sein. Nie deaktiviert die Erweiterung.'))
        sibling_form.addRow(tr('Kinder immer darstellen ab:'), self.sibling_always_children_combo)
        self.sibling_descendant_partners_checkbox = QCheckBox(tr('Partner der Geschwisternachfahren'))
        self.sibling_descendant_partners_checkbox.setToolTip(tr('Ergänzt dokumentierte Ehe- und Partnerschaftspartner aller bereits ausgewählten biologischen Geschwisternachfahren. Es werden keine weiteren Vorfahren, Kinder oder Partner dieser zusätzlich aufgenommenen Personen gesucht. Gilt auch für Nachfahren eigener Geschwister.'))
        sibling_form.addRow(self.sibling_descendant_partners_checkbox)
        for control in (self.sibling_boundary_combo, self.sibling_before_combo, self.sibling_after_combo, self.sibling_always_children_combo):
            control.currentIndexChanged.connect(self._sibling_settings_changed)
        self.sibling_own_checkbox.toggled.connect(self._sibling_settings_changed)
        self.own_sibling_partners_checkbox.toggled.connect(self._sibling_settings_changed)
        self.sibling_ancestor_checkbox.toggled.connect(self._sibling_settings_changed)
        self.sibling_descendant_partners_checkbox.toggled.connect(self._sibling_settings_changed)
        rules_grid.addWidget(sibling_group, 0, 0)

        mrca_group = QGroupBox(tr('Vorfahren/Verbindungswege'))
        mrca_form = QFormLayout(mrca_group)
        mrca_form.setRowWrapPolicy(QFormLayout.WrapAllRows)
        self.mrca_enabled_checkbox = QCheckBox(tr('MRCA-Verbindungen einbeziehen'))
        self.mrca_enabled_checkbox.setToolTip(
            tr('Untersucht alle Paare der Startpersonen auf gemeinsame biologische Vorfahren und ergänzt die ausgewählten Verbindungen samt Pfaden. Die Suche ist unabhängig von Vorfahren/Nachfahren der einzelnen Startpersonen. Das maximale Gen.-Limit begrenzt beide Seiten einer MRCA-Verbindung.')
        )
        self.mrca_mode_combo = QComboBox()
        self.mrca_mode_combo.addItem(tr('Alle gemeinsamen Vorfahren'), "all")
        self.mrca_mode_combo.addItem(tr('Nur jüngsten MRCA'), "youngest")
        for generation in MRCA_GENERATIONS:
            self.mrca_mode_combo.addItem(f"Generation −{abs(generation)}", generation)
        self.mrca_mode_combo.setToolTip(
            tr('Alle wählt sämtliche zulässigen gemeinsamen Vorfahren. Jüngste wählt die nächsten nach Summe und anschließend größtem Abstand. Generation −5 wählt genau fünf Elternschritte ab mindestens einer Startperson, nicht fünf Schritte oberhalb des jüngsten MRCA. Beispiel −5/−8: bei Auswahl −5 enthalten, mit maximalem Gen.-Limit −5 ausgeschlossen.\n\nEinzelne MRCA-Zweige gezielt ansehen: Links unter „Markierte Startperson – Beziehungen“ eine Startperson markieren und „Verbindung anzeigen“ aktivieren. Die Liste beginnt beim jüngsten MRCA-Zweig. Mit „Vorherige“ / „Nächste“ weitere Verbindungen durchblättern und beim gewünschten Eintrag „Grafik anzeigen“ wählen. Für gemeinsame Zweige aller Startpersonen dort ebenfalls „MRCA aller Startpersonen“ aktivieren.')
        )
        self.mrca_limit_combo = QComboBox()
        self.mrca_limit_combo.addItem(tr('Alle'), "all")
        for generation in MRCA_GENERATIONS:
            self.mrca_limit_combo.addItem(f"−{abs(generation)}", generation)
        self.mrca_limit_combo.setToolTip(
            tr('Zusätzliche Obergrenze ab jeder beteiligten Startperson. Bei −5 darf keine Seite weiter als fünf Elternschritte reichen. Mit Auswahlmodus Alle sind −3/−4 und −5/−5 enthalten, −5/−8 ausgeschlossen. Das Limit gilt auch für alternative MRCA-Pfade und MRCA aller Startpersonen. Personen aus anderen aktivierten Regeln bleiben unabhängig davon ausgewählt.')
        )
        self.mrca_show_checkbox = QCheckBox(tr('MRCA-Verbindung zeigen'))
        self.mrca_show_checkbox.setToolTip(
            tr('Hebt die ausgewählten MRCA-Verbindungen kräftiger und in der unter Grafik gewählten MRCA-Farbe hervor. Die Hervorhebung hat auf gemeinsamen Segmenten Vorrang.')
        )
        self.mrca_only_common_checkbox = QCheckBox(
            tr('MRCA aller Startpersonen')
        )
        self.mrca_only_common_checkbox.setToolTip(
            tr('Wendet den Auswahlmodus auf die gemeinsamen Vorfahren aller Startpersonen an. Weitere ausgewählte paarweise MRCA-Verbindungen bleiben sichtbar und werden grün-blau dargestellt; die gemeinsame Verbindung erhält die gewählte MRCA-Farbe. Maximales Gen.-Limit gilt für jede Startperson. Die MRCA-Farbe hat Vorrang. Gibt es keinen gemeinsamen Vorfahren, erscheint ein Hinweis.\n\nEinzelne MRCA-Zweige gezielt ansehen: Links unter „Markierte Startperson – Beziehungen“ eine Startperson markieren und „Verbindung anzeigen“ aktivieren. Die Liste beginnt beim jüngsten MRCA-Zweig. Mit „Vorherige“ / „Nächste“ weitere Verbindungen durchblättern und beim gewünschten Eintrag „Grafik anzeigen“ wählen. Für gemeinsame Zweige aller Startpersonen dort ebenfalls „MRCA aller Startpersonen“ aktivieren.')
        )
        mrca_form.addRow(self.mrca_enabled_checkbox)
        self.start_connections_checkbox = QCheckBox(tr('Verbindungen der Startpersonen anzeigen'))
        self.start_connections_checkbox.setToolTip(tr('Zeigt Wege zwischen Startpersonen unabhängig von der MRCA-Auswahl. Ein nicht ausgewähltes Kind verbindet seine Eltern nicht miteinander. Eine dokumentierte Partnerschaft zählt als Übergang, wenn „Partner als Brücke erlauben“ aktiv ist.'))
        mrca_form.addRow(self.start_connections_checkbox)
        self.partner_bridges_checkbox = QCheckBox(tr('Partner als Brücke erlauben'))
        self.partner_bridges_checkbox.setToolTip(tr('Erlaubt der Verbindungssuche zusätzlich, dokumentierte Partnerschaften zu überqueren, auch ohne Heiratseintrag.'))
        mrca_form.addRow(self.partner_bridges_checkbox)
        self.route_points_combo = QComboBox()
        for points in range(1, 31):
            self.route_points_combo.addItem(str(points), points)
        self.route_points_combo.addItem(tr('Unbegrenzt'), None)
        self.route_points_combo.setToolTip(tr('Begrenzt die Zahl der Zwischenpersonen auf jedem einzelnen Weg zwischen zwei Startpersonen. 1 erlaubt A → X → B. Die beiden Startpersonen an den Enden zählen nicht mit.'))
        mrca_form.addRow(tr('Max. Anzahl Routenpunkte zwischen Personen:'), self.route_points_combo)
        self.route_points_combo.currentIndexChanged.connect(self._mark_project_dirty)
        self.start_connections_checkbox.toggled.connect(self._start_connections_changed)
        self.partner_bridges_checkbox.toggled.connect(self._mark_project_dirty)
        mrca_form.addRow(tr('Auswahlmodus:'), self.mrca_mode_combo)
        mrca_form.addRow(tr('Maximales Gen.-Limit:'), self.mrca_limit_combo)
        mrca_form.addRow(self.mrca_show_checkbox)
        mrca_form.addRow(self.mrca_only_common_checkbox)
        self.mrca_independent_checkbox = QCheckBox(tr('Nur unabhängige MRCA-Pfade'))
        self.mrca_independent_checkbox.setToolTip(
            tr('Ein gemeinsamer Vorfahr zählt, wenn ihn mindestens eine Startperson auf einem Ahnenpfad ohne dazwischenliegenden gemeinsamen Vorfahren erreicht. Bei „MRCA aller Startpersonen“ gilt dies für die gesamte Gruppe.')
        )
        mrca_form.addRow(self.mrca_independent_checkbox)
        self.mrca_adopt_button = QPushButton(tr('Übernahme aus aktueller Beziehung'))
        self.mrca_adopt_button.setToolTip(tr('Übernimmt genau den gewählten MRCA-Eintrag samt Personenpfaden als Grundlage für Ahnen-Netzwerk berechnen. Die Startpersonenauswahl wird auf diese Verbindung ausgerichtet. Andere Vorfahren-, Nachfahren-, Geschwister- und Partnererweiterungen werden zunächst ausgeschaltet und können danach gezielt ergänzt werden. Bei mehreren sichtbaren Einträgen zuerst die Grafik des gewünschten Eintrags öffnen.'))
        self.mrca_adopt_button.clicked.connect(self._adopt_current_kinship_connection)
        mrca_form.addRow(self.mrca_adopt_button)
        self.mrca_adopt_circle_button = QPushButton(tr('Übernahme aus aktuellem Heiratskreis'))
        self.mrca_adopt_circle_button.setToolTip(tr('Wähle im Reiter Heiratskreise einen Eintrag unter einem Partnerpaar. Übernimmt dessen Paar, gemeinsame Vorfahren und genaue Abstammungswege für Ahnen-Netzwerk berechnen.'))
        self.mrca_adopt_circle_button.clicked.connect(self._adopt_current_marriage_circle)
        mrca_form.addRow(self.mrca_adopt_circle_button)
        self.mrca_clear_adoption_button = QPushButton(tr('Übernahme aufheben'))
        self.mrca_clear_adoption_button.setToolTip(tr('Löst die festgehaltene Verbindung und stellt die vor der ersten Übernahme gespeicherten Regeln wieder her.'))
        self.mrca_clear_adoption_button.clicked.connect(self._clear_mrca_adoption)
        mrca_form.addRow(self.mrca_clear_adoption_button)
        self.mrca_adoption_label = QLabel()
        self.mrca_adoption_label.setTextFormat(Qt.PlainText)
        self.mrca_adoption_label.setWordWrap(True)
        mrca_form.addRow(self.mrca_adoption_label)
        self.ancestry_panel.circle_selection_changed.connect(self._update_mrca_adoption_ui)
        self.mrca_independent_checkbox.toggled.connect(self._mrca_settings_changed)
        self.mrca_enabled_checkbox.toggled.connect(self._mrca_settings_changed)
        self.mrca_mode_combo.currentIndexChanged.connect(self._mrca_settings_changed)
        self.mrca_limit_combo.currentIndexChanged.connect(self._mrca_settings_changed)
        self.mrca_show_checkbox.toggled.connect(self._mrca_settings_changed)
        self.mrca_only_common_checkbox.toggled.connect(self._mrca_settings_changed)
        self.mrca_migration_label = QLabel()
        self.mrca_migration_label.setWordWrap(True)
        self.mrca_migration_label.hide()
        mrca_form.addRow(self.mrca_migration_label)
        # Two compact family-rule groups share the column beside the taller MRCA group.
        rules_grid.addWidget(mrca_group, 0, 1, 2, 1)

        spouse_group = QGroupBox(tr('Ehepartner'))
        spouse_layout = QFormLayout(spouse_group)
        self.always_show_spouses_checkbox = QCheckBox(tr('Ehepartner einblenden'))
        self.always_show_spouses_checkbox.setToolTip(
            tr('Ergänzt dokumentierte Partner von Vorfahren bis zum Gen.-Limit. −1 umfasst Eltern, −2 auch Großeltern. Alle umfasst sämtliche Vorfahren. Berücksichtigt nur Personen, die bereits durch die anderen Regeln ausgewählt sind. Ein höheres Limit erweitert den Stammbaum ausschließlich um deren Partner. Die Vorfahrentiefe der jeweiligen Startperson begrenzt die Suche zusätzlich.')
        )
        self.always_show_spouses_checkbox.setSizePolicy(
            QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed
        )
        self.always_show_spouses_checkbox.toggled.connect(self._always_show_spouses_changed)
        spouse_layout.addRow(self.always_show_spouses_checkbox)
        self.own_spouses_checkbox = QCheckBox(tr('Eigene Ehepartner'))
        self.own_spouses_checkbox.setToolTip(
            tr('Ergänzt Partner der Startpersonen unabhängig vom Gen.-Limit.'))
        self.spouse_selected_ancestors_checkbox = QCheckBox(tr('Nur für Personen mit aktivierten Vorfahren'))
        self.spouse_selected_ancestors_checkbox.setToolTip(
            tr('Berücksichtigt je Startperson nur Vorfahren aus ihrer aktivierten Vorfahrenregel.'))
        self.spouse_sibling_lines_checkbox = QCheckBox(tr('Gültig auch für Geschwisterlinien'))
        self.spouse_sibling_lines_checkbox.setToolTip(tr(
            'Ergänzt Partner bereits ausgewählter Geschwister und ihrer Nachfahren. Das Gen.-Limit gilt für die Generation der Person relativ zur Startperson. −1 umfasst die Elternebene und jüngere Generationen.'))
        for checkbox in (self.spouse_sibling_lines_checkbox, self.own_spouses_checkbox,
                         self.spouse_selected_ancestors_checkbox):
            checkbox.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
            checkbox.toggled.connect(self._always_show_spouses_changed)
            spouse_layout.addRow(checkbox)
        self.spouse_limit_combo = QComboBox()
        self.spouse_limit_combo.addItem(tr('Alle'), "all")
        for depth in range(1, 16):
            self.spouse_limit_combo.addItem(f"−{depth}", -depth)
        self.spouse_limit_combo.currentIndexChanged.connect(self._always_show_spouses_changed)
        spouse_layout.addRow(tr('Gen.-Limit:'), self.spouse_limit_combo)
        self.unmarried_dashed_checkbox = QCheckBox(tr('Unehelich gestrichelt'))
        self.unmarried_dashed_checkbox.setToolTip(
            tr('Zeigt nicht verheiratete Elternpaare gestrichelt. Standardmäßig werden sie wie Ehepaare durchgezogen verbunden.')
        )
        self.unmarried_dashed_checkbox.setSizePolicy(
            QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed
        )
        self.unmarried_dashed_checkbox.toggled.connect(self._unmarried_dashed_changed)
        spouse_layout.addRow(self.unmarried_dashed_checkbox)
        rules_grid.addWidget(spouse_group, 1, 0)

        splitter.addWidget(right)
        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 2)
        splitter.setSizes([820, 560])
        splitter.handle(1).setCursor(Qt.SplitHCursor)
        splitter.handle(1).setToolTip(tr('Ziehen, um die Breite von Suche und Beziehungsansicht zu ändern.'))
        self._update_selected_list_height()
        self.setStatusBar(QStatusBar())
        self.statusBar().showMessage(tr('Bereit'))


    def _change_filter(self, field, value):
        """Update one search criterion and refresh the visible result count."""
        self.proxy.set_criterion(field, value)
        self._update_search_count()
        self._update_enabled()

    def _toggle_search_panel(self, collapsed):
        splitter = self.search_relationship_splitter
        if collapsed and self.search_panel.maximize_button.isChecked():
            self.search_panel.maximize_button.setChecked(False)
        if collapsed:
            self._expanded_search_sizes = splitter.sizes()
        self.search_panel.content_scroll.setVisible(not collapsed)
        self.search_panel.retranslate_toggle()
        if collapsed:
            height = self.search_panel.collapsed_height()
            self.search_panel.setMaximumHeight(height)
            splitter.setSizes([height, max(1, sum(self._expanded_search_sizes) - height)])
        else:
            self.search_panel.setMaximumHeight(16777215)
            self.search_panel.layout().activate()
            splitter.setSizes(getattr(self, '_expanded_search_sizes', [500, 220]))
        self.search_panel.updateGeometry()

    def _maximize_search_panel(self, maximized):
        splitter = self.search_relationship_splitter
        if maximized:
            if self.relationship_group.maximize_button.isChecked():
                self.relationship_group.maximize_button.setChecked(False)
            if self.search_panel.collapse_button.isChecked():
                self.search_panel.collapse_button.setChecked(False)
            self._normal_search_sizes = splitter.sizes()
            self.relationship_group.hide()
        else:
            self.relationship_group.show()
            splitter.setSizes(getattr(self, '_normal_search_sizes', [500, 220]))
        self.search_panel.retranslate_toggle()

    def _maximize_relationship_panel(self, maximized):
        splitter = self.search_relationship_splitter
        if maximized:
            if self.search_panel.maximize_button.isChecked():
                self.search_panel.maximize_button.setChecked(False)
            self._normal_relationship_sizes = splitter.sizes()
            self.search_panel.hide()
        else:
            self.search_panel.show()
            splitter.setSizes(getattr(self, '_normal_relationship_sizes', [500, 220]))
        self.relationship_group.retranslate_toggle()

    def _notes_filter_changed(self, checked):
        self.proxy.notes_only = checked
        self.proxy.invalidateFilter()
        self._update_search_count()
        self._update_enabled()

    def _reset_filters(self):
        """Clear all search fields without triggering four intermediate searches."""
        for edit in self.search_fields.values():
            edit.blockSignals(True)
            edit.clear()
            edit.blockSignals(False)
        self.proxy.criteria = {field: "" for field in self.search_fields}
        self.notes_only_checkbox.blockSignals(True)
        self.notes_only_checkbox.setChecked(False)
        self.notes_only_checkbox.blockSignals(False)
        self.proxy.notes_only = False
        self.proxy.invalidateFilter()
        self._update_search_count()
        self._update_enabled()

    def _update_search_count(self):
        """Show the number of rows currently accepted by the combined filters."""
        if hasattr(self, "proxy") and hasattr(self, "search_count"):
            count = self.proxy.rowCount()
            self.search_count.setText(tr('{0} Treffer', f'{count:,}'))

    def _calculate_search_inbreeding(self):
        if self.doc is None or not self.doc.people or self._search_inbreeding_task is not None:
            return
        document = self.doc
        task = AncestryTask({'kind': 'inbreeding', 'args': (document, tuple(document.people))}, self)
        self._search_inbreeding_task = task
        self._search_inbreeding_tasks.add(task)
        self.search_inbreeding_button.setEnabled(False)
        self.statusBar().showMessage(tr('Inzuchtkoeffizienten werden berechnet …'))

        def finish(values=None, error=None):
            self._search_inbreeding_tasks.discard(task)
            task.deleteLater()
            if self._search_inbreeding_task is not task:
                return
            self._search_inbreeding_task = None
            self.search_inbreeding_button.setEnabled(True)
            if error is not None:
                self.statusBar().showMessage(tr('Berechnung der Inzuchtkoeffizienten fehlgeschlagen: {0}', error), 12000)
            elif values is not None:
                self.model.set_inbreeding(values)
                self.table.setColumnHidden(self.model.INBREEDING_COLUMN, False)
                self.statusBar().showMessage(tr('Inzuchtkoeffizienten für {0} Personen ermittelt.', len(values)), 6000)

        task.succeeded.connect(finish)
        task.failed.connect(lambda error: finish(error=error))
        task.cancelled.connect(finish)
        task.start()

    def _cancel_search_inbreeding(self, *, wait=False):
        if (self._search_inbreeding_task is not None
                and self.statusBar().currentMessage() == tr('Inzuchtkoeffizienten werden berechnet …')):
            self.statusBar().showMessage(tr('Bereit'))
        self._search_inbreeding_task = None
        for task in tuple(self._search_inbreeding_tasks):
            task.cancel()
            if wait:
                task.process.waitForFinished(1000)

    def _active_start_ids(self):
        return tuple(pid for pid in self.selected_ids if not self.start_rules.get(pid, {}).get('paused'))

    def _update_enabled(self):
        loaded = self.doc is not None
        has_current = loaded and self.table.currentIndex().isValid()
        row = self.selected_list.currentRow()
        has_start = 0 <= row < len(self.selected_ids)
        active = self._active_start_ids()
        editable = has_start and self.selected_ids[row] in active
        self.add_button.setEnabled(has_current)
        self.details_button.setEnabled(has_current)
        self.search_inbreeding_button.setEnabled(
            loaded and bool(self.doc.people) and self._search_inbreeding_task is None)
        self.remove_button.setEnabled(has_start)
        self.clear_button.setEnabled(bool(self.selected_ids))
        self.copy_relationships_button.setEnabled(has_start)
        self.pause_start_person_checkbox.setEnabled(has_start)
        self.start_rule_fields.setEnabled(editable)
        self.ancestor_rule_combo.setEnabled(has_start)
        self.ancestor_depth_combo.setEnabled(
            has_start and self.ancestor_rule_combo.currentData() != "none"
        )
        self.descendant_rule_combo.setEnabled(has_start)
        self.descendant_depth_combo.setEnabled(
            has_start and self.descendant_rule_combo.currentData() != "none"
        )
        self.hide_siblings_checkbox.setEnabled(has_start)
        self.apply_all_start_rules_button.setEnabled(loaded and has_start)
        self.reset_all_start_rules_button.setEnabled(loaded and bool(active))
        has_mrca_pair = loaded and len(active) >= 2
        self.start_connections_checkbox.setEnabled(has_mrca_pair)
        self.partner_bridges_checkbox.setEnabled(has_mrca_pair and self.start_connections_checkbox.isChecked())
        self.route_points_combo.setEnabled(self.partner_bridges_checkbox.isEnabled())
        self.mrca_enabled_checkbox.setEnabled(has_mrca_pair)
        self.mrca_mode_combo.setEnabled(has_mrca_pair and self.mrca_enabled_checkbox.isChecked())
        self.mrca_limit_combo.setEnabled(has_mrca_pair and self.mrca_enabled_checkbox.isChecked())
        self.mrca_independent_checkbox.setEnabled(has_mrca_pair and self.mrca_enabled_checkbox.isChecked())
        self.mrca_show_checkbox.setEnabled(has_mrca_pair and self.mrca_enabled_checkbox.isChecked())
        self.mrca_only_common_checkbox.setEnabled(
            has_mrca_pair and self.mrca_enabled_checkbox.isChecked()
        )
        self.spouse_sibling_lines_checkbox.setEnabled(self.always_show_spouses_checkbox.isChecked())
        self.calculate_button.setEnabled(
            loaded and bool(active) and not self._calculation_in_progress
        )
        self._update_mrca_adoption_ui()

    def _current_start_person_changed(self, *_):
        self._refresh_start_person_info()
        self._sync_start_rule_controls()

    def _sync_start_rule_controls(self):
        row = self.selected_list.currentRow()
        has_start = 0 <= row < len(self.selected_ids)
        rules = self.start_rules.get(self.selected_ids[row], _START_RULE_DEFAULTS) if has_start else {}
        with QSignalBlocker(self.pause_start_person_checkbox):
            self.pause_start_person_checkbox.setChecked(rules.get('paused', False))
        with QSignalBlocker(self.hide_siblings_checkbox):
            self.hide_siblings_checkbox.setChecked(rules.get("hide_siblings", False))
        if has_start:
            self.ancestor_rule_combo.blockSignals(True)
            self.ancestor_depth_combo.blockSignals(True)
            self.descendant_rule_combo.blockSignals(True)
            self.ancestor_rule_combo.setCurrentIndex(self.ancestor_rule_combo.findData(rules["ancestors"]))
            self.ancestor_depth_combo.setCurrentIndex(
                self.ancestor_depth_combo.findData(
                    _normalize_start_depth(rules.get("ancestor_depth"))
                )
            )
            self.descendant_rule_combo.setCurrentIndex(self.descendant_rule_combo.findData(rules["descendants"]))
            with QSignalBlocker(self.descendant_depth_combo):
                depth = _normalize_start_depth(rules.get("descendant_depth"))
                self.descendant_depth_combo.setCurrentIndex(self.descendant_depth_combo.findData(depth))
            self.ancestor_rule_combo.blockSignals(False)
            self.ancestor_depth_combo.blockSignals(False)
            self.descendant_rule_combo.blockSignals(False)
        self._update_enabled()

    def _set_start_person_paused(self, paused):
        row = self.selected_list.currentRow()
        if not 0 <= row < len(self.selected_ids):
            return
        pid = self.selected_ids[row]
        rules = self.start_rules.setdefault(pid, dict(_START_RULE_DEFAULTS))
        if paused:
            rules['paused'] = True
        else:
            rules.pop('paused', None)
        self.selected_list.set_person_paused(row, paused)
        self._mark_project_dirty()
        self._current_start_person_changed()

    def _kinship_path_visibility_changed(self, shown):
        if shown:
            self._kinship_navigation_positions.pop(self._kinship_scope, None)
            self._kinship_active_key = _KINSHIP_OVERVIEW
            self._kinship_overview_page = 0
        self._refresh_start_person_info()

    def _change_kinship_generation(self, step):
        if not self._kinship_navigation_keys:
            return
        index = self._kinship_navigation_keys.index(self._kinship_active_key)
        index = max(0, min(len(self._kinship_navigation_keys) - 1, index + step))
        self._set_kinship_key(self._kinship_navigation_keys[index])

    def _set_kinship_key(self, key):
        if key not in self._kinship_navigation_keys:
            return
        touches_overview = _KINSHIP_OVERVIEW in (self._kinship_active_key, key)
        self._kinship_active_key = key
        self._kinship_navigation_positions[self._kinship_scope] = key
        self._refresh_start_person_info()
        if touches_overview:
            self.start_person_info.verticalScrollBar().setValue(0)

    def _open_kinship_overview_link(self, url):
        if self._kinship_active_key != _KINSHIP_OVERVIEW or not self._kinship_navigation_keys:
            return
        if url.scheme() == 'kinship-overview-page' and url.path().isdecimal():
            self._kinship_overview_page = int(url.path())
            self._render_start_person_info()
            self.start_person_info.verticalScrollBar().setValue(0)
            return
        if url.scheme() != 'kinship-connection':
            return
        link = self._kinship_overview_links.get(url.path())
        if link is None:
            return
        other, key = link
        compare = self.kinship_compare_combo
        together = self.kinship_equivalent_checkbox
        pick_pair = compare.currentData() is None and compare.count() > 2
        if pick_pair or together.isChecked():
            with QSignalBlocker(compare), QSignalBlocker(together):
                if pick_pair:
                    compare.setCurrentIndex(compare.findData(other))
                together.setChecked(False)
            self._update_kinship_navigation()
        self._set_kinship_key(key)
        self.start_person_info.verticalScrollBar().setValue(0)

    def _get_kinship_catalog(self, starts):
        key = tuple(sorted(set(starts)))
        work = self._kinship_index.estimate_catalog_work(key, 100001)
        reduced = work > 100000 and not self.kinship_matrix_checkbox.isChecked()
        previous = self._kinship_catalog_modes.get(key, False)
        if ((previous and not reduced) or
                (not previous and reduced and key in self._kinship_catalog_errors)):
            self._kinship_catalog_cache.pop(key, None)
            self._kinship_catalog_errors.pop(key, None)
            self._kinship_display_cache.clear()
        self._kinship_catalog_modes[key] = reduced
        if key in self._kinship_catalog_cache:
            return self._kinship_catalog_cache[key]
        if key in self._kinship_catalog_errors or key in self._kinship_catalog_pending:
            return None
        if self._kinship_index.estimate_catalog_work(key) <= 1000:
            try:
                result = self._kinship_index.connection_catalog(key)
            except Exception as exc:
                self._kinship_catalog_errors[key] = str(exc)
                return None
            self._kinship_catalog_cache[key] = result
            return result
        self._kinship_catalog_pending.add(key)
        self._kinship_catalog_queue.append(key)
        self._start_next_kinship_catalog()
        return None

    def _start_next_kinship_catalog(self):
        if self._kinship_catalog_task is not None or not self._kinship_catalog_queue:
            return
        key = self._kinship_catalog_queue.pop(0)
        epoch = self._kinship_catalog_epoch
        reduced = self._kinship_catalog_modes.get(key, False)
        task = AncestryTask({'kind': 'relationships', 'args': (self.doc, key, reduced)}, self)
        self._kinship_catalog_task = task
        self._kinship_catalog_tasks.add(task)

        def finish(result=None, error=None):
            self._kinship_catalog_tasks.discard(task)
            task.deleteLater()
            if epoch != self._kinship_catalog_epoch:
                return
            self._kinship_catalog_task = None
            self._kinship_catalog_pending.discard(key)
            self._kinship_catalog_modes[key] = reduced
            if error is None:
                self._kinship_catalog_cache[key] = tuple(result)
            else:
                self._kinship_catalog_errors[key] = error
            self._start_next_kinship_catalog()
            self._refresh_start_person_info()

        task.succeeded.connect(lambda result: finish(result))
        task.failed.connect(lambda message: finish(error=message))
        task.cancelled.connect(lambda: finish(error=''))
        task.start()

    def _cancel_kinship_catalogs(self, mark_cancelled=False, wait=False):
        self._kinship_catalog_epoch += 1
        if mark_cancelled:
            self._kinship_catalog_errors.update({key: '' for key in self._kinship_catalog_pending})
        self._kinship_catalog_queue.clear()
        self._kinship_catalog_pending.clear()
        self._kinship_catalog_task = None
        for task in tuple(self._kinship_catalog_tasks):
            task.cancel()
            if wait:
                task.process.waitForFinished(1000)

    def _kinship_search_action(self):
        if any(key in self._kinship_catalog_pending for key in self._kinship_search_keys):
            self._cancel_kinship_catalogs(mark_cancelled=True)
        else:
            for key in self._kinship_search_keys:
                self._kinship_catalog_errors.pop(key, None)
        self._refresh_start_person_info()

    def _kinship_search_message(self, starts):
        key = tuple(sorted(set(starts)))
        if key in self._kinship_catalog_pending:
            return tr('Verbindungen werden gesucht …')
        if key in self._kinship_catalog_errors:
            error = self._kinship_catalog_errors[key]
            return tr('Verbindungssuche fehlgeschlagen: {0}', error) if error else tr('Verbindungssuche abgebrochen.')
        if self._kinship_catalog_cache.get(key) and not self._kinship_view_catalog(starts):
            return tr('Keine Verbindung innerhalb der Ansichtsgrenzen')
        return ''

    def _kinship_graph_link(self, entry, visible, caption):
        visible = tuple(dict.fromkeys(visible))
        identity = (self._kinship_catalog_epoch, entry.starts, entry.ancestors, entry.paths, visible)
        token = hashlib.sha256(repr(identity).encode('utf-8')).hexdigest()
        self._kinship_graph_links[token] = self.doc, entry, visible
        return _KinshipGraphLink(token, caption)

    @staticmethod
    def _kinship_graph_link_html(link):
        return (f'<a href="kinship-graph:{link.token}" title="'
                + html.escape(tr('Erzeugt nur diesen ausgewählten Verbindungsweg als Grafik.'), quote=True)
                + '">' + html.escape(link.caption) + '</a>')

    def _save_kinship_graph_state(self):
        if self._kinship_graph_viewer is not None and self._kinship_graph_key is not None:
            view = self._kinship_graph_viewer.view
            self._kinship_graph_states[self._kinship_graph_key] = (
                view.transform(), view.mapToScene(view.viewport().rect().center()))

    def _return_to_kinship_list(self):
        self._save_kinship_graph_state()
        self.kinship_content_stack.setCurrentIndex(0)

    def _back_from_kinship_graph(self):
        self._return_to_kinship_list()
        self._render_start_person_info()

    def _clear_kinship_graphs(self):
        self.kinship_content_stack.setCurrentIndex(0)
        self._kinship_graph_links.clear()
        self._kinship_graph_cache.clear()
        self._kinship_graph_states.clear()
        if self._kinship_graph_viewer is not None:
            self.kinship_graph_layout.removeWidget(self._kinship_graph_viewer)
            self._kinship_graph_viewer.deleteLater()
        self._kinship_graph_viewer = None
        self._kinship_graph_key = None

    def _open_kinship_graph_link(self, url):
        if url.scheme() != 'kinship-graph':
            return False
        token = url.path()
        record = self._kinship_graph_links.get(token)
        if record is None or record[0] is not self.doc:
            return False
        document, entry, visible = record
        key = entry.ancestors, entry.paths, visible, self.layout_options, language()
        if key not in self._kinship_graph_cache:
            job = None
            try:
                layout = build_connection_layout(document, entry, self.layout_options, visible)
                job = LayoutCalculationDialog(layout, self)
                job.exec()
                if job.cancel_requested:
                    self.statusBar().showMessage(tr('Grafikerstellung abgebrochen. Die Liste bleibt erhalten.'), 6000)
                    return False
                if job.error or job.geometry is None:
                    raise RuntimeError(job.error or tr('Keine Grafik erzeugt.'))
                if self.doc is not document or self._kinship_graph_links.get(token) != record:
                    return False
                self._kinship_graph_cache[key] = layout, job.geometry
            except Exception as exc:
                QMessageBox.critical(self, tr('Verbindungsgrafik'), tr('Grafik konnte nicht erstellt werden: {0}', str(exc)))
                return False
            finally:
                if job is not None:
                    job.deleteLater()
        self._save_kinship_graph_state()
        layout, geometry = self._kinship_graph_cache[key]
        try:
            viewer = LayoutPreviewDialog(layout, geometry, self.kinship_graph_page, embedded=True)
        except Exception as exc:
            QMessageBox.critical(self, tr('Verbindungsgrafik'), tr('Grafik konnte nicht erstellt werden: {0}', str(exc)))
            return False
        if self._kinship_graph_viewer is not None:
            self.kinship_graph_layout.removeWidget(self._kinship_graph_viewer)
            self._kinship_graph_viewer.deleteLater()
        viewer.view.person_clicked.connect(self._kinship_graph_person_details)
        self._kinship_graph_viewer = viewer
        self._kinship_graph_key = key
        self._kinship_adoption_choice = document, entry
        self.kinship_graph_layout.addWidget(viewer, 1)
        names = ' – '.join(self.doc.people[pid].name.replace('/', '').strip() or pid for pid in visible)
        self.kinship_graph_title.setText(self._kinship_connection_caption(entry.starts, entry) + ' · ' + names)
        self.kinship_content_stack.setCurrentIndex(1)
        self._refresh_kinship_inbreeding()
        self._kinship_graph_cache.move_to_end(key)
        while len(self._kinship_graph_cache) > 32:
            expired, _ = self._kinship_graph_cache.popitem(last=False)
            self._kinship_graph_states.pop(expired, None)
        if key in self._kinship_graph_states:
            transform, center = self._kinship_graph_states[key]
            def restore_view():
                if self._kinship_graph_viewer is viewer and self._kinship_graph_key == key:
                    viewer.view.setTransform(transform)
                    viewer.view.centerOn(center)
            QTimer.singleShot(0, restore_view)
        self._update_mrca_adoption_ui()
        return True

    def _kinship_graph_person_details(self, pid):
        if self.doc is not None and pid in self.doc.people:
            PersonDetailDialog(self.doc, self.doc.people[pid], self).exec()

    def _open_large_kinship_graph(self):
        if self._kinship_graph_key not in self._kinship_graph_cache:
            return
        layout, geometry = self._kinship_graph_cache[self._kinship_graph_key]
        dialog = LayoutPreviewDialog(layout, geometry, self)
        dialog.setWindowTitle(tr('Verbindungsgrafik'))
        dialog.view.person_clicked.connect(self._kinship_graph_person_details)
        dialog.exec()
        dialog.deleteLater()

    def _selected_kinship_connections(self, starts):
        if self._kinship_active_key == _KINSHIP_OVERVIEW:
            return ()
        offset, position = self._kinship_active_key
        together = self.kinship_equivalent_checkbox.isChecked()
        return tuple(entry for entry in self._kinship_view_catalog(starts)
                     if entry.offset == offset and (together or entry.position == position))

    def _kinship_view_options(self):
        return (self.kinship_matrix_checkbox.isChecked(), self.kinship_degree_combo.currentData(),
                self.kinship_paths_combo.currentData(),
                self.kinship_level_limit_combo.currentData() if self.kinship_all_checkbox.isChecked() else None)

    def _kinship_view_catalog(self, starts):
        key = tuple(sorted(set(starts)))
        if key not in self._kinship_catalog_cache:
            return ()
        options = self._kinship_view_options()
        cache_key = key, options
        if cache_key not in self._kinship_display_cache:
            self._kinship_display_cache[cache_key] = select_connection_catalog(
                self._kinship_catalog_cache[key], complete=options[0],
                maximum_degree=options[1], paths_per_degree=options[2], maximum_per_level=options[3])
        return self._kinship_display_cache[cache_key]

    def _kinship_connection_caption(self, starts, entry):
        total = len(self._kinship_view_catalog(starts))
        return tr('Verbindung {0} von {1} · {2}', entry.number, total, entry.label)

    @staticmethod
    def _kinship_depth_settings_text(entry):
        # MRCA−n is relative to the youngest connection. The controls on the
        # right instead count actual parent steps from each starting person.
        depth = max(len(path) - 1 for path in entry.paths)
        generation = f'−{depth}'
        if -depth in MRCA_GENERATIONS:
            return tr('Pfadtiefe {0} · Rechts: Auswahlmodus „Alle gemeinsamen Vorfahren“, maximales Gen.-Limit {0}.', generation)
        return tr('Pfadtiefe {0} · Rechts: Auswahlmodus „Alle gemeinsamen Vorfahren“, maximales Gen.-Limit „Alle“. Eine genaue Tiefengrenze {0} ist nicht einstellbar (Auswahl −1 bis −15).', generation)

    def _update_kinship_navigation(self):
        row = self.selected_list.currentRow() if hasattr(self, "selected_list") else -1
        active = self._active_start_ids()
        valid = (self.doc is not None and 0 <= row < len(self.selected_ids)
                 and self.selected_ids[row] in active and self.selected_ids[row] in self.doc.people)
        others = ([p for p in active if p != self.selected_ids[row] and p in self.doc.people]
                  if valid else [])
        comparison = self.kinship_compare_combo.currentData()
        choices = [(tr('Alle'), None)]
        names = [self.doc.people[p].name.replace('/', '').strip() or p for p in others]
        for pid, name in zip(others, names):
            birth_date = ' '.join(self.doc.people[pid].birth_date.split())
            label = name + (f' ({birth_date})' if birth_date else '')
            if names.count(name) > 1:
                label += f' [{pid}]'
            choices.append((label, pid))
        previous = [(self.kinship_compare_combo.itemText(i), self.kinship_compare_combo.itemData(i))
                    for i in range(self.kinship_compare_combo.count())]
        if previous != choices:
            blocker = QSignalBlocker(self.kinship_compare_combo)
            self.kinship_compare_combo.clear()
            for label, pid in choices:
                self.kinship_compare_combo.addItem(label, pid)
            self.kinship_compare_combo.setCurrentIndex(max(0, self.kinship_compare_combo.findData(comparison)))
            del blocker
        enabled = self.show_kinship_path.isChecked() and bool(others)
        together = self.kinship_equivalent_checkbox.isChecked()
        catalogs = []
        self._kinship_search_keys = ()
        if enabled:
            if self._kinship_index is None:
                self._kinship_index = KinshipIndex(self.doc)
            if self.kinship_all_checkbox.isChecked():
                starts = tuple(sorted(active))
                scope = ('all', starts, self._kinship_view_options(), together)
                self._kinship_search_keys = (starts,)
            else:
                comparison = self.kinship_compare_combo.currentData()
                visible = others if comparison is None else [p for p in others if p == comparison]
                pairs = tuple(sorted(tuple(sorted((self.selected_ids[row], other))) for other in visible))
                scope = ('pairs', pairs, self._kinship_view_options(), together)
                self._kinship_search_keys = pairs
            for key in self._kinship_search_keys:
                self._get_kinship_catalog(key)
            catalogs = [self._kinship_view_catalog(key) for key in self._kinship_search_keys]
            keys = tuple(sorted({(entry.offset, 0 if together else entry.position)
                                 for catalog in catalogs for entry in catalog}))
            fallback = (self._kinship_active_key
                        if self._kinship_navigation_keys and self._kinship_scope[:-1] == scope[:-1]
                        else _KINSHIP_OVERVIEW)
            preferred = self._kinship_navigation_positions.get(scope, fallback)
            if together:
                preferred = (preferred[0], 0)
            selected = (0, 0)
            if keys:
                selected = (_KINSHIP_OVERVIEW if preferred == _KINSHIP_OVERVIEW else
                            max((key for key in keys if key <= preferred), default=keys[0]))
            if scope != self._kinship_scope:
                self._kinship_overview_page = 0
            self._kinship_active_key = selected
            self._kinship_navigation_keys = (_KINSHIP_OVERVIEW, *keys) if keys else ()
            self._kinship_scope = scope
            if keys:
                self._kinship_navigation_positions[scope] = selected
            self.kinship_generation_offset = max(0, selected[0])
        else:
            self._kinship_navigation_keys = ()
            if self._kinship_catalog_pending:
                self._cancel_kinship_catalogs()
        keys = self._kinship_navigation_keys
        pending = any(key in self._kinship_catalog_pending for key in self._kinship_search_keys)
        errors = any(key in self._kinship_catalog_errors for key in self._kinship_search_keys)
        position = keys.index(self._kinship_active_key) if keys else -1
        self.kinship_younger_button.setEnabled(enabled and not pending and position > 0)
        self.kinship_older_button.setEnabled(enabled and not pending and 0 <= position < len(keys) - 1)
        self.kinship_overview_button.setEnabled(enabled and not pending and position > 0)
        self.kinship_equivalent_checkbox.setEnabled(enabled)
        self.kinship_matrix_checkbox.setEnabled(enabled)
        self.kinship_level_limit_caption.setEnabled(enabled and self.kinship_all_checkbox.isChecked())
        self.kinship_level_limit_combo.setEnabled(enabled and self.kinship_all_checkbox.isChecked())
        for control in (self.kinship_degree_caption, self.kinship_degree_combo,
                        self.kinship_paths_caption, self.kinship_paths_combo):
            control.setEnabled(enabled and not self.kinship_matrix_checkbox.isChecked())
        self.kinship_all_checkbox.setEnabled(enabled)
        self.kinship_compare_caption.setEnabled(enabled)
        self.kinship_compare_combo.setEnabled(enabled)
        self.kinship_generation_caption.setEnabled(enabled)
        self.kinship_generation_label.setEnabled(enabled)
        self.kinship_connection_counter.setEnabled(enabled)
        self.kinship_show_inbreeding.setEnabled(valid)
        self.kinship_show_dna.setEnabled(valid)
        self.kinship_search_button.setVisible(enabled and (pending or errors))
        self.kinship_search_button.setText(tr('Abbrechen') if pending else tr('Erneut suchen'))
        if pending or errors:
            self.kinship_generation_label.setText('—')
            self.kinship_connection_counter.setText(tr('Verbindungen werden gesucht …') if pending
                else tr('Suche nicht abgeschlossen'))
        elif catalogs and keys:
            if self._kinship_active_key == _KINSHIP_OVERVIEW:
                label = tr('Übersicht')
            elif together:
                label = f'MRCA−{self.kinship_generation_offset}' if self.kinship_generation_offset else 'MRCA'
            else:
                # With All comparison people, some pairs have fewer alternatives.
                labels = (entry.label for catalog in catalogs for entry in catalog
                          if (entry.offset, entry.position) == self._kinship_active_key)
                label = max(labels, key=len)
            self.kinship_generation_label.setText(label)
            self.kinship_connection_counter.setText(tr(
                'Ebene {0} von {1}' if together else 'Verbindung {0} von {1}', position, len(keys) - 1))
        elif enabled:
            self.kinship_generation_label.setText('—')
            limited = any(self._kinship_catalog_cache.get(key) for key in self._kinship_search_keys)
            self.kinship_connection_counter.setText(tr('Keine Verbindung innerhalb der Ansichtsgrenzen')
                                                   if limited else tr('Keine Verbindung'))
        elif not others:
            self.kinship_generation_label.setText('MRCA')
            self.kinship_connection_counter.setText('')

    def _refresh_start_person_info(self):
        self._kinship_adoption_choice = None
        self._return_to_kinship_list()
        self._update_kinship_navigation()
        row = self.selected_list.currentRow()
        self.relative_search_panel.set_context(self.doc,
            self.selected_ids[row] if 0 <= row < len(self.selected_ids) else None)
        self.ancestry_panel.set_context(self.doc,
            self.selected_ids[row] if 0 <= row < len(self.selected_ids) else None)
        self._render_start_person_info()
        self._update_mrca_adoption_ui()

    def _refresh_kinship_inbreeding(self, *_):
        if self.kinship_content_stack.currentIndex() == 0:
            self._render_start_person_info()
            return
        people = ()
        if self.kinship_show_inbreeding.isChecked() and self._kinship_graph_key in self._kinship_graph_cache:
            people = tuple(node.xref for node in self._kinship_graph_cache[self._kinship_graph_key][0].nodes)
        self._kinship_inbreeding.request(self.doc, people)
        self._kinship_inbreeding.render_graph_list(self.kinship_graph_inbreeding, self.doc, people)

    def _kinship_inbreeding_note(self, pid):
        if self.kinship_show_inbreeding.isChecked():
            self._kinship_inbreeding_people.add(pid)
            return self._kinship_inbreeding.caption(pid)
        return ''

    def _kinship_person_label(self, pid):
        label = _connection_person_label(self.doc, pid)
        note = self._kinship_inbreeding_note(pid)
        return f'{label} · {note}' if note else label

    def _show_kinship_info(self, content):
        self.start_person_info.show_info(content)
        self._kinship_inbreeding.request(self.doc, self._kinship_inbreeding_people)

    def _kinship_display_values(self, marked, displayed):
        show_dna = self.kinship_show_dna.isChecked()
        show_partners = self.kinship_show_partners.isChecked()
        if not (show_dna or show_partners):
            self._kinship_coefficients_cache = None
            return {}, {}
        key = self._kinship_index, marked, show_dna, show_partners
        if self._kinship_coefficients_cache is None or self._kinship_coefficients_cache[0] != key:
            self._kinship_coefficients_cache = key, {}, {}
        _, dna, partners = self._kinship_coefficients_cache
        people = dict.fromkeys(pid for pid in displayed if pid in self.doc.people)
        if show_dna and (missing := people.keys() - dna.keys()):
            coefficients = reference_relatedness(self.doc, marked, missing)
            dna.update({pid: coefficients.get(pid) for pid in missing})
        if show_partners and (missing := [pid for pid in people if pid not in partners]):
            partners.update(search_relative_partners(
                self.doc, marked, missing, calculate_dna=show_dna, index=self._kinship_index,
            ))
        partner_rows = {
            other: [
                (
                    html.escape(self._kinship_person_label(partner.person_xref)),
                    self._kinship_partner_relation(marked, partner),
                    *((self._kinship_dna_number(partner.person_xref, marked, partner.dna_relatedness),
                        html.escape(pedigree_percentage(partner.couple_relatedness, include_unit=False)))
                      if show_dna else ()),
                )
                for partner in partners[other]
            ]
            for other in people if show_partners
        }
        numbers = {pid: self._kinship_dna_number(pid, marked, dna[pid]) for pid in people} if show_dna else {}
        return numbers, partner_rows

    @staticmethod
    def _kinship_dna_number(pid, marked, coefficient):
        return '–' if pid == marked else html.escape(pedigree_percentage(coefficient))

    @staticmethod
    def _kinship_dna_text(number):
        return '' if number is None else f"<p>{html.escape(tr('DNA-Gleichheit'))}: {number}</p>"

    def _kinship_partner_relation(self, marked, partner):
        pid = partner.person_xref
        relation = html.escape(describe_relative_partner(
            self._kinship_index, marked, partner, self.doc.people[pid].sex,
        ))
        if partner.connection is None:
            return relation
        link = self._kinship_graph_link(partner.connection, (marked, pid), tr('Grafik anzeigen'))
        return f'<u>{relation}</u> · {self._kinship_graph_link_html(link)}'

    def _kinship_partner_headings(self):
        headings = (tr('Ehepartner'), tr('Verwandtschaft (Partner)'))
        if self.kinship_show_dna.isChecked():
            headings += (tr('DNA-Gleichheit (Partner)'), tr(COUPLE_DNA_HEADER))
        return headings

    def _kinship_partner_columns(self, rows):
        return (tuple('<br>'.join(column) for column in zip(*rows))
                if rows else ('–',) * len(self._kinship_partner_headings()))

    def _kinship_partner_text(self, rows):
        headings = self._kinship_partner_headings()
        return ''.join(
            '<p><b>' + name + '</b><br>' + relation + ''.join(
                f'<br>{html.escape(label)}: {value}' for label, value in zip(headings[2:], metrics)
            ) + '</p>'
            for name, relation, *metrics in rows
        ) or '–'

    def _kinship_with_partner_text(self, person, content, rows):
        if rows is None:
            return content
        return self._kinship_list_table((person, tr('Ehepartner')), [(content, self._kinship_partner_text(rows))],
                                        equal_columns=True)

    def _render_start_person_info(self):
        self._kinship_graph_links.clear()
        self._kinship_overview_links.clear()
        self._kinship_inbreeding_people = set()
        row = self.selected_list.currentRow()
        if self.doc is None or not 0 <= row < len(self.selected_ids):
            self._show_kinship_info("")
            return
        xref = self.selected_ids[row]
        active = self._active_start_ids()
        person = self.doc.people.get(xref)
        if not person:
            self._show_kinship_info(tr('{0} fehlt in dieser GEDCOM-Datei.', f'{html.escape(xref)}'))
            return
        if (self.show_kinship_path.isChecked() and self._kinship_navigation_keys
                and self._kinship_active_key == _KINSHIP_OVERVIEW):
            self._show_kinship_info(self._kinship_overview_html(xref))
            return
        lines = [person.name.replace("/", "").strip(), xref]
        if note := self._kinship_inbreeding_note(xref):
            lines.append(note)
        for label, date, place in ((tr('Geboren'), person.birth_date, person.birth_place),
                                   (tr('Gestorben'), person.death_date, person.death_place)):
            if date or place:
                lines.append(label + ": " + ", ".join(filter(None, (date, place))))
        sections = ["<br>".join(map(html.escape, lines))]
        if xref not in active:
            sections.append('<p>' + html.escape(tr('Temporär deaktiviert')) + '</p>')
        elif len(active) > 1:
            if self._kinship_index is None:
                self._kinship_index = KinshipIndex(self.doc)
            sections.append(tr('<p><b>Beziehungen zur markierten Person</b></p>'))
            comparison = self.kinship_compare_combo.currentData() if self.show_kinship_path.isChecked() else None
            show_all_common = self.show_kinship_path.isChecked() and self.kinship_all_checkbox.isChecked()
            compared = [other for other in active
                        if other != xref and (comparison is None or other == comparison)]
            dna, partner_rows = self._kinship_display_values(xref, compared)
            for other_row, other in enumerate(self.selected_ids):
                if other not in active or other == xref or comparison is not None and other != comparison:
                    continue
                lines = []
                path_start = None
                relative = self.doc.people.get(other)
                if relative:
                    name = relative.name.replace("/", "").strip() or other
                    nearest = self._kinship_index.nearest(xref, other)
                    relation = self._kinship_index.describe(xref, other, relative.sex, nearest)
                    paths_visible = self.show_kinship_path.isChecked()
                    entries = (self._selected_kinship_connections(
                        active if show_all_common else (xref, other)) if paths_visible else ())
                    older_connection = paths_visible and (self._kinship_active_key != (0, 0) or show_all_common)
                    if older_connection:
                        lines.append(_RelationshipInfoLine(name, relation, tr('Jüngste Verbindung'), muted=True))
                        if entries:
                            current = self._kinship_index.describe_path_connection(xref, other, relative.sex, entries[0])
                            lines.append(_RelationshipInfoLine(name, current, tr('Aktuelle Verbindung')))
                    else:
                        current = (self._kinship_index.describe(
                            xref, other, relative.sex, connection=entries[0]) if entries else relation)
                        lines.append(_RelationshipInfoLine(name, current))
                    if note := self._kinship_inbreeding_note(other):
                        lines.append(note)
                    catalog = self._kinship_view_catalog((xref, other))
                    if len(catalog) > 1:
                        lines.append(tr('Gemeinsame Vorfahrengruppen: {0} · Verbindungswege: {1}.',
                            len({entry.ancestors for entry in catalog}), len(catalog)))
                    if self.show_kinship_path.isChecked() and not show_all_common:
                        path_start = len(lines)
                        first, second = (xref, other) if row < other_row else (other, xref)
                        names = [self.doc.people[p].name.replace("/", "").strip() or p
                                 for p in (first, second)]
                        lines.append(" – ".join(names))
                        paths = self._kinship_index.paths_for_connections(first, second, entries)
                        for path_index, (entry, (left, ancestors, right)) in enumerate(zip(entries, paths)):
                            if path_index:
                                lines.append(self.start_person_info.path_separator)
                                lines.append(_RelationshipInfoLine(name, relation, tr('Jüngste Verbindung'), muted=True))
                                current = self._kinship_index.describe_path_connection(xref, other, relative.sex, entry)
                                lines.append(_RelationshipInfoLine(name, current, tr('Aktuelle Verbindung')))
                            lines.append(self._kinship_connection_caption((xref, other), entry))
                            lines.append(self._kinship_depth_settings_text(entry))
                            lines.append(self._kinship_graph_link(entry, (first, second), tr('Grafik dieser Verbindung anzeigen')))
                            lines.append('')
                            if left:
                                lines.append(_KinshipPathSection(names[0], tuple(left)))
                            label = tr('Gemeinsames Vorfahrenpaar') if len(ancestors) == 2 else tr('Gemeinsamer Vorfahr')
                            lines.append(_KinshipPathSection(label, tuple(ancestors), common_ancestors=True))
                            if right:
                                lines.append(_KinshipPathSection(names[1], tuple(right)))
                            lines.append("")
                        if not entries:
                            lines.append(self._kinship_search_message((xref, other)) or tr('Für dieses Personenpaar gibt es an dieser Position keine weitere Verbindung.')
                                         if nearest else
                                         tr('Kein ausweisbarer Weg über gemeinsame biologische Vorfahren.'))
                else:
                    lines.append(tr('{0} → Person fehlt in dieser GEDCOM-Datei', f'{other}'))
                partners = partner_rows.get(other)
                if self.kinship_result_view.currentData() == 'table':
                    sections.append(self._kinship_lines_html(
                        lines, marked=xref, partners=partners, comparison_dna=dna.get(other)))
                else:
                    summary_lines = lines[:path_start]
                    content = self._kinship_lines_html(summary_lines, marked=xref)
                    content += self._kinship_dna_text(dna.get(other))
                    sections.append(self._kinship_with_partner_text(
                        tr('Vergleichsperson:').rstrip(':'), content, partners))
                    if path_start is not None:
                        sections.append(self._kinship_lines_html(lines[path_start:], marked=xref))
                sections.append(self._kinship_pair_rule())
            if show_all_common:
                visible = active if comparison is None else [p for p in active if p in (xref, comparison)]
                sections.append(self._all_common_connections_html(active, visible, xref))
        self._show_kinship_info("".join(sections))

    def _kinship_overview_html(self, marked):
        self._kinship_overview_links.clear()
        comparison = self.kinship_compare_combo.currentData()
        all_common = self.kinship_all_checkbox.isChecked()
        active = self._active_start_ids()
        options = active if comparison is None else (comparison,)
        groups = [(other, self._kinship_view_catalog(active if all_common else (marked, other)))
                  for other in options if other != marked and other in self.doc.people]
        page_size = _KINSHIP_OVERVIEW_PAGE_SIZE
        row_count = sum(len(catalog) for _, catalog in groups)
        pages = max(1, (row_count + page_size - 1) // page_size)
        page = min(self._kinship_overview_page, pages - 1)
        self._kinship_overview_page = page
        first_row, last_row = page * page_size, (page + 1) * page_size
        sections = ['<p><b>' + html.escape(tr('Verbindungsübersicht')) + '</b></p>']
        messages = dict.fromkeys(self._kinship_search_message(key) for key in self._kinship_search_keys)
        sections.extend(f'<p>{html.escape(message)}</p>' for message in messages if message)
        if self.kinship_show_inbreeding.isChecked():
            sections.append('<p>' + html.escape(self._kinship_person_label(marked)) + '</p>')
        if pages > 1:
            navigation = [html.escape(tr('Seite {0} von {1}', page + 1, pages))]
            for destination, caption in ((page - 1, 'Vorherige Seite'), (page + 1, 'Nächste Seite')):
                if 0 <= destination < pages:
                    navigation.append(
                        f'<a href="kinship-overview-page:{destination}">{html.escape(tr(caption))}</a>')
            sections.append('<p>' + ' · '.join(navigation) + '</p>')
        if all_common:
            sections.append('<p><b>' + html.escape(tr('MRCA aller Startpersonen')) + '</b></p>')

        list_view = self.kinship_result_view.currentData() == 'table'
        list_rows = []
        dna, partner_rows = self._kinship_display_values(marked, (other for other, _ in groups))
        group_start = 0
        for other, catalog in groups:
            entries = catalog[max(0, first_row - group_start):max(0, last_row - group_start)]
            group_start += len(catalog)
            dna_cells = (dna[other],) if other in dna else ()
            partner_cells = self._kinship_partner_columns(partner_rows[other]) if other in partner_rows else ()
            if not entries:
                # The comparison person can have a partner even if this pair
                # has no biological connection in the current overview.
                if (other in partner_rows or other in dna) and not catalog and page == 0:
                    name = self._kinship_person_label(other)
                    no_connection = html.escape(tr('Keine Verbindung'))
                    if list_view:
                        list_rows.append((html.escape(name), no_connection, '', *dna_cells, *partner_cells))
                    else:
                        if other not in partner_rows:
                            no_connection = f'<p><b>{html.escape(name)}</b></p>' + no_connection
                        sections.append(self._kinship_with_partner_text(
                            name, no_connection + self._kinship_dna_text(dna.get(other)), partner_rows.get(other)))
                continue
            person = self.doc.people[other]
            name = person.name.replace('/', '').strip() or other
            if note := self._kinship_inbreeding_note(other):
                name += f' · {note}'
            pair_lines = []
            pair_ancestors = []
            for entry in entries:
                token = str(len(self._kinship_overview_links))
                self._kinship_overview_links[token] = (other, (entry.offset, entry.position))
                degree = self._kinship_index.describe_path_connection(marked, other, person.sex, entry)
                link = f'<a href="kinship-connection:{token}">{html.escape(degree)}</a>'
                pair_lines.append(f'{entry.number}. {link}')
                if list_view:
                    names = ' · '.join(html.escape(self._kinship_person_label(pid))
                                       for pid in entry.ancestors)
                    pair_ancestors.append(f'{entry.number}. {names}')
            if list_view:
                list_rows.append((html.escape(name), '<br>'.join(pair_lines), '<br>'.join(pair_ancestors),
                                  *dna_cells, *partner_cells))
            else:
                content = '<p>' + '<br>'.join(pair_lines) + '</p>'
                if other not in partner_rows:
                    content = '<p><b>' + html.escape(name) + '</b></p>' + content
                sections.append(self._kinship_with_partner_text(
                    name, content + self._kinship_dna_text(dna.get(other)), partner_rows.get(other)))
        if list_rows:
            sections.append(self._kinship_list_table(
                (tr('Vergleichsperson:').rstrip(':'), tr('Verwandtschaft'), tr('Gemeinsame Vorfahren'),
                 *((tr('DNA-Gleichheit'),) if dna else ()),
                 *(self._kinship_partner_headings() if partner_rows else ())),
                list_rows, framed=True))
        if not row_count:
            sections.append('<p>' + html.escape(tr('Keine Verbindung')) + '</p>')
        return ''.join(sections)

    def _kinship_lines_html(self, lines, *, marked, partners=None, comparison_dna=None):
        def relation_html(line, include_name=True):
            caption = html.escape(line.caption) + ': ' if line.caption else ''
            name = html.escape(line.name) + ' → ' if include_name else ''
            result = caption + name + '<u>' + html.escape(line.relation) + '</u>'
            return '<span style="color:#808080">' + result + '</span>' if line.muted else result

        def line_html(line):
            if line == self.start_person_info.path_separator:
                return line
            if isinstance(line, _KinshipGraphLink):
                return self._kinship_graph_link_html(line)
            if isinstance(line, _RelationshipInfoLine):
                return relation_html(line)
            return html.escape(line)

        def text_lines(values):
            separator = self.start_person_info.ancestor_separator
            return ''.join(separator if is_rule else '<p>' + '<br>'.join(map(line_html, group)) + '</p>'
                           for is_rule, group in groupby(values, lambda line: line == separator))

        list_view = self.kinship_result_view.currentData() == 'table'
        show_dna = self.kinship_show_dna.isChecked()
        show_partners = self.kinship_show_partners.isChecked()
        detailed_paths = show_partners or show_dna
        section_people = dict.fromkeys(
            pid for section in lines if isinstance(section, _KinshipPathSection)
            and (list_view or not section.common_ancestors)
            for pid in section.people
        )
        dna, path_partners = (self._kinship_display_values(marked, section_people)
                              if detailed_paths else ({}, {}))
        relations = {
            pid: (tr('Bezugsperson selbst') if pid == marked else
                  self._kinship_index.describe(marked, pid, self.doc.people[pid].sex))
            for pid in section_people if list_view
        }

        def people_labels(section):
            return tuple(self._kinship_person_label(pid) for pid in section.people) or (
                tr('Diese Startperson gehört zur gemeinsamen Vorfahrengruppe.'),)

        def table_section(section):
            caption = '' if section.common_ancestors else line_html(section.heading)
            if not section.people:
                return '<p>' + caption + '</p><p>' + html.escape(people_labels(section)[0]) + '</p>'
            columns = [(section.heading if section.common_ancestors else tr('Personen'), 2)]
            if show_partners:
                columns.append((tr('Verwandtschaft (Partner)'), 2))
            columns.append((tr('Verwandtschaft'), 2))
            if show_dna:
                columns.append((tr('DNA-Gleichheit'), 1.25))
            if show_partners:
                columns.append((tr('Ehepartner'), 2))
                if show_dna:
                    columns.extend(zip(self._kinship_partner_headings()[2:], (1.25, 1.25)))
            rows = []
            for pid, name in zip(section.people, people_labels(section)):
                row = [html.escape(name)]
                if show_partners:
                    spouse_name, spouse_relation, *spouse_metrics = self._kinship_partner_columns(path_partners[pid])
                    row.append(spouse_relation)
                row.append(html.escape(relations[pid]))
                if show_dna:
                    row.append(dna[pid])
                if show_partners:
                    row.extend((spouse_name, *spouse_metrics))
                rows.append(row)
            headings, weights = zip(*columns)
            return self._kinship_list_table(headings, rows, framed=True, column_weights=weights, caption=caption)

        def text_section(section):
            rows = []
            for pid, name in zip(section.people, people_labels(section)):
                result = f'<p><b>{html.escape(name)}</b></p>' + self._kinship_dna_text(dna.get(pid))
                rows.append((result, self._kinship_partner_text(path_partners[pid])) if show_partners else (result,))
            headings = (tr('Personen'), tr('Ehepartner')) if show_partners else (tr('Personen'),)
            return ('<p>' + line_html(section.heading) + '</p>'
                    + self._kinship_list_table(headings, rows, equal_columns=show_partners))

        if list_view:
            def group_kind(line):
                return type(line) if isinstance(line, (_KinshipPathSection, _RelationshipInfoLine)) else str

            parts = []
            for kind, group in groupby(lines, group_kind):
                if kind is _KinshipPathSection:
                    parts.extend(table_section(section) for section in group)
                elif kind is _RelationshipInfoLine:
                    extra_columns = self._kinship_partner_columns(partners) if partners is not None else ()
                    dna_cells = (comparison_dna,) if comparison_dna is not None else ()
                    group = tuple(group)
                    parts.append(self._kinship_list_table(
                        (tr('Vergleichsperson:').rstrip(':'), tr('Verwandtschaft'),
                         *((tr('DNA-Gleichheit'),) if dna_cells else ()),
                         *(self._kinship_partner_headings() if extra_columns else ())),
                        [(html.escape(group[0].name),
                          '<br>'.join(relation_html(line, include_name=False) for line in group),
                         *dna_cells, *extra_columns)] if dna_cells or extra_columns else
                        ((html.escape(line.name), relation_html(line, include_name=False)) for line in group),
                        framed=True))
                    partners = None
                    comparison_dna = None
                else:
                    parts.append(text_lines(group))
            return ''.join(parts)

        text, parts = [], []
        for line in lines:
            if not isinstance(line, _KinshipPathSection):
                text.append(line)
                continue
            if detailed_paths and not line.common_ancestors and line.people:
                parts.append(text_lines(text))
                text.clear()
                parts.append(text_section(line))
            elif isinstance(line.heading, _KinshipGraphLink):
                if text and text[-1] == '':
                    text.append(self.start_person_info.path_separator)
                text.extend((line.heading, *people_labels(line), ''))
            elif line.common_ancestors:
                rule = self.start_person_info.ancestor_separator
                text.extend((rule, line.heading + ':', *people_labels(line), rule))
            else:
                text.extend(people_labels(line))
        parts.append(text_lines(text))
        return ''.join(parts)

    @staticmethod
    def _kinship_list_table(headings, rows, *, equal_columns=False, framed=False,
                            column_weights=(), caption=''):
        border = 2 if framed else 1
        layout = ' style="border:2px solid #aeb9c4; border-collapse:collapse; margin-top:4px"' if framed else ''
        rows = tuple(rows)
        column_count = len(headings)
        header_row = int(bool(caption))
        last_row = header_row + len(rows)

        def grid(row, column, span=1):
            if not framed:
                return ''
            # Qt paints collapsed table borders from the cells at the perimeter.
            edges = (row == 0, column + span == column_count, row == last_row, column == 0)
            widths = ' '.join('2px' if edge else '1px' for edge in edges)
            return f' style="border:1px solid #aeb9c4; border-width:{widths}"'

        if column_weights:
            total = sum(column_weights)
            widths = [f' width="{weight * 100 / total:.4f}%"' for weight in column_weights]
        else:
            widths = [' width="50%"' if equal_columns else ''] * column_count
        title = (f'<tr><th align="left" colspan="{column_count}"{grid(0, 0, column_count)}>{caption}</th></tr>'
                 if caption else '')
        header = ''.join(f'<th align="left"{width}{grid(header_row, column)}>{html.escape(label)}</th>'
                         for column, (label, width) in enumerate(zip(headings, widths)))
        body = ''.join('<tr>' + ''.join(f'<td valign="top"{grid(row_number, column)}>{cell}</td>'
                                        for column, cell in enumerate(row)) + '</tr>'
                       for row_number, row in enumerate(rows, header_row + 1))
        return (f'<table width="100%" border="{border}" bordercolor="#aeb9c4" cellspacing="0" cellpadding="5"{layout}>'
                f'<thead>{title}<tr>{header}</tr></thead><tbody>{body}</tbody></table>')

    @staticmethod
    def _kinship_pair_rule():
        return ('<table width="100%" cellspacing="0" cellpadding="0"><tr>'
                '<td height="4" bgcolor="#000000" '
                'style="font-size:1px; line-height:4px;">&#160;</td></tr></table>')

    def _all_common_connections_html(self, active, visible, marked):
        index = self._kinship_index
        # Always calculate from the entire selection; visible only filters branches below.
        entries = self._selected_kinship_connections(active)
        heading = '<p><b>' + html.escape(tr('MRCA aller Startpersonen')) + '</b></p>'
        lines = [tr('Ermittelt für {0} Startpersonen · angezeigte Wege: {1}', len(active), len(visible))]
        if not entries:
            lines.append(self._kinship_search_message(active) or tr('Keine weitere Verbindung aller Startpersonen an dieser Position.')
                         if index.nearest_all(active) else
                         tr('Kein gemeinsamer biologischer Vorfahr aller Startpersonen gefunden.'))
        for number, entry in enumerate(entries):
            ancestors = entry.ancestors
            if number:
                lines.append(self.start_person_info.path_separator)
                for other in visible:
                    if other == marked or other not in self.doc.people:
                        continue
                    person = self.doc.people[other]
                    name = person.name.replace('/', '').strip() or other
                    nearest = index.describe(marked, other, person.sex)
                    current = index.describe_path_connection(marked, other, person.sex, entry)
                    lines.append(_RelationshipInfoLine(name, nearest, tr('Jüngste Verbindung'), muted=True))
                    lines.append(_RelationshipInfoLine(name, current, tr('Aktuelle Verbindung')))
            lines.append(self._kinship_connection_caption(active, entry))
            lines.append(self._kinship_depth_settings_text(entry))
            lines.append(self._kinship_graph_link(entry, visible, tr('Grafik dieser Verbindung anzeigen')))
            lines.append('')
            label = tr('Gemeinsames Vorfahrenpaar') if len(ancestors) == 2 else tr('Gemeinsamer Vorfahr')
            lines.append(_KinshipPathSection(label, tuple(ancestors), common_ancestors=True))
            for start in visible:
                person = self.doc.people.get(start)
                if person is None:
                    continue
                branch_link = self._kinship_graph_link(entry, (start,),
                    tr('Weg zur Startperson {0}:', person.name.replace('/', '').strip() or start))
                branch = tuple(reversed(index.path_for_connection(start, entry)[:-1]))
                lines.append(_KinshipPathSection(branch_link, branch))
        return heading + self._kinship_lines_html(lines, marked=marked) + self._kinship_pair_rule()

    def _mrca_settings_changed(self, *_):
        self.mrca_enabled = self.mrca_enabled_checkbox.isChecked()
        self.mrca_mode = self.mrca_mode_combo.currentData()
        self.mrca_maximum_generation = self.mrca_limit_combo.currentData()
        self.mrca_limit_combo.setEnabled(self.mrca_enabled_checkbox.isEnabled() and self.mrca_enabled)
        self.mrca_mode_combo.setEnabled(self.mrca_enabled_checkbox.isEnabled() and self.mrca_enabled)
        self.mrca_show_connections = self.mrca_show_checkbox.isChecked()
        self.mrca_only_common_to_all = self.mrca_only_common_checkbox.isChecked()
        self.mrca_independent_paths = self.mrca_independent_checkbox.isChecked()
        self.mrca_independent_checkbox.setEnabled(self.mrca_enabled_checkbox.isEnabled() and self.mrca_enabled)
        self.mrca_show_checkbox.setEnabled(
            self.mrca_enabled_checkbox.isEnabled() and self.mrca_enabled
        )
        self.mrca_only_common_checkbox.setEnabled(
            self.mrca_enabled_checkbox.isEnabled() and self.mrca_enabled
        )
        self.layout_options = replace(
            self.layout_options,
            highlight_mrca_connections=self.mrca_show_connections,
        )
        self._mark_project_dirty()
        self._update_mrca_adoption_ui()

    def _start_connections_changed(self, checked):
        self.partner_bridges_checkbox.setEnabled(checked and self.start_connections_checkbox.isEnabled())
        self.route_points_combo.setEnabled(self.partner_bridges_checkbox.isEnabled())
        self._mark_project_dirty()

    def _set_start_connection_options(self, settings):
        for checkbox, key in ((self.start_connections_checkbox, 'start_connections'),
                              (self.partner_bridges_checkbox, 'partner_bridges')):
            with QSignalBlocker(checkbox):
                checkbox.setChecked(bool(settings.get(key, False)))
        points = settings.get('maximum_route_points', 1)
        if points is not None and (type(points) is not int or not 1 <= points <= 30):
            points = 1
        with QSignalBlocker(self.route_points_combo):
            self.route_points_combo.setCurrentIndex(self.route_points_combo.findData(points))

    def _current_kinship_adoption_candidate(self):
        """Resolve one displayed entry without starting an ancestry search."""
        if self.doc is None or not self.show_kinship_path.isChecked():
            return None
        choice = self._kinship_adoption_choice
        if choice and choice[0] is self.doc and any(
                document is self.doc and entry == choice[1]
                for document, entry, visible in self._kinship_graph_links.values()):
            return choice[1]
        if self.kinship_all_checkbox.isChecked():
            entries = self._selected_kinship_connections(self._active_start_ids())
        else:
            row = self.selected_list.currentRow()
            if not 0 <= row < len(self.selected_ids):
                return None
            start = self.selected_ids[row]
            active = self._active_start_ids()
            if start not in active:
                return None
            comparison = self.kinship_compare_combo.currentData()
            entries = tuple(entry for other in active
                            if other != start and (comparison is None or other == comparison)
                            for entry in self._selected_kinship_connections((start, other)))
        return entries[0] if len(entries) == 1 else None

    def _capture_network_rule_state(self):
        return {
            'selected_ids': list(self.selected_ids),
            'start_rules': {pid: dict(self.start_rules.get(pid, _START_RULE_DEFAULTS))
                            for pid in self.selected_ids},
            'siblings': asdict(self.sibling_settings),
            'spouses': asdict(self.spouse_settings),
            'mrca': {'enabled': self.mrca_enabled, 'mode': self.mrca_mode,
                     'maximum_generation': self.mrca_maximum_generation,
                     'show_connections': self.mrca_show_connections,
                     'only_common_to_all': self.mrca_only_common_to_all,
                     'independent_paths': self.mrca_independent_paths,
                     'start_connections': self.start_connections_checkbox.isChecked(),
                     'partner_bridges': self.partner_bridges_checkbox.isChecked(),
                     'maximum_route_points': self.route_points_combo.currentData()},
        }

    def _restore_network_rule_state(self, state):
        """Validate the undo record before changing any live controls."""
        if not isinstance(state, dict):
            raise ValueError('Invalid adoption undo state')
        ids = state['selected_ids']
        if (not isinstance(ids, list) or not ids or any(not isinstance(pid, str)
                or pid not in self.doc.people for pid in ids) or len(set(ids)) != len(ids)):
            raise ValueError('Invalid adoption undo selection')
        siblings = SiblingSettings(**state['siblings'])
        spouses = SpouseSettings(**state['spouses'])
        mrca = state['mrca']
        if any(not isinstance(mrca[key], bool) for key in (
                'enabled', 'show_connections', 'only_common_to_all', 'independent_paths')):
            raise ValueError('Invalid adoption undo flags')
        if any(not isinstance(mrca.get(key, False), bool) for key in ('start_connections', 'partner_bridges')):
            raise ValueError('Invalid adoption undo flags')
        MRCASettings(mrca['mode'], mrca['only_common_to_all'],
                     mrca['independent_paths'], mrca['maximum_generation'])
        rules = {pid: {
            'ancestors': _normalize_start_scope(state['start_rules'][pid]['ancestors'], 'none'),
            'descendants': _normalize_start_scope(state['start_rules'][pid]['descendants'], 'none'),
            'ancestor_depth': _normalize_start_depth(state['start_rules'][pid].get('ancestor_depth')),
            'descendant_depth': _normalize_start_depth(state['start_rules'][pid].get('descendant_depth')),
        } for pid in ids}
        for pid in ids:
            for flag in ('hide_siblings', 'paused'):
                if state['start_rules'][pid].get(flag) is True:
                    rules[pid][flag] = True
        self.start_rules = rules
        self.sibling_settings, self.spouse_settings = siblings, spouses
        for key, value in mrca.items():
            if key in ('enabled', 'mode', 'maximum_generation', 'show_connections',
                       'only_common_to_all', 'independent_paths'):
                setattr(self, 'mrca_' + key, value)
        self._replace_start_selection(ids)
        self._set_start_connection_options(mrca)

    def _replace_start_selection(self, ids):
        """Change the adopted scope atomically, retaining order and the marked person."""
        row = self.selected_list.currentRow()
        marked = self.selected_ids[row] if 0 <= row < len(self.selected_ids) else None
        blocker = QSignalBlocker(self.selected_list)
        self.selected_ids = list(ids)
        self.selected_list.setRowCount(0)
        for pid in ids:
            person = self.doc.people[pid]
            self.selected_list.append_person(pid, person, paused=self.start_rules.get(pid, {}).get('paused', False))
        self.selected_list.setCurrentRow(ids.index(marked) if marked in ids else 0)
        del blocker
        self._update_selected_list_height()
        self._update_import_summary()

    def _sync_network_rule_controls(self):
        checks = (
            (self.mrca_enabled_checkbox, self.mrca_enabled),
            (self.mrca_show_checkbox, self.mrca_show_connections),
            (self.mrca_only_common_checkbox, self.mrca_only_common_to_all),
            (self.mrca_independent_checkbox, self.mrca_independent_paths),
            (self.sibling_own_checkbox, self.sibling_settings.include_own_siblings),
            (self.own_sibling_partners_checkbox, self.sibling_settings.include_own_sibling_partners),
            (self.sibling_ancestor_checkbox, self.sibling_settings.only_selected_ancestors),
            (self.sibling_descendant_partners_checkbox, self.sibling_settings.include_descendant_partners),
            (self.always_show_spouses_checkbox, self.spouse_settings.enabled),
            (self.own_spouses_checkbox, self.spouse_settings.include_own),
            (self.spouse_selected_ancestors_checkbox, self.spouse_settings.only_selected_ancestors),
            (self.spouse_sibling_lines_checkbox, self.spouse_settings.include_sibling_lines),
        )
        combos = (
            (self.mrca_mode_combo, self.mrca_mode),
            (self.mrca_limit_combo, self.mrca_maximum_generation),
            (self.sibling_boundary_combo, self.sibling_settings.generation_boundary),
            (self.sibling_before_combo, self.sibling_settings.before_mode),
            (self.sibling_after_combo, self.sibling_settings.after_mode),
            (self.sibling_always_children_combo, self.sibling_settings.always_children_from_year),
            (self.spouse_limit_combo, self.spouse_settings.generation_limit),
        )
        blockers = [QSignalBlocker(widget) for widget, value in (*checks, *combos)]
        for widget, value in checks:
            widget.setChecked(value)
        for widget, value in combos:
            widget.setCurrentIndex(widget.findData(value))
        del blockers
        self._sync_sibling_boundary_controls()
        self.always_show_spouses = self.spouse_settings.enabled
        self.layout_options = replace(self.layout_options,
            highlight_mrca_connections=self.mrca_show_connections)
        self._current_start_person_changed()
        self._update_enabled()

    def _adopt_current_kinship_connection(self, *_):
        entry = self._current_kinship_adoption_candidate()
        if entry is None or self._calculation_in_progress:
            return
        # A pair chosen from a larger list must not leave the other starts as
        # isolated boxes in the normal network. Undo retains the whole selection.
        starts = tuple(pid for pid in self._active_start_ids() if pid in entry.starts)
        selected = MRCAPathSelection.from_connection(entry, starts)
        self._adopt_mrca_path(selected, starts, self.kinship_all_checkbox.isChecked())

    def _adopt_current_marriage_circle(self, *_):
        circle = self.ancestry_panel.current_circle()
        if (circle is None or self._calculation_in_progress or any(
                self.start_rules.get(pid, {}).get('paused') for pid in circle.pair)):
            return
        try:
            selected = MRCAPathSelection(circle.pair, circle.ancestors, circle.paths,
                                         tr('Heiratskreis'), circle.pair, include_context_partners=True)
            self._adopt_mrca_path(selected, circle.pair, False)
        except ValueError as exc:
            self.statusBar().showMessage(tr('Übernahme fehlgeschlagen: {0}', str(exc)), 10000)

    def _adopt_mrca_path(self, selected, starts, common_to_all):
        calculate_selected_mrca(self.doc, starts, MRCASettings(
            only_common_to_all=common_to_all, selected_connection=selected))
        if self.mrca_selected_connection is None:
            self._mrca_before_adoption = self._capture_network_rule_state()
        self.mrca_selected_connection = None
        paused_rules = {pid: self.start_rules[pid] for pid in self.selected_ids
                        if self.start_rules.get(pid, {}).get('paused')}
        retained = [*starts, *paused_rules]
        self.start_rules = {**paused_rules, **{
            pid: dict(self.start_rules.get(pid, _START_RULE_DEFAULTS), ancestors='none', descendants='none')
            for pid in starts
        }}
        self._replace_start_selection(retained)
        self.sibling_settings = replace(self.sibling_settings,
            before_mode='none', after_mode='none', include_own_siblings=False)
        self.spouse_settings = replace(self.spouse_settings, enabled=False, include_own=False)
        self.mrca_enabled = self.mrca_show_connections = True
        self.mrca_mode = self.mrca_maximum_generation = selected.generation_limit
        self.mrca_only_common_to_all = common_to_all
        self.mrca_independent_paths = False
        self._set_start_connection_options({})
        self.mrca_selected_connection = selected
        self._mrca_adoption_notice = ''
        self._sync_network_rule_controls()
        self._mark_project_dirty()
        self.statusBar().showMessage(tr('Verbindung übernommen. Jetzt Ahnen-Netzwerk berechnen; zusätzliche Regeln können danach ergänzt werden.'), 10000)

    def _clear_mrca_adoption(self, *_):
        if self._calculation_in_progress:
            return
        state = self._mrca_before_adoption
        self.mrca_selected_connection = None
        self._mrca_before_adoption = None
        self._mrca_adoption_notice = ''
        if state is not None:
            try:
                self._restore_network_rule_state(state)
            except (KeyError, TypeError, ValueError):
                self._mrca_adoption_notice = 'Die Übernahme wurde aufgehoben. Die früheren Einstellungen konnten nicht vollständig wiederhergestellt werden.'
        self._sync_network_rule_controls()
        self._mark_project_dirty()

    def _active_mrca_pin(self, active):
        selected = self.mrca_selected_connection
        if selected and set(selected.context_starts or selected.starts) == set(active):
            return selected
        return None

    def _invalidate_mrca_adoption_for_selection_change(self):
        if self.mrca_selected_connection is not None:
            self.mrca_selected_connection = None
            self._mrca_before_adoption = None
            self._mrca_adoption_notice = 'Die Startpersonenauswahl wurde geändert. Die übernommene Verbindung ist aufgehoben; es gelten wieder die normalen MRCA-Einstellungen.'

    def _update_mrca_adoption_ui(self):
        if not hasattr(self, 'mrca_adopt_button'):
            return
        selected = self.mrca_selected_connection
        if selected and not set(selected.context_starts or selected.starts) <= set(self.selected_ids):
            self._invalidate_mrca_adoption_for_selection_change()
            selected = None
        pinned_here = self._active_mrca_pin(self._active_start_ids()) is not None
        available = self._current_kinship_adoption_candidate() is not None
        self.mrca_adopt_button.setEnabled(available and not self._calculation_in_progress)
        circle = self.ancestry_panel.current_circle()
        self.mrca_adopt_circle_button.setEnabled(
            not self._calculation_in_progress and circle is not None
            and not any(self.start_rules.get(pid, {}).get('paused') for pid in circle.pair))
        self.mrca_clear_adoption_button.setVisible(selected is not None)
        self.mrca_clear_adoption_button.setEnabled(not self._calculation_in_progress)
        text = tr(self._mrca_adoption_notice)
        if selected:
            names = ' / '.join(self.doc.people[pid].name.replace('/', '').strip() or pid
                               for pid in selected.ancestors)
            text = tr('Fest übernommen: {0} · {1} · {2} Startpersonen. Andere Regeln ergänzen diese Verbindung.',
                      selected.label, names, len(selected.starts))
            if not pinned_here:
                text = tr('Übernommene Verbindung pausiert: {0} · {1}', selected.label, names)
        self.mrca_adoption_label.setText(text)
        self.mrca_adoption_label.setVisible(bool(text))
        active = self.mrca_enabled_checkbox.isEnabled() and self.mrca_enabled
        for widget in (self.mrca_mode_combo, self.mrca_limit_combo,
                       self.mrca_independent_checkbox, self.mrca_only_common_checkbox):
            widget.setEnabled(active and not pinned_here)

    def _start_rule_combo_changed(self, *_):
        row = self.selected_list.currentRow()
        if not 0 <= row < len(self.selected_ids):
            return
        xref = self.selected_ids[row]
        if self.start_rules.get(xref, {}).get('paused'):
            return
        new_rules = {
            "ancestors": self.ancestor_rule_combo.currentData(),
            "ancestor_depth": self.ancestor_depth_combo.currentData(),
            "descendants": self.descendant_rule_combo.currentData(),
            "descendant_depth": self.descendant_depth_combo.currentData(),
        }
        if self.hide_siblings_checkbox.isChecked():
            new_rules['hide_siblings'] = True
        if self.start_rules.get(xref) == new_rules:
            return
        self.start_rules[xref] = new_rules
        self._mark_project_dirty()
        self._update_enabled()

    def _set_start_rules_for_all(self, rules):
        if self.doc is None or not self.selected_ids:
            return
        changed = False
        for pid in self._active_start_ids():
            values = dict(self.start_rules.get(pid, _START_RULE_DEFAULTS), **rules)
            if self.start_rules.get(pid) != values:
                self.start_rules[pid] = values
                changed = True
        if changed:
            self._mark_project_dirty()
        self._sync_start_rule_controls()

    def _apply_start_rules_to_all(self, *_):
        if (self.doc is None or not 0 <= self.selected_list.currentRow() < len(self.selected_ids)
                or not self.start_rule_fields.isEnabled()):
            return
        self._set_start_rules_for_all({
            'ancestors': self.ancestor_rule_combo.currentData(),
            'ancestor_depth': self.ancestor_depth_combo.currentData(),
            'descendants': self.descendant_rule_combo.currentData(),
            'descendant_depth': self.descendant_depth_combo.currentData(),
        })
        self.statusBar().showMessage(tr('Regeln für {0} Startpersonen übernommen.', len(self._active_start_ids())), 5000)

    def _reset_all_start_rules(self, *_):
        if self.doc is None or not self.start_rule_fields.isEnabled():
            return
        self._set_start_rules_for_all(_START_RULE_DEFAULTS)
        self.statusBar().showMessage(tr('Aktive Startpersonen: Vorfahren und Nachfahren auf „Keine“ zurückgesetzt.'), 5000)

    def _sync_sibling_boundary_controls(self):
        enabled = self.sibling_boundary_combo.currentData() not in ("all", 0)
        self.sibling_before_combo.setEnabled(enabled)
        self.sibling_before_label.setEnabled(enabled)
        self.own_sibling_partners_checkbox.setEnabled(self.sibling_own_checkbox.isChecked())

    def _sibling_settings_changed(self, *_):
        if not hasattr(self, "sibling_boundary_combo"):
            return
        try:
            self.sibling_settings = SiblingSettings(
                self.sibling_boundary_combo.currentData(),
                self.sibling_before_combo.currentData(),
                self.sibling_after_combo.currentData(),
                self.sibling_own_checkbox.isChecked(),
                only_selected_ancestors=self.sibling_ancestor_checkbox.isChecked(),
                include_descendant_partners=self.sibling_descendant_partners_checkbox.isChecked(),
                always_children_from_year=self.sibling_always_children_combo.currentData(),
                include_own_sibling_partners=self.own_sibling_partners_checkbox.isChecked(),
            )
        except ValueError:
            return
        self._sync_sibling_boundary_controls()
        self._mark_project_dirty()

    def _apply_document(self, doc, display_path, selected_ids=None, selected_rules=None,
                        global_settings=None):
        # Invalidate any calculation still running for the previous document.
        self.relative_search_panel.cancel(silent=True)
        self.mrca_selected_connection = None
        self._mrca_before_adoption = None
        self._mrca_adoption_notice = ''
        self._kinship_adoption_choice = None
        self._calculation_token += 1
        self._calculation_in_progress = False
        self._cancel_kinship_catalogs()
        self._kinship_catalog_cache.clear()
        self._kinship_catalog_modes.clear()
        self._kinship_display_cache.clear()
        self._kinship_catalog_errors.clear()
        self._clear_kinship_graphs()
        self._cancel_search_inbreeding()
        column = self.model.INBREEDING_COLUMN
        self.table.setColumnHidden(column, True)
        if self.table.horizontalHeader().sortIndicatorSection() == column:
            self.table.sortByColumn(1, Qt.AscendingOrder)
        self._kinship_inbreeding.request(doc, ())
        self.doc = doc
        self.person_group_panel.set_document(doc)
        self._kinship_index = None
        self.kinship_generation_offset = 0
        self._kinship_navigation_positions.clear()
        self._kinship_navigation_keys = ()
        self._kinship_active_key = (0, 0)
        self._kinship_scope = None
        self._kinship_overview_page = 0
        self.current_path = Path(display_path) if display_path else None
        self.selected_ids = []
        selected_rules = selected_rules if isinstance(selected_rules, dict) else {}
        self.start_rules = {}
        global_settings = global_settings if isinstance(global_settings, dict) else {}
        raw_siblings = global_settings.get("siblings", {})
        if not isinstance(raw_siblings, dict):
            raw_siblings = {}
        try:
            candidate_settings = SiblingSettings(
                raw_siblings.get("generation_boundary", -2),
                raw_siblings.get("before_mode", "none"),
                raw_siblings.get("after_mode", "none"),
                bool(raw_siblings.get("include_own_siblings", False)),
                only_selected_ancestors=bool(raw_siblings.get("only_selected_ancestors", False)),
                include_descendant_partners=bool(raw_siblings.get("include_descendant_partners", False)),
                always_children_from_year=raw_siblings.get("always_children_from_year"),
                include_own_sibling_partners=bool(raw_siblings.get("include_own_sibling_partners", False)),
            )
        except ValueError:
            candidate_settings = SiblingSettings()
        self.sibling_boundary_combo.blockSignals(True)
        self.sibling_before_combo.blockSignals(True)
        self.sibling_after_combo.blockSignals(True)
        self.sibling_always_children_combo.blockSignals(True)
        self.sibling_own_checkbox.blockSignals(True)
        self.own_sibling_partners_checkbox.blockSignals(True)
        self.sibling_ancestor_checkbox.blockSignals(True)
        self.sibling_descendant_partners_checkbox.blockSignals(True)
        self.sibling_boundary_combo.setCurrentIndex(self.sibling_boundary_combo.findData(candidate_settings.generation_boundary))
        self.sibling_before_combo.setCurrentIndex(self.sibling_before_combo.findData(candidate_settings.before_mode))
        self.sibling_after_combo.setCurrentIndex(self.sibling_after_combo.findData(candidate_settings.after_mode))
        self.sibling_always_children_combo.setCurrentIndex(self.sibling_always_children_combo.findData(candidate_settings.always_children_from_year))
        self.sibling_own_checkbox.setChecked(candidate_settings.include_own_siblings)
        self.own_sibling_partners_checkbox.setChecked(candidate_settings.include_own_sibling_partners)
        self.sibling_ancestor_checkbox.setChecked(candidate_settings.only_selected_ancestors)
        self.sibling_descendant_partners_checkbox.setChecked(candidate_settings.include_descendant_partners)
        self.sibling_boundary_combo.blockSignals(False)
        self.sibling_before_combo.blockSignals(False)
        self.sibling_after_combo.blockSignals(False)
        self.sibling_always_children_combo.blockSignals(False)
        self.sibling_own_checkbox.blockSignals(False)
        self.own_sibling_partners_checkbox.blockSignals(False)
        self.sibling_ancestor_checkbox.blockSignals(False)
        self.sibling_descendant_partners_checkbox.blockSignals(False)
        self.sibling_settings = candidate_settings
        self._sync_sibling_boundary_controls()
        raw_mrca = global_settings.get("mrca", {})
        if not isinstance(raw_mrca, dict):
            raw_mrca = {}
        self._set_start_connection_options(raw_mrca)
        self.mrca_enabled = bool(raw_mrca.get("enabled", False))
        self.mrca_mode = raw_mrca.get("mode", "all")
        self.mrca_maximum_generation = raw_mrca.get("maximum_generation", "all")
        if self.mrca_maximum_generation != "all" and self.mrca_maximum_generation not in MRCA_GENERATIONS:
            self.mrca_maximum_generation = "all"
        legacy_sides = not raw_mrca.get("side_lines_merged", False) and any(
            isinstance(selected_rules.get(xref), dict) and selected_rules[xref].get("side_lines", False)
            for xref in selected_ids or [] if xref in doc.people)
        if legacy_sides and not self.mrca_enabled:
            self.mrca_enabled = True
            self.mrca_mode = "all"
            old_limit = raw_siblings.get("generation_boundary_2", "all")
            self.mrca_maximum_generation = old_limit if old_limit in (*MRCA_GENERATIONS, "all") else "all"
        self.mrca_migration_label.setText(
            tr('Die früheren Seitenlinien sind jetzt Teil von MRCA. Die gemeinsame Auswahl gilt für alle Personenpaare.')
            if legacy_sides else "")
        self.mrca_migration_label.setVisible(bool(legacy_sides))
        self.mrca_limit_combo.blockSignals(True)
        self.mrca_limit_combo.setCurrentIndex(self.mrca_limit_combo.findData(self.mrca_maximum_generation))
        self.mrca_limit_combo.blockSignals(False)
        self.mrca_show_connections = bool(raw_mrca.get("show_connections", False))
        self.mrca_only_common_to_all = bool(raw_mrca.get("only_common_to_all", False))
        self.mrca_independent_paths = bool(raw_mrca.get("independent_paths", False))
        self.mrca_independent_checkbox.blockSignals(True)
        self.mrca_independent_checkbox.setChecked(self.mrca_independent_paths)
        self.mrca_independent_checkbox.blockSignals(False)
        if self.mrca_mode not in ("all", "youngest") and self.mrca_mode not in MRCA_GENERATIONS:
            self.mrca_mode = "all"
        self.mrca_enabled_checkbox.blockSignals(True)
        self.mrca_mode_combo.blockSignals(True)
        self.mrca_show_checkbox.blockSignals(True)
        self.mrca_only_common_checkbox.blockSignals(True)
        self.mrca_enabled_checkbox.setChecked(self.mrca_enabled)
        self.mrca_mode_combo.setCurrentIndex(self.mrca_mode_combo.findData(self.mrca_mode))
        self.mrca_show_checkbox.setChecked(self.mrca_show_connections)
        self.mrca_only_common_checkbox.setChecked(self.mrca_only_common_to_all)
        self.mrca_enabled_checkbox.blockSignals(False)
        self.mrca_mode_combo.blockSignals(False)
        self.mrca_show_checkbox.blockSignals(False)
        self.mrca_only_common_checkbox.blockSignals(False)
        legacy_spouses = bool(global_settings.get("always_show_spouses", False))
        raw_spouses = global_settings.get("spouses", {})
        if not isinstance(raw_spouses, dict):
            raw_spouses = {}
        try:
            self.spouse_settings = SpouseSettings(
                bool(raw_spouses.get("enabled", legacy_spouses)),
                bool(raw_spouses.get("include_own", legacy_spouses)),
                bool(raw_spouses.get("only_selected_ancestors", False)),
                raw_spouses.get("generation_limit", "all"),
                include_sibling_lines=bool(raw_spouses.get("include_sibling_lines", False)))
        except ValueError:
            self.spouse_settings = SpouseSettings()
        for control, value in (
                (self.always_show_spouses_checkbox, self.spouse_settings.enabled),
                (self.own_spouses_checkbox, self.spouse_settings.include_own),
                (self.spouse_selected_ancestors_checkbox, self.spouse_settings.only_selected_ancestors),
                (self.spouse_sibling_lines_checkbox, self.spouse_settings.include_sibling_lines)):
            control.blockSignals(True)
            control.setChecked(value)
            control.blockSignals(False)
        self.spouse_limit_combo.blockSignals(True)
        self.spouse_limit_combo.setCurrentIndex(self.spouse_limit_combo.findData(self.spouse_settings.generation_limit))
        self.spouse_limit_combo.blockSignals(False)
        self.always_show_spouses = self.spouse_settings.enabled
        raw_layout = global_settings.get("layout", {})
        if not isinstance(raw_layout, dict):
            raw_layout = {}
        self.layout_line_groups = []
        raw_groups = raw_layout.get("line_groups", [])
        if not isinstance(raw_groups, list):
            raw_groups = []
        for group in raw_groups:
            if not isinstance(group, dict) or group.get("kind") not in {"name", "male"}:
                continue
            raw_members = group.get("members", ())
            if not isinstance(raw_members, (list, tuple, set)):
                raw_members = ()
            members = sorted({xref for xref in raw_members if xref in doc.people})
            self.layout_line_groups.append({
                "id": str(group.get("id", "")),
                "name": str(group.get("name", tr('Linie'))),
                "kind": group["kind"],
                "members": members,
            })
        saved_engine = raw_layout.get("engine")
        # Projects created before the family-grid engine became the default
        # may persist an older renderer that can still abort on dense routes.
        # Migrate those projects once; after saving, deliberate engine choices
        # from the user are preserved on later opens.
        engine_was_migrated = bool(
            global_settings.get("family_grid_engine_migrated", False)
        )
        if not engine_was_migrated:
            saved_engine = _DEFAULT_GUI_LAYOUT_OPTIONS.engine
        if saved_engine not in {"family_grid", "family_grid_fast"}:
            saved_engine = _DEFAULT_GUI_LAYOUT_OPTIONS.engine
        try:
            self.layout_options = LayoutOptions(
                engine=saved_engine,
                adjacent_extra_partners=bool(raw_layout.get("adjacent_extra_partners", _DEFAULT_GUI_LAYOUT_OPTIONS.adjacent_extra_partners)),
                indexed_routing=bool(raw_layout.get("indexed_routing", _DEFAULT_GUI_LAYOUT_OPTIONS.indexed_routing)),
                horizontal_gap=float(raw_layout.get("horizontal_gap", 24.0)),
                vertical_gap=float(raw_layout.get("vertical_gap", 48.0)),
                vertical_object_clearance=float(raw_layout.get("vertical_object_clearance", 12.0)),
                parallel_line_spacing=float(raw_layout.get("parallel_line_spacing", 8.0)),
                minimum_generation_gap=float(raw_layout.get("minimum_generation_gap", 14.0)),
                maximum_generation_gap=float(raw_layout.get("maximum_generation_gap", 40.0)),
                node_scale=float(raw_layout.get("node_scale", 1.0)),
                font_ratio=float(raw_layout.get("font_ratio", 1.0)),
                junction_point_diameter=float(raw_layout.get("junction_point_diameter", 4.4)),
                child_edge_color=str(raw_layout.get("child_edge_color", "#607487")),
                child_edge_width=float(raw_layout.get("child_edge_width", 1.4)),
                partner_edge_color=str(raw_layout.get("partner_edge_color", "#7b5aa6")),
                partner_edge_width=float(raw_layout.get("partner_edge_width", 1.4)),
                mrca_edge_color=str(raw_layout.get("mrca_edge_color", "#d00000")),
                start_node_fill=str(raw_layout.get("start_node_fill", "#dceafa")),
                mrca_node_fill=str(raw_layout.get("mrca_node_fill", "#fff2cc")),
                female_node_fill=str(raw_layout.get("female_node_fill", "#f4f6f8")),
                male_node_fill=str(raw_layout.get("male_node_fill", "#f4f6f8")),
                neutral_node_fill=str(raw_layout.get("neutral_node_fill", "#f4f6f8")),
                dash_unmarried_partnerships=bool(raw_layout.get("dash_unmarried_partnerships", False)),
                debug_info=bool(raw_layout.get("debug_info", _DEFAULT_GUI_LAYOUT_OPTIONS.debug_info)),
            )
        except (TypeError, ValueError):
            self.layout_options = _DEFAULT_GUI_LAYOUT_OPTIONS
        self.layout_options = replace(
            self.layout_options,
            highlight_mrca_connections=self.mrca_show_connections,
        )
        self.fast_layout_action.blockSignals(True)
        self.fast_layout_action.setChecked(
            self.layout_options.engine == "family_grid_fast"
        )
        self.fast_layout_action.blockSignals(False)
        blocker = QSignalBlocker(self.indexed_routing_action)
        self.indexed_routing_action.setChecked(self.layout_options.indexed_routing)
        del blocker
        self.adjacent_partners_action.blockSignals(True)
        self.adjacent_partners_action.setChecked(self.layout_options.adjacent_extra_partners)
        self.adjacent_partners_action.blockSignals(False)
        self.unmarried_dashed_checkbox.blockSignals(True)
        self.unmarried_dashed_checkbox.setChecked(self.layout_options.dash_unmarried_partnerships)
        self.unmarried_dashed_checkbox.blockSignals(False)
        self.debug_info_action.blockSignals(True)
        self.debug_info_action.setChecked(self.layout_options.debug_info)
        self.debug_info_action.blockSignals(False)
        self.selected_list.setRowCount(0)
        excluded_ids = excluded_person_xrefs(doc)
        self.model.set_people(
            (person for xref, person in doc.people.items() if xref not in excluded_ids),
            doc.records)
        self._reset_filters()
        self._update_search_count()
        self.file_label.setText(str(self.current_path) if self.current_path else tr('Projektquelle'))
        for xref in selected_ids or []:
            self.selected_ids.append(xref)
            raw_rules = selected_rules.get(xref, {})
            if not isinstance(raw_rules, dict):
                raw_rules = {}
            self.start_rules[xref] = {
                "ancestors": _normalize_start_scope(
                    raw_rules.get("ancestors"), _START_RULE_DEFAULTS["ancestors"]),
                "ancestor_depth": _normalize_start_depth(
                    raw_rules.get("ancestor_depth", "all")),
                "descendant_depth": _normalize_start_depth(raw_rules.get("descendant_depth")),
                "descendants": _normalize_start_scope(
                    raw_rules.get("descendants"), _START_RULE_DEFAULTS["descendants"]),
            }
            for flag in ("hide_siblings", "paused"):
                if raw_rules.get(flag) is True:
                    self.start_rules[xref][flag] = True
            person = doc.people.get(xref)
            self.selected_list.append_person(xref, person, paused=self.start_rules[xref].get('paused', False))
        self._update_import_summary()
        if raw_mrca.get('selected_connection') is not None:
            try:
                pin = MRCAPathSelection.from_dict(raw_mrca['selected_connection'])
                pin_starts = pin.context_starts or pin.starts
                if not set(pin_starts) <= set(self.selected_ids):
                    raise ValueError('Saved MRCA start missing from selection')
                calculate_selected_mrca(doc, pin_starts, MRCASettings(
                    only_common_to_all=self.mrca_only_common_to_all, selected_connection=pin))
                self.mrca_selected_connection = pin
                self._mrca_before_adoption = raw_mrca.get('before_adoption')
            except (TypeError, ValueError):
                self._mrca_adoption_notice = 'Die gespeicherte MRCA-Verbindung passt nicht mehr zur GEDCOM-Datei oder Startpersonenauswahl. Sie wurde aufgehoben; bitte die gewünschte Verbindung erneut übernehmen.'
        self.selected_list.setCurrentRow(0 if self.selected_ids else -1)
        self._project_dirty = False
        self._update_project_actions()
        self._update_enabled()

    def _update_import_summary(self):
        if self.doc is None:
            return
        doc = self.doc
        excluded_count = len(excluded_person_xrefs(doc))
        text = (
            tr('GEDCOM-Version: {0} · Ausgewählte Personen: {1} · {2} Personen ({3} verwendbar, {4} Hilfspersonen ignoriert) · {5} Familien · {6} Notizen · {7} Medien · Zeichensatz: {8} · {9} Importhinweise', f"{doc.version or tr('nicht angegeben')}", f'{len(self.selected_ids)}', f'{len(doc.people):,}', f'{len(doc.people) - excluded_count:,}', f'{excluded_count:,}', f'{len(doc.families):,}', f'{len(doc.notes):,}', f'{len(doc.media):,}', f"{doc.charset or tr('nicht angegeben')}", f'{len(doc.diagnostics):,}')
        )
        self.summary_label.setText(text)
        self.summary_label.setToolTip(text)

    def calculate_start_rules(self, *_):
        active = self._active_start_ids()
        if self.doc is None or not active or self._calculation_in_progress:
            return
        rules = []
        for xref in active:
            values = self.start_rules.get(xref, _START_RULE_DEFAULTS)
            descendant_depth = _normalize_start_depth(values.get("descendant_depth"))
            rules.append(StartPersonRules(
                xref,
                _engine_scope(values["ancestors"]),
                _engine_scope(values["descendants"]),
                None if _normalize_start_depth(
                    values.get("ancestor_depth", "all")) == "all"
                else int(values["ancestor_depth"]),
                hide_siblings=values.get("hide_siblings", False),
                descendant_depth=None if descendant_depth == "all" else descendant_depth,
            ))
        self._calculation_token += 1
        token = self._calculation_token
        self._calculation_in_progress = True
        worker = CalculationWorker(
            token, self.doc, rules, self.sibling_settings,
            MRCASettings(self.mrca_mode, self.mrca_only_common_to_all,
                         self.mrca_independent_paths, self.mrca_maximum_generation,
                         self._active_mrca_pin(active))
            if self.mrca_enabled and len(active) >= 2 else None,
            self.always_show_spouses,
            spouse_settings=self.spouse_settings,
            start_connections=self.start_connections_checkbox.isChecked() and len(active) >= 2,
            partner_bridges=self.partner_bridges_checkbox.isChecked(),
            maximum_route_points=self.route_points_combo.currentData(),
        )
        worker.signals.completed.connect(self._calculation_completed)
        worker.signals.failed.connect(self._calculation_failed)
        self._calculation_workers[token] = worker
        self.calculate_button.setEnabled(False)
        self._update_mrca_adoption_ui()
        self.statusBar().showMessage(tr('Berechnung läuft im Hintergrund …'))
        self._thread_pool.start(worker)

    def _calculation_completed(self, token, payload):
        worker = self._calculation_workers.pop(token, None)
        if token != self._calculation_token:
            return
        self._calculation_in_progress = False
        self._update_enabled()
        self.statusBar().showMessage(tr('Berechnung abgeschlossen.'), 5000)
        (result, sibling_result, side_line_result, mrca_result, spouse_result,
         calculation_report) = payload
        report_factory = None
        if worker is not None:
            # Render from the captured calculation inputs, even if the language
            # changed while the background calculation was finishing.
            report_factory = lambda: _build_calculation_debug_report(
                worker.document, worker.rules, result, sibling_result, side_line_result,
                mrca_result, spouse_result, worker.sibling_settings, worker.mrca_settings,
                worker.always_show_spouses, worker.spouse_settings)
            calculation_report = report_factory()
        if (mrca_result is not None and mrca_result.only_common_to_all
                and not mrca_result.common_to_all_ancestor_xrefs):
            QMessageBox.information(
                self, tr('Kein Vorfahr für alle Startpersonen gemeinsam'),
                tr('Für alle ausgewählten Startpersonen wurde kein gemeinsamer Vorfahr gefunden. Die paarweisen MRCA-Verbindungen bleiben in der Darstellung erhalten, es wird jedoch keine davon rot hervorgehoben.'),
            )
        self._display_calculation_results(
            result, sibling_result, side_line_result, mrca_result, spouse_result,
            calculation_report,
        )
        if self.layout_options.debug_info:
            self.calculation_debug_dialog = LayoutDebugInfoDialog(
                calculation_report, self,
                title=tr('Berechnungs-Debuginfo / Layout-Eingabe'),
                report_factory=report_factory,
            )
            self.calculation_debug_dialog.show()

    def _calculation_failed(self, token, message):
        self._calculation_workers.pop(token, None)
        if token != self._calculation_token:
            return
        self._calculation_in_progress = False
        self._update_enabled()
        QMessageBox.critical(self, tr('Berechnung fehlgeschlagen'), message)

    def _display_calculation_results(self, result, sibling_result,
                                     side_line_result, mrca_result, spouse_result=None,
                                     calculation_report=""):
        combined_people = result.people | sibling_result.people | side_line_result.people
        combined_edges = result.edges | sibling_result.parent_edges | side_line_result.edges
        if mrca_result is not None:
            combined_people |= mrca_result.people
            combined_edges |= mrca_result.edges
        if spouse_result is not None:
            combined_people |= spouse_result.people
        lines = [tr('Gesamtergebnis: {0} Personen, {1} Eltern-Kind-Kanten', f'{len(combined_people):,}', f'{len(combined_edges):,}')]
        if mrca_result is not None:
            candidate_count = sum(len(pair.connections) for pair in mrca_result.pairs.values())
            lines.append(tr('MRCA-Verbindungen ({0}): {1}', f'{self.mrca_mode}', f'{candidate_count}'))
        if spouse_result is not None:
            lines.append(tr('Ehe-/Partnerschaftsverbindungen: {0}', f'{len(spouse_result.partner_edges)}'))
        for xref, item in result.start_results.items():
            person = self.doc.people.get(xref)
            label = person.name if person else xref
            sibling_item = sibling_result.start_results.get(xref)
            start_people = item.people | (sibling_item.people if sibling_item else set())
            start_edges = item.edges | (sibling_item.parent_edges if sibling_item else set())
            start_people |= side_line_result.per_start_people.get(xref, set())
            start_edges |= side_line_result.per_start_edges.get(xref, set())
            if mrca_result is not None:
                start_people |= mrca_result.per_start_people.get(xref, set())
                start_edges |= mrca_result.per_start_edges.get(xref, set())
            lines.append(tr('{0} [{1}]: {2} Personen, {3} Kanten', f'{label}', f'{xref}', f'{len(start_people):,}', f'{len(start_edges):,}'))
            if item.missing_references:
                lines.append(tr('  Start-ID nicht gefunden: ') + ", ".join(item.missing_references))
            if item.excluded_references:
                lines.append(tr('  Synthetische Start-ID ausgeschlossen: ') + ", ".join(item.excluded_references))
        CalculationResultsDialog(
            self.doc, result, sibling_result, side_line_result, "\n".join(lines), self,
            mrca=mrca_result,
            line_groups=self.layout_line_groups,
            layout_options=self.layout_options,
            spouses=spouse_result,
            calculation_report=calculation_report,
        ).exec()

    def _always_show_spouses_changed(self, *_):
        self.always_show_spouses = self.always_show_spouses_checkbox.isChecked()
        self.spouse_sibling_lines_checkbox.setEnabled(self.always_show_spouses)
        self.spouse_settings = SpouseSettings(
            self.always_show_spouses,
            self.own_spouses_checkbox.isChecked(),
            self.spouse_selected_ancestors_checkbox.isChecked(),
            self.spouse_limit_combo.currentData(),
            include_sibling_lines=self.spouse_sibling_lines_checkbox.isChecked())
        self._mark_project_dirty()

    def _unmarried_dashed_changed(self, enabled):
        self.layout_options = replace(
            self.layout_options, dash_unmarried_partnerships=bool(enabled)
        )
        self._mark_project_dirty()

    def _debug_info_changed(self, enabled):
        self.layout_options = replace(
            self.layout_options, debug_info=bool(enabled)
        )
        self._mark_project_dirty()

    def _adjacent_partners_changed(self, checked):
        self.layout_options = replace(self.layout_options, adjacent_extra_partners=checked)
        self._mark_project_dirty()

    def _fast_layout_changed(self, checked):
        engine = "family_grid_fast" if checked else "family_grid"
        self.layout_options = replace(self.layout_options, engine=engine)
        self._mark_project_dirty()

    def _indexed_routing_changed(self, checked):
        self.layout_options = replace(self.layout_options, indexed_routing=checked)
        self._mark_project_dirty()

    def edit_layout_spacing(self):
        dialog = LayoutSpacingDialog(self.layout_options, self)
        if dialog.exec() == QDialog.Accepted:
            self.layout_options = replace(
                self.layout_options,
                vertical_object_clearance=dialog.object_clearance.value(),
                parallel_line_spacing=dialog.parallel_spacing.value(),
                vertical_gap=dialog.vertical_gap.value(),
                minimum_generation_gap=dialog.minimum_generation_gap.value(),
                maximum_generation_gap=dialog.maximum_generation_gap.value(),
            )
            self._mark_project_dirty()

    def edit_graphic_settings(self):
        dialog = GraphicSettingsDialog(self.layout_options, self)
        if dialog.exec() == QDialog.Accepted:
            changes = {
                "node_scale": dialog.node_scale.value(),
                "font_ratio": dialog.font_ratio.value(),
                "junction_point_diameter": dialog.junction_point_diameter.value(),
                "child_edge_width": dialog.child_edge_width.value(),
                "partner_edge_width": dialog.partner_edge_width.value(),
            }
            changes.update({field: button.color
                            for field, button in dialog.colors.items()})
            self.layout_options = replace(self.layout_options, **changes)
            self._mark_project_dirty()

    def _update_project_actions(self):
        has_project = self.project_manager is not None
        if hasattr(self, "save_project_action"):
            self.save_project_action.setEnabled(has_project)
            self.backup_project_action.setEnabled(has_project)
            self.backup_dir_action.setEnabled(has_project)
            self.source_check_action.setEnabled(has_project)
        if has_project:
            self.setWindowTitle(tr('Ahnen-Netz-Betrachter – {0}', f'{self.project_manager.project_name}'))
        else:
            self.setWindowTitle(tr('Ahnen-Netz-Betrachter'))

    def _confirm_project_switch(self):
        if self.project_manager is None or not self._project_dirty:
            return True
        box = QMessageBox(self)
        box.setWindowTitle(tr('Ungespeicherte Projektänderungen'))
        box.setText(tr('Das aktuelle Projekt enthält ungespeicherte Änderungen.'))
        save_button = box.addButton(tr('Speichern'), QMessageBox.AcceptRole)
        discard_button = box.addButton(tr('Verwerfen'), QMessageBox.DestructiveRole)
        cancel_button = box.addButton(tr('Abbrechen'), QMessageBox.RejectRole)
        box.exec()
        clicked = box.clickedButton()
        if clicked == cancel_button:
            return False
        if clicked == save_button:
            try:
                self.save_project(show_message=False)
            except Exception as exc:
                QMessageBox.critical(self, tr('Speichern fehlgeschlagen'), str(exc))
                return False
        return clicked in (save_button, discard_button)

    def _mark_project_dirty(self):
        if self.project_manager is not None:
            self._project_dirty = True
            self.statusBar().showMessage(tr('Projektänderungen noch nicht gespeichert'), 4000)

    def _autosave_project_state(self):
        if self.project_manager is not None and self._project_dirty:
            try:
                self.save_project(show_message=False)
            except Exception as exc:
                self.statusBar().showMessage(tr('Automatisches Speichern / Sichern fehlgeschlagen: {0}', f'{exc}'), 10000)

    def _maybe_daily_backup(self):
        if self.project_manager is None:
            return
        from datetime import datetime, timedelta, timezone
        last = self.project_manager.manifest.get("backup", {}).get("last_backup_at")
        if last:
            try:
                last_time = datetime.fromisoformat(last)
            except ValueError:
                last_time = datetime.min.replace(tzinfo=timezone.utc)
        else:
            last_time = datetime.min.replace(tzinfo=timezone.utc)
        interval = max(1, int(self.project_manager.manifest.get("backup", {}).get("interval_days", 1)))
        if datetime.now(timezone.utc) - last_time >= timedelta(days=interval):
            self.project_manager.create_backup()
            self.statusBar().showMessage(tr('Tägliche Projektsicherung erstellt.'), 6000)

    def create_project_from_gedcom(self):
        gedcom_path, _ = QFileDialog.getOpenFileName(
            self, tr('GEDCOM-Quelldatei für neues Projekt auswählen'), str(Path.home()),
            tr('GEDCOM-Dateien (*.ged *.gedcom);;Alle Dateien (*)'))
        if not gedcom_path:
            return
        try:
            # Validate/import before creating any project files.
            import_gedcom(gedcom_path)
        except Exception as exc:
            QMessageBox.critical(self, tr('GEDCOM-Import fehlgeschlagen'), str(exc))
            return
        project_dir = QFileDialog.getExistingDirectory(
            self, tr('Leeren Ordner für das neue Projekt auswählen'), str(Path.home()))
        if not project_dir:
            return
        if not self._confirm_project_switch():
            return
        try:
            manager = ProjectManager.create(project_dir, gedcom_path, Path(project_dir).name)
            doc = import_gedcom(manager.archived_source_path)
        except Exception as exc:
            QMessageBox.critical(self, tr('Projekt konnte nicht erstellt werden'), str(exc))
            return
        self.project_manager = manager
        self._remember_project_file(manager.project_file)
        self._apply_document(doc, manager.active_source.get("external_path", gedcom_path))
        self.statusBar().showMessage(tr('Projekt erstellt: {0}', f'{manager.project_file}'), 8000)

    def open_project(self):
        project_file, _ = QFileDialog.getOpenFileName(
            self, tr('Projekt öffnen'), str(Path.home()), tr('Stammbaum-Projekte (*.projekt.json);;JSON-Dateien (*.json)'))
        if not project_file:
            return
        self.open_project_file(project_file)

    def _last_project_settings(self):
        return QSettings("Ahnentafel-Generator", "Ahnentafel-Generator")

    def _update_last_project_action(self):
        action = getattr(self, "open_last_project_action", None)
        if action is None:
            return
        last_project = self._last_project_settings().value("last_project_file", "", str)
        action.setEnabled(bool(last_project))
        action.setToolTip(last_project or tr('Es wurde noch kein Projekt geöffnet.'))

    def _remember_project_file(self, project_file):
        settings = self._last_project_settings()
        settings.setValue("last_project_file", str(Path(project_file).resolve()))
        settings.sync()
        self._update_last_project_action()

    def open_last_project(self):
        last_project = self._last_project_settings().value("last_project_file", "", str)
        if not last_project:
            QMessageBox.information(self, tr('Kein letztes Projekt'),
                                    tr('Es wurde noch kein Projekt geöffnet.'))
            return
        if not Path(last_project).is_file():
            QMessageBox.warning(
                self, tr('Letztes Projekt nicht gefunden'),
                tr('Die zuletzt geöffnete Projektdatei ist nicht mehr vorhanden:\n\n{0}', f'{last_project}'),
            )
            return
        self.open_project_file(last_project)

    def save_project(self, checked=False, show_message=True, check_daily_backup=True):
        if self.project_manager is None:
            return
        had_changes = self._project_dirty
        previous_global = {}
        manifest = getattr(self.project_manager, "manifest", {})
        if isinstance(manifest, dict):
            state = manifest.get("state", {})
            saved_global = state.get("global_settings", {}) if isinstance(state, dict) else {}
            if isinstance(saved_global, dict):
                previous_global = dict(saved_global)
        previous_global["siblings"] = {
            "generation_boundary": self.sibling_settings.generation_boundary,
            "before_mode": self.sibling_settings.before_mode,
            "after_mode": self.sibling_settings.after_mode,
            "include_own_siblings": self.sibling_settings.include_own_siblings,
            "include_own_sibling_partners": self.sibling_settings.include_own_sibling_partners,
            "only_selected_ancestors": self.sibling_settings.only_selected_ancestors,
            "include_descendant_partners": self.sibling_settings.include_descendant_partners,
            "always_children_from_year": self.sibling_settings.always_children_from_year,
        }
        previous_global["mrca"] = {
            "enabled": self.mrca_enabled,
            "mode": self.mrca_mode,
            "show_connections": self.mrca_show_connections,
            "only_common_to_all": self.mrca_only_common_to_all,
            "independent_paths": self.mrca_independent_paths,
            "maximum_generation": self.mrca_maximum_generation,
            "side_lines_merged": True,
            "start_connections": self.start_connections_checkbox.isChecked(),
            "partner_bridges": self.partner_bridges_checkbox.isChecked(),
            "maximum_route_points": self.route_points_combo.currentData(),
        }
        if self.mrca_selected_connection is not None:
            previous_global['mrca']['selected_connection'] = self.mrca_selected_connection.to_dict()
            previous_global['mrca']['before_adoption'] = self._mrca_before_adoption
        previous_global["always_show_spouses"] = self.always_show_spouses
        previous_global["spouses"] = {
            "enabled": self.spouse_settings.enabled,
            "include_own": self.spouse_settings.include_own,
            "only_selected_ancestors": self.spouse_settings.only_selected_ancestors,
            "generation_limit": self.spouse_settings.generation_limit,
            "include_sibling_lines": self.spouse_settings.include_sibling_lines,
        }
        previous_global["family_grid_engine_migrated"] = True
        previous_global["layout"] = {
            "engine": self.layout_options.engine,
            "horizontal_gap": self.layout_options.horizontal_gap,
            "vertical_gap": self.layout_options.vertical_gap,
            "vertical_object_clearance": self.layout_options.vertical_object_clearance,
            "parallel_line_spacing": self.layout_options.parallel_line_spacing,
            "minimum_generation_gap": self.layout_options.minimum_generation_gap,
            "maximum_generation_gap": self.layout_options.maximum_generation_gap,
            "node_scale": self.layout_options.node_scale,
            "font_ratio": self.layout_options.font_ratio,
            "junction_point_diameter": self.layout_options.junction_point_diameter,
            "child_edge_color": self.layout_options.child_edge_color,
            "child_edge_width": self.layout_options.child_edge_width,
            "partner_edge_color": self.layout_options.partner_edge_color,
            "partner_edge_width": self.layout_options.partner_edge_width,
            "mrca_edge_color": self.layout_options.mrca_edge_color,
            "start_node_fill": self.layout_options.start_node_fill,
            "mrca_node_fill": self.layout_options.mrca_node_fill,
            "female_node_fill": self.layout_options.female_node_fill,
            "male_node_fill": self.layout_options.male_node_fill,
            "neutral_node_fill": self.layout_options.neutral_node_fill,
            "dash_unmarried_partnerships": self.layout_options.dash_unmarried_partnerships,
            "debug_info": self.layout_options.debug_info,
            "adjacent_extra_partners": self.layout_options.adjacent_extra_partners,
            "indexed_routing": self.layout_options.indexed_routing,
            "line_groups": [dict(group, members=list(group.get("members", ())))
                            for group in self.layout_line_groups],
        }
        self.project_manager.update_state(
            start_person_ids=list(self.selected_ids),
            start_person_rules={xref: dict(self.start_rules.get(xref, _START_RULE_DEFAULTS))
                                for xref in self.selected_ids},
            global_settings=previous_global,
        )
        self._project_dirty = False
        if had_changes and check_daily_backup:
            self._maybe_daily_backup()
        if show_message:
            self.statusBar().showMessage(tr('Projekt gespeichert.'), 4000)

    def choose_backup_directory(self):
        if self.project_manager is None:
            return
        current = Path(self.project_manager.manifest.get("backup", {}).get("directory", "backups"))
        if not current.is_absolute():
            current = self.project_manager.root / current
        start = str(current if current.is_dir() else self.project_manager.root)
        directory = QFileDialog.getExistingDirectory(self, tr('Sicherungsordner auswählen'), start)
        if not directory:
            return
        try:
            self.project_manager.set_backup_directory(directory)
        except Exception as exc:
            QMessageBox.critical(self, tr('Sicherungsordner konnte nicht übernommen werden'), str(exc))
            return
        self.statusBar().showMessage(tr('Sicherungsordner festgelegt: {0}', f'{directory}'), 6000)

    def restore_project_backup(self):
        backup_file, _ = QFileDialog.getOpenFileName(
            self, tr('Projektsicherung auswählen'), str(Path.home()), tr('ZIP-Sicherungen (*.zip)'))
        if not backup_file:
            return
        destination = QFileDialog.getExistingDirectory(
            self, tr('Leeren Zielordner für die Wiederherstellung auswählen'), str(Path.home()))
        if not destination:
            return
        try:
            restored_file = ProjectManager.restore_backup(backup_file, destination)
        except Exception as exc:
            QMessageBox.critical(self, tr('Wiederherstellung fehlgeschlagen'), str(exc))
            return
        answer = QMessageBox.question(
            self, tr('Wiederherstellung abgeschlossen'),
            tr('Das Projekt wurde wiederhergestellt:\n\n{0}\n\nSoll es jetzt geöffnet werden?', f'{restored_file}'),
            QMessageBox.Yes | QMessageBox.No, QMessageBox.Yes)
        if answer == QMessageBox.Yes:
            self.open_project_file(str(restored_file))

    def open_project_file(self, project_file):
        if not self._confirm_project_switch():
            return
        try:
            manager = ProjectManager.open(project_file)
            doc = import_gedcom(manager.archived_source_path)
            source_status = manager.check_external_source()
        except Exception as exc:
            QMessageBox.critical(self, tr('Projekt konnte nicht geöffnet werden'), str(exc))
            return
        self.project_manager = manager
        self._remember_project_file(manager.project_file)
        saved_ids = manager.manifest.get("state", {}).get("start_person_ids", [])
        state = manager.manifest.get("state", {})
        saved_rules = state.get("start_person_rules", {})
        active_display_path = manager.active_source.get("external_path") or manager.archived_source_path
        self._apply_document(doc, active_display_path, saved_ids, saved_rules,
                             state.get("global_settings", {}))
        if source_status.status in ("changed", "missing"):
            QMessageBox.warning(self, tr('GEDCOM-Quellstatus'),
                tr('Die externe Quelldatei ist verändert oder nicht erreichbar. Das Projekt wurde mit der archivierten Originalversion geöffnet.'))

    def check_or_update_source(self):
        if self.project_manager is None:
            return
        status = self.project_manager.check_external_source()
        if status.status == "detached":
            QMessageBox.information(
                self, tr('GEDCOM-Quelle'),
                tr('Dieses Projekt wurde aus einer Sicherung wiederhergestellt.\n\nDie archivierte GEDCOM-Version ist die aktive Datenquelle. Eine externe Datei wird erst nach ausdrücklicher Auswahl als neue Version importiert.'))
            candidate, _ = QFileDialog.getOpenFileName(
                self, tr('Andere GEDCOM-Datei als neue Version auswählen'), str(Path.home()),
                tr('GEDCOM-Dateien (*.ged *.gedcom);;Alle Dateien (*)'))
            if not candidate:
                return
        elif status.status == "unchanged":
            QMessageBox.information(self, tr('GEDCOM-Quelle'), tr('Die externe GEDCOM-Datei ist unverändert.'))
            return
        else:
            candidate = status.external_path
        if status.status == "missing":
            candidate, _ = QFileDialog.getOpenFileName(
                self, tr('Ursprüngliche GEDCOM-Datei suchen'), str(Path.home()),
                tr('GEDCOM-Dateien (*.ged *.gedcom);;Alle Dateien (*)'))
            if not candidate:
                return
        try:
            candidate_doc = import_gedcom(candidate)
            diff = self.project_manager.compare_gedcom(candidate, candidate_doc)
        except Exception as exc:
            QMessageBox.critical(self, tr('GEDCOM-Vergleich fehlgeschlagen'), str(exc))
            return

        if diff.old_sha256 == diff.new_sha256:
            try:
                self.project_manager.relink_external_source(candidate)
            except Exception as exc:
                QMessageBox.critical(self, tr('Quelldatei konnte nicht zugeordnet werden'), str(exc))
                return
            self.current_path = Path(candidate)
            self.file_label.setText(str(self.current_path))
            self.statusBar().showMessage(tr('GEDCOM-Quelldatei wurde zugeordnet; Inhalt ist unverändert.'), 8000)
            return

        summary = (
            tr('Neue Personen: {0}\nEntfernte Personen: {1}\nGeänderte Personen: {2}\n\nNeue Familien: {3}\nEntfernte Familien: {4}\nGeänderte Familien: {5}\n\nZusätzliche / geänderte / entfernte sonstige GEDCOM-Datensätze: {6} / {7} / {8}\n\nDie neue GEDCOM-Datei wird bytegenau archiviert. Der bisherige Datenstand bleibt erhalten. Vor der Übernahme wird automatisch eine Projektsicherung erstellt.', f'{len(diff.added_people)}', f'{len(diff.removed_people)}', f'{len(diff.changed_people)}', f'{len(diff.added_families)}', f'{len(diff.removed_families)}', f'{len(diff.changed_families)}', f'{len(diff.added_other_records)}', f'{len(diff.changed_other_records)}', f'{len(diff.removed_other_records)}')
        )
        answer = QMessageBox.question(
            self, tr('GEDCOM-Aktualisierung übernehmen?'),
            tr('Es wurde eine abweichende GEDCOM-Datei gefunden.\n\n') + summary +
            tr('\n\nMöchtest du diese Version als neue aktive Quelle übernehmen?'),
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if answer != QMessageBox.Yes:
            return
        try:
            self.save_project(show_message=False, check_daily_backup=False)
            self.project_manager.adopt_gedcom_update(candidate, candidate_doc.version)
            selected_ids = list(self.selected_ids)
            selected_rules = {xref: dict(values) for xref, values in self.start_rules.items()}
            doc = import_gedcom(self.project_manager.archived_source_path)
            self._apply_document(doc, candidate, selected_ids, selected_rules)
        except Exception as exc:
            QMessageBox.critical(self, tr('GEDCOM-Aktualisierung fehlgeschlagen'), str(exc))
            return
        QMessageBox.information(
            self, tr('GEDCOM-Version übernommen'),
            tr('Die neue GEDCOM-Version wurde als Version {0} übernommen.\n\nDie vorherige Version bleibt im Projektarchiv erhalten. Eine neue genealogische Berechnung ist erforderlich.', f"{self.project_manager.manifest['active_source_version']}"))

    def backup_project(self):
        if self.project_manager is None:
            return
        try:
            self.save_project(show_message=False, check_daily_backup=False)
            backup_path = self.project_manager.create_backup()
        except Exception as exc:
            QMessageBox.critical(self, tr('Sicherung fehlgeschlagen'), str(exc))
            return
        QMessageBox.information(self, tr('Projektsicherung erstellt'), tr('Die Sicherung wurde erstellt:\n\n{0}', f'{backup_path}'))

    def open_gedcom(self):
        path, _ = QFileDialog.getOpenFileName(self, tr('GEDCOM-Datei direkt öffnen'), str(Path.home()),
            tr('GEDCOM-Dateien (*.ged *.gedcom);;Alle Dateien (*)'))
        if not path:
            return
        if not self._confirm_project_switch():
            return
        try:
            doc = import_gedcom(path)
        except Exception as exc:
            QMessageBox.critical(self, tr('Import fehlgeschlagen'), tr('Die GEDCOM-Datei konnte nicht eingelesen werden:\n\n{0}', f'{exc}'))
            return
        self.project_manager = None
        self._apply_document(doc, path)
        self.statusBar().showMessage(tr('Importiert: {0}', f'{Path(path).name}'), 6000)

    def closeEvent(self, event):
        if self.project_manager is not None and self._project_dirty:
            box = QMessageBox(self)
            box.setWindowTitle(tr('Projektänderungen'))
            box.setText(tr('Es gibt ungespeicherte Projektänderungen.\nWie möchtest du fortfahren?'))
            backup_button = box.addButton(tr('Jetzt sichern'), QMessageBox.AcceptRole)
            no_backup_button = box.addButton(tr('Ohne Sicherung beenden'), QMessageBox.DestructiveRole)
            cancel_button = box.addButton(tr('Abbrechen'), QMessageBox.RejectRole)
            box.exec()
            clicked = box.clickedButton()
            if clicked == cancel_button:
                event.ignore()
                return
            try:
                self.save_project(show_message=False, check_daily_backup=False)
                if clicked == backup_button:
                    self.project_manager.create_backup()
            except Exception as exc:
                self._project_dirty = True
                QMessageBox.critical(self, tr('Speichern / Sichern fehlgeschlagen'), str(exc))
                event.ignore()
                return
        self.ancestry_panel.shutdown()
        self.relative_search_panel.shutdown()
        self._cancel_search_inbreeding(wait=True)
        self._kinship_inbreeding.shutdown()
        self.person_group_panel.shutdown()
        self._cancel_kinship_catalogs(wait=True)
        event.accept()

    def _current_person(self):
        if self.doc is None:
            return None
        proxy_index = self.table.currentIndex()
        if not proxy_index.isValid():
            return None
        source_index = self.proxy.mapToSource(proxy_index)
        return self.model.person_at(source_index.row())

    def open_current_person_details(self, *_):
        person = self._current_person()
        if person is None:
            return
        dialog = PersonDetailDialog(self.doc, person, self)
        dialog.exec()

    def add_current_person(self, *_):
        if self.doc is None: return
        proxy_index = self.table.currentIndex()
        if not proxy_index.isValid(): return
        source_index = self.proxy.mapToSource(proxy_index)
        person = self.model.person_at(source_index.row())
        self.add_start_person(person.xref)

    def add_start_person(self, xref, *, preserve_graph=False):
        """Shared insertion for search results and nested person detail dialogs."""
        if self.doc is None or xref not in self.doc.people:
            return False
        if xref in self.selected_ids:
            self.statusBar().showMessage(tr('{0} ist bereits ausgewählt.', f'{xref}'), 3000)
            return False
        return bool(self.add_start_people((xref,), preserve_graph=preserve_graph))

    def add_start_people(self, xrefs, *, preserve_graph=False):
        """Insert a whole group, preserving rules and refreshing the UI once."""
        if self.doc is None:
            return 0
        existing = set(self.selected_ids)
        additions = [pid for pid in dict.fromkeys(xrefs)
                     if pid in self.doc.people and pid not in existing]
        if not additions:
            return 0
        self._invalidate_mrca_adoption_for_selection_change()
        keep_graph = (preserve_graph
                      and self.kinship_content_stack.currentIndex() == 1
                      and self._kinship_graph_viewer is not None)
        blocker = QSignalBlocker(self.selected_list)
        for pid in additions:
            person = self.doc.people[pid]
            self.selected_ids.append(pid)
            self.start_rules[pid] = dict(_START_RULE_DEFAULTS)
            self.selected_list.append_person(pid, person)
        if self.selected_list.currentRow() < 0:
            self.selected_list.setCurrentRow(0)
        del blocker
        self._mark_project_dirty()
        self._current_start_person_changed()
        if keep_graph and self._kinship_graph_viewer is not None:
            self.kinship_content_stack.setCurrentIndex(1)
        self._update_selected_list_height()
        self._update_import_summary()
        self._update_enabled()
        return len(additions)

    def remove_selected_person(self):
        row = self.selected_list.currentRow()
        if row < 0: return
        removed_xref = self.selected_ids.pop(row)
        self.start_rules.pop(removed_xref, None)
        self._mark_project_dirty()
        with QSignalBlocker(self.selected_list):
            self.selected_list.removeRow(row)
            self.selected_list.setCurrentRow(min(row, self.selected_list.rowCount() - 1))
        self._current_start_person_changed()
        self._update_selected_list_height()
        self._update_import_summary()
        self._update_enabled()

    def clear_selected_people(self):
        self.selected_ids.clear()
        self.start_rules.clear()
        self._mark_project_dirty()
        self.selected_list.setRowCount(0)
        self._update_selected_list_height()
        self._update_import_summary()
        self._update_enabled()

    def _update_selected_list_height(self):
        """Grow the start-person list for several entries, while keeping it scrollable."""
        if not hasattr(self, "selected_list"):
            return
        row_height = max(22, self.selected_list.fontMetrics().height() + 8)
        visible_rows = min(10, max(3, len(self.selected_ids)))
        self.selected_list.verticalHeader().setDefaultSectionSize(row_height)
        header_height = self.selected_list.horizontalHeader().sizeHint().height()
        self.selected_list.setMinimumHeight(visible_rows * row_height + header_height + 8)
        self.selected_list.updateGeometry()

def main():
    app = QApplication(sys.argv)
    app.setApplicationName(tr('Ahnen-Netz-Betrachter'))
    window = MainWindow()
    window.show()
    return app.exec()

if __name__ == "__main__":
    raise SystemExit(main())
