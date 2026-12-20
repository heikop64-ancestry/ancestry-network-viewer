"""Plain-text export without interactive diagram links."""
from PySide6.QtGui import QTextCursor
from PySide6.QtWidgets import QApplication


def browser_text(browser):
    document=browser.document().clone()
    spans=[]
    block=document.begin()
    while block.isValid():
        iterator=block.begin()
        while not iterator.atEnd():
            fragment=iterator.fragment()
            if fragment.isValid() and fragment.charFormat().anchorHref().startswith(
                    ('kinship-graph:', 'relative-graph:', 'kinship-overview-page:')):
                spans.append((fragment.position(),fragment.length()))
            iterator+=1
        block=block.next()
    cursor=QTextCursor(document)
    for position,length in reversed(spans):
        cursor.setPosition(position);cursor.setPosition(position+length,QTextCursor.KeepAnchor)
        cursor.removeSelectedText()
    return document.toPlainText().strip()


def copy_browser(browser):
    QApplication.clipboard().setText(browser_text(browser))
