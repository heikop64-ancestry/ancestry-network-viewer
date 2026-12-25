"""Plain-text export without interactive diagram links."""
from PySide6.QtGui import QTextCursor, QTextTable
from PySide6.QtWidgets import QApplication


def _document_without_diagram_links(document):
    document=document.clone()
    spans=[]
    block=document.begin()
    while block.isValid():
        iterator=block.begin()
        while not iterator.atEnd():
            fragment=iterator.fragment()
            if fragment.isValid() and fragment.charFormat().anchorHref().startswith(
                    ('kinship-graph:', 'relative-graph:', 'relative-partner-graph:', 'kinship-overview-page:')):
                spans.append((fragment.position(),fragment.length()))
            iterator+=1
        block=block.next()
    cursor=QTextCursor(document)
    for position,length in reversed(spans):
        cursor.setPosition(position);cursor.setPosition(position+length,QTextCursor.KeepAnchor)
        cursor.removeSelectedText()
    return document


def browser_text(browser):
    return _document_without_diagram_links(browser.document()).toPlainText().strip()


def table_text(document):
    document = _document_without_diagram_links(document)
    table = next((frame for frame in document.rootFrame().childFrames() if isinstance(frame, QTextTable)), None)
    if table is None:
        return ''
    rows = []
    for row in range(table.rows()):
        fields = []
        for column in range(table.columns()):
            cell = table.cellAt(row, column)
            cursor = cell.firstCursorPosition()
            cursor.setPosition(cell.lastCursorPosition().position(), QTextCursor.KeepAnchor)
            lines = (line.rstrip(' ·') for line in cursor.selectedText().replace('\t', ' ').splitlines())
            value = ' | '.join(line for line in lines if line).strip()
            # Keep names and other GEDCOM text literal when pasted into a spreadsheet.
            fields.append("'" + value if value != '-' and value.startswith(('=', '+', '-', '@')) else value)
        rows.append('\t'.join(fields))
    return '\n'.join(rows)


def copy_browser(browser):
    QApplication.clipboard().setText(browser_text(browser))


def copy_table(document):
    QApplication.clipboard().setText(table_text(document))
