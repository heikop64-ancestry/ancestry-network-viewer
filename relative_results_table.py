"""Resizable, link-aware table shared by the two relative search views."""
import html

from PySide6.QtCore import QAbstractTableModel, QEvent, QModelIndex, QPointF, QSize, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QAbstractTextDocumentLayout, QPalette, QTextDocument, QTextOption
from PySide6.QtWidgets import QHeaderView, QStyle, QStyledItemDelegate, QStyleOptionViewItem, QTableView

from i18n import tr
from inbreeding_display import UNAVAILABLE


COUPLE_DNA_HEADER = 'DNA-Gleichheit der Ehe / %'

COLUMNS = (
    ('surname', 'Gefundene Person', 225),
    ('degree', 'Verwandtschaft', 265),
    ('dna', 'DNA-Gleichheit', 170),
    ('inbreeding', 'F', 90),
    ('partner', 'Ehepartner', 225),
    ('partner_degree', 'Verwandtschaft (Partner)', 265),
    ('partner_dna', 'DNA (Partner)', 170),
    ('partner_inbreeding', 'F (Partner)', 100),
    ('partner_couple_dna', COUPLE_DNA_HEADER, 185),
)


class RelativeResultsModel(QAbstractTableModel):
    def __init__(self, parent):
        super().__init__(parent)
        self.rows = ()

    def set_rows(self, rows):
        self.beginResetModel()
        self.rows = tuple(rows)
        self.endResetModel()

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.rows)

    def columnCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(COLUMNS)

    def data(self, index, role=Qt.DisplayRole):
        if not index.isValid():
            return None
        content = self.rows[index.row()][index.column()]
        if role == Qt.DisplayRole:
            return content
        if content and role in (Qt.ToolTipRole, Qt.AccessibleTextRole):
            if content == UNAVAILABLE and COLUMNS[index.column()][0].endswith('inbreeding'):
                return tr('Inzuchtkoeffizient: {0}', UNAVAILABLE)
            document = QTextDocument()
            document.setHtml(content)
            return document.toPlainText()
        return None

    def headerData(self, section, orientation, role=Qt.DisplayRole):
        if orientation == Qt.Horizontal and role == Qt.DisplayRole:
            return tr(COLUMNS[section][1])
        return None

    def clipboard_document(self, columns):
        def row(values, tag):
            return '<tr>' + ''.join(f'<{tag}>{value}</{tag}>' for value in values) + '</tr>'

        document = QTextDocument()
        if self.rows:
            parts = [row((html.escape(tr(COLUMNS[i][1])) for i in columns), 'th')]
            parts.extend(row((cells[i] for i in columns), 'td') for cells in self.rows)
            document.setHtml('<table>' + ''.join(parts) + '</table>')
        return document


class _ResultCellDelegate(QStyledItemDelegate):
    link_clicked = Signal(QUrl)
    padding = 5

    def _document(self, index, option):
        document = QTextDocument()
        document.setDocumentMargin(0)
        document.setDefaultFont(option.font)
        if COLUMNS[index.column()][0].startswith('partner'):
            # One line per partner keeps names and values aligned across columns.
            text_option = document.defaultTextOption()
            text_option.setWrapMode(QTextOption.NoWrap)
            document.setDefaultTextOption(text_option)
        document.setHtml(index.data() or '')
        document.setTextWidth(max(1, self.parent().columnWidth(index.column()) - 2 * self.padding))
        return document

    def paint(self, painter, option, index):
        style_option = QStyleOptionViewItem(option)
        self.initStyleOption(style_option, index)
        style_option.text = ''
        option.widget.style().drawControl(QStyle.CE_ItemViewItem, style_option, painter, option.widget)
        document = self._document(index, option)
        context = QAbstractTextDocumentLayout.PaintContext()
        context.palette = QPalette(option.palette)
        if option.state & QStyle.State_Selected:
            context.palette.setColor(QPalette.Text, option.palette.color(QPalette.HighlightedText))
        painter.save()
        painter.setClipRect(option.rect)
        painter.translate(option.rect.x() + self.padding, option.rect.y() + self.padding)
        document.documentLayout().draw(painter, context)
        painter.restore()

    def sizeHint(self, option, index):
        height = self._document(index, option).size().height()
        return QSize(0, int(height + 0.999) + 2 * self.padding)

    def editorEvent(self, event, model, option, index):
        if event.type() == QEvent.MouseButtonRelease and event.button() == Qt.LeftButton:
            origin = QPointF(option.rect.x() + self.padding, option.rect.y() + self.padding)
            document = self._document(index, option)
            href = document.documentLayout().anchorAt(event.position() - origin)
            if href:
                self.link_clicked.emit(QUrl(href))
                return True
        return super().editorEvent(event, model, option, index)


class RelativeResultsTable(QTableView):
    link_clicked = Signal(QUrl)

    def __init__(self, model):
        super().__init__()
        self.setModel(model)
        self.setAlternatingRowColors(True)
        self.setSelectionBehavior(QTableView.SelectRows)
        self.verticalHeader().hide()
        header = self.horizontalHeader()
        header.setSectionsClickable(True)
        header.setSectionResizeMode(QHeaderView.Interactive)
        for column, (_, _, width) in enumerate(COLUMNS):
            self.setColumnWidth(column, width)
        delegate = _ResultCellDelegate(self)
        delegate.link_clicked.connect(self.link_clicked)
        self.setItemDelegate(delegate)
        self._resize_rows = QTimer(self, singleShot=True, interval=80)
        self._resize_rows.timeout.connect(self.resizeRowsToContents)
        header.sectionResized.connect(lambda *_: self._resize_rows.start())
        model.modelReset.connect(self._resize_rows.start)

    def set_columns(self, columns, sort_column, direction):
        for column in range(len(COLUMNS)):
            self.setColumnHidden(column, column not in columns)
        header = self.horizontalHeader()
        header.setSortIndicatorShown(sort_column is not None)
        if sort_column is not None:
            header.setSortIndicator(sort_column, direction)
