"""Offline provider and licensing information, separate from genealogy/project data."""
import html
import json
from pathlib import Path

from PySide6.QtWidgets import QDialog, QDialogButtonBox, QTabWidget, QTextBrowser, QVBoxLayout

from i18n import tr


APP_DIRECTORY = Path(__file__).resolve().parent
LICENSES = {
    'Apache-2.0': ('Apache License 2.0', 'https://www.apache.org/licenses/LICENSE-2.0'),
    'MIT': ('MIT License', 'https://opensource.org/license/mit'),
    'GPL-3.0-only': ('GNU General Public License v3.0', 'https://www.gnu.org/licenses/gpl-3.0.html'),
}


def load_legal_metadata(path):
    """Keep incomplete or malformed distribution metadata visibly incomplete."""
    try:
        value = json.loads(Path(path).read_text(encoding='utf-8-sig'))
    except (OSError, UnicodeError, ValueError):
        value = {}
    if not isinstance(value, dict):
        value = {}
    result = {}
    for group in ('provider', 'project_license'):
        raw = value.get(group, {})
        result[group] = raw if isinstance(raw, dict) else {}
    return result


def _text(data, key):
    value = data.get(key, '')
    return value.strip() if isinstance(value, str) else ''


def _paragraph(text):
    return '<p>' + html.escape(text).replace('\n', '<br>') + '</p>'


def provider_html(metadata):
    provider = metadata['provider']
    address = provider.get('address_lines', [])
    address = [part.strip() for part in address if isinstance(part, str) and part.strip()] if isinstance(address, list) else []
    missing = [tr(label) for label, present in (
        ('Name / Firma', _text(provider, 'name')),
        ('Ladungsfähige Anschrift', address),
        ('Land', _text(provider, 'country')),
        ('Kontakt-E-Mail', _text(provider, 'email')),
    ) if not present]
    sections = ['<h1>' + html.escape(tr('Impressum')) + '</h1>',
                _paragraph(tr('Ahnen-Netz-Betrachter'))]
    if missing:
        sections += ['<h2>' + html.escape(tr('Entwurf – Anbieterangaben fehlen')) + '</h2>',
                     _paragraph(tr('Noch nicht vollständig: {0}', ', '.join(missing)))]
    sections += ['<h2>' + html.escape(tr('Anbieter')) + '</h2>']
    sections.append(_paragraph('\n'.join(filter(None, (
        _text(provider, 'name'), *address, _text(provider, 'country'))))))
    for key, label in (
            ('email', 'Kontakt-E-Mail'), ('legal_form', 'Rechtsform'),
            ('represented_by', 'Vertreten durch'), ('register', 'Registerangaben'),
            ('vat_id', 'Umsatzsteuer-Identifikationsnummer')):
        if _text(provider, key):
            sections.append(_paragraph(tr(label) + ': ' + _text(provider, key)))
    return ''.join(sections)


def project_license_html(metadata, directory):
    info = metadata['project_license']
    selected = LICENSES.get(_text(info, 'spdx_id'))
    sections = ['<h1>' + html.escape(tr('Projektlizenz und Namensnennung')) + '</h1>']
    if not selected:
        return ''.join(sections) + _paragraph(tr('Die Open-Source-Lizenz wurde noch nicht festgelegt. Dieser Entwurf erteilt keine neue Nutzungslizenz.'))
    title, url = selected
    sections.append('<p><a href="' + url + '">' + title + '</a></p>')
    holder = _text(info, 'copyright_holder')
    years = _text(info, 'copyright_years')
    if holder and years:
        sections.append(_paragraph(f'Copyright © {years} {holder}'))
    else:
        sections.append(_paragraph(tr('Rechteinhaber und Copyright-Zeitraum sind noch nicht vollständig eingetragen.')))
    sections.append(_paragraph(tr('Für Weiterverwendung und Namensnennung gilt der vollständige Lizenztext. Drittkomponenten behalten ihre eigenen Lizenzen.')))
    if _text(info, 'spdx_id') == 'MIT':
        sections.append(_paragraph(tr('Bei Weitergabe von Kopien oder wesentlichen Teilen der Software müssen der Copyright-Hinweis und der MIT-Lizenztext erhalten bleiben. Eine sichtbare Namensnennung in jeder Benutzeroberfläche wird dadurch nicht vorgeschrieben.')))
    for filename, caption in (('LICENSE', 'Vollständiger Lizenztext'), ('NOTICE', 'Namens- und Rechtehinweise')):
        try:
            text = (Path(directory) / filename).read_text(encoding='utf-8-sig')
        except (OSError, UnicodeError):
            if filename == 'LICENSE' or _text(info, 'spdx_id') == 'Apache-2.0':
                sections.append(_paragraph(tr('Die Datei {0} fehlt noch in diesem Paket.', filename)))
            continue
        sections.append('<h2>' + html.escape(tr(caption)) + '</h2>')
        sections.append('<pre style="white-space:pre-wrap">' + html.escape(text) + '</pre>')
    return ''.join(sections)


def third_party_html():
    sections = ['<h1>' + html.escape(tr('Drittkomponenten')) + '</h1>',
                _paragraph(tr('Die Projektlizenz gilt nicht für fremde Bibliotheken, Laufzeiten oder Werkzeuge. Maßgeblich sind deren jeweilige Lizenztexte und Hinweise in der verwendeten Distribution.'))]
    for name, description, url in (
            ('Python', 'Python-Laufzeit und Standardbibliothek', 'https://docs.python.org/3/license.html'),
            ('PySide6 / Qt for Python', 'Qt-Bibliotheken und Python-Anbindung', 'https://doc.qt.io/qtforpython-6/licenses.html'),
            ('Graphviz', 'Externes Werkzeug für die Graphplatzierung', 'https://graphviz.org/license/')):
        sections.append('<h2>' + name + '</h2>' + _paragraph(tr(description)))
        sections.append('<p><a href="' + url + '">' + html.escape(tr('Lizenzinformationen des Projekts')) + '</a></p>')
    sections.append(_paragraph(tr('Diese Übersicht ersetzt nicht die Lizenzdateien der installierten Komponenten. Die Verweise öffnen auf Klick den Browser; die Anbieterangaben und vorhandenen lokalen Lizenztexte sind auch ohne Internet lesbar.')))
    return ''.join(sections)


class LegalInformationDialog(QDialog):
    def __init__(self, parent=None, metadata_path=None):
        super().__init__(parent)
        self.setObjectName('legalInformationDialog')
        self.metadata_path = Path(metadata_path) if metadata_path else APP_DIRECTORY / 'legal_metadata.json'
        self.resize(820, 650)
        layout = QVBoxLayout(self)
        self.tabs = QTabWidget()
        self.pages = []
        for caption in ('Impressum', 'Projektlizenz', 'Drittkomponenten'):
            browser = QTextBrowser()
            browser.setOpenExternalLinks(True)
            self.tabs.addTab(browser, tr(caption))
            self.pages.append(browser)
        layout.addWidget(self.tabs)
        self.buttons = QDialogButtonBox(QDialogButtonBox.Close)
        self.buttons.rejected.connect(self.close)
        layout.addWidget(self.buttons)
        self.refresh()

    def refresh(self):
        self.setWindowTitle(tr('Impressum und Lizenzen'))
        metadata = load_legal_metadata(self.metadata_path)
        contents = (provider_html(metadata), project_license_html(metadata, self.metadata_path.parent), third_party_html())
        for index, (caption, content) in enumerate(zip(
                ('Impressum', 'Projektlizenz', 'Drittkomponenten'), contents)):
            self.tabs.setTabText(index, tr(caption))
            self.pages[index].setHtml(content)
        self.buttons.button(QDialogButtonBox.Close).setText(tr('Schließen'))
