import re

from PySide6.QtCore import QUrl
from PySide6.QtWidgets import QApplication, QTextBrowser

from help_content import COMPLEX, EASY
from help_content_en import COMPLEX_EN, EASY_EN


def test_both_help_indexes_link_to_existing_chapters_and_scroll():
    app = QApplication.instance() or QApplication([])
    for document in (EASY, COMPLEX, EASY_EN, COMPLEX_EN):
        names = re.findall(r'(?:id|name)="([\w-]+)"', document)
        assert len(set(names)) == len(names)
        links = re.findall(r'href="#([\w-]+)"', document)
        assert set(links) <= set(names)
        for target in ('relatives', 'groups', 'kinship', 'implex', 'related-partners', 'marriage-loops'):
            assert links.count(target) >= 2
        browser = QTextBrowser()
        browser.resize(750, 540)
        browser.setHtml(document)
        browser.show()
        app.processEvents()
        browser.setSource(QUrl('#relatives'))
        assert browser.verticalScrollBar().value() > 0
        browser.setSource(QUrl('#index'))
        assert browser.verticalScrollBar().value() < 200
        browser.close()
