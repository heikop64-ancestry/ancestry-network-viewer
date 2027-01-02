import json
import os
import string
from copy import deepcopy
from pathlib import Path

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QDialogButtonBox, QLabel

import i18n
from gedcom.model import GedcomDocument, Person, Family, Note
from genealogy.kinship import KinshipIndex, _term
from genealogy.layout_model import LayoutOptions
from genealogy.side_lines import SideLineResult
from genealogy.siblings import SiblingSettings, calculate_siblings
from genealogy.start_rules import StartPersonRules, calculate_multiple_start_persons
from main import (MainWindow, CalculationResultsDialog, GraphicSettingsDialog,
                  LayoutSpacingDialog, PersonDetailDialog, LayoutDebugInfoDialog,
                  _build_calculation_debug_report)


class Settings:
    def __init__(self):
        self.values = {}

    def value(self, key, default=None, type=None):
        return self.values.get(key, default)

    def setValue(self, key, value):
        self.values[key] = value

    def sync(self):
        pass


@pytest.fixture
def window(monkeypatch):
    app = QApplication.instance() or QApplication([])
    settings = Settings()
    monkeypatch.setattr(MainWindow, '_last_project_settings', lambda self: settings)
    w = MainWindow()
    yield w, settings
    w.close()
    w.deleteLater()
    app.processEvents()
    i18n.set_language('de')


def document():
    # Names equal to translatable labels must remain data, never become UI captions.
    return GedcomDocument(version='5.5.1', charset='UTF-8', people={
        'a': Person('a', name='Keine', sex='M', notes=[Note('Mutter und Vater', 'a', 1)]),
        'b': Person('b', name='Müller /Groß/', sex='F'),
        'p': Person('p', name='Vorfahren', sex='M'),
    }, families={'f': Family('f', husband_xref='p', child_xrefs=['a', 'b'])})


def test_exclusive_live_switch_preserves_rules_and_source_data(window):
    w, settings = window
    assert w.windowTitle().startswith('Ahnen-Netz-Betrachter')
    assert w.calculate_button.text() == 'Ahnen-Netzwerk Berechnen'
    assert w.language_actions['de'].isChecked()
    doc = document()
    w._apply_document(doc, 'D:/Müller/Groß.ged', ['a', 'b'])
    w.show_kinship_path.setChecked(True)
    w.kinship_older_button.click()
    w.ancestor_rule_combo.setCurrentIndex(w.ancestor_rule_combo.findData('X'))
    w.ancestor_depth_combo.setCurrentIndex(w.ancestor_depth_combo.findData(5))
    w.notes_only_checkbox.setChecked(True)
    rules = deepcopy(w.start_rules)
    sibling = w.sibling_settings
    layout = w.layout_options
    w._project_dirty = True
    w.language_actions['en'].trigger()
    assert w.language_actions['en'].isChecked() and not w.language_actions['de'].isChecked()
    assert settings.values['language'] == 'en'
    assert w.windowTitle().startswith('Ancestry-Network-Viewer')
    assert w.calculate_button.text() == 'Calculate Ancestry Network'
    assert 'Selected people: 2' in w.summary_label.text()
    assert w.file_label.text() == 'D:\\Müller\\Groß.ged'
    assert w.start_rules == rules and w.sibling_settings == sibling and w.layout_options == layout
    assert w.selected_ids == ['a', 'b'] and w._project_dirty
    assert w.ancestor_depth_combo.currentData() == 5
    assert w.ancestor_rule_combo.currentData() == 'X'
    assert w.notes_only_checkbox.isChecked()
    assert w.model.headerData(3, Qt.Horizontal) == 'Birth'
    assert 'Given name:' in [label.text() for label in w.findChildren(QLabel)]
    assert w.help_actions['Easy'].text() == 'Easy – Documentation'
    assert w.ancestor_rule_combo.itemText(w.ancestor_rule_combo.findData('none')) == 'None'
    assert doc.people['a'].name == 'Keine'
    assert w.model.notes_for(doc.people['a']) == 'Mutter und Vater'
    assert 'Müller Groß' in w.start_person_info.toPlainText()
    assert 'Common ancestor\nRelationship' in w.start_person_info.toPlainText()
    # Clicking the checked language cannot leave both choices unchecked.
    w.language_actions['en'].trigger()
    assert w.language_actions['en'].isChecked()
    w.language_actions['de'].trigger()
    assert w.language_actions['de'].isChecked() and not w.language_actions['en'].isChecked()
    assert w.calculate_button.text() == 'Ahnen-Netzwerk Berechnen'
    assert w.model.headerData(3, Qt.Horizontal) == 'Geburt'
    assert 'Gemeinsamer Vorfahr\nVerwandtschaft' in w.start_person_info.toPlainText()


def test_help_and_new_dialogs_use_selected_language(window):
    w, _ = window
    w._set_language('en', persist=False)
    w.open_help('Complex')
    assert w.help_dialog.windowTitle() == 'Help – Ancestry-Network-Viewer'
    assert '13. Projects, backups, migration and language' in w.help_tabs.widget(1).toPlainText()
    assert 'Calculate Ancestry Network' in w.help_tabs.widget(0).toPlainText()
    assert 'MRCA−n' in w.help_tabs.widget(1).toPlainText()
    graphics = GraphicSettingsDialog(LayoutOptions(), w)
    assert graphics.windowTitle() == 'Graphics and appearance'
    assert 'Child edge colour:' in [label.text() for label in graphics.findChildren(QLabel)]
    spacing = LayoutSpacingDialog(LayoutOptions(), w)
    assert spacing.windowTitle() == 'Line spacing'
    details = PersonDetailDialog(document(), document().people['a'], w)
    assert details.windowTitle() == 'Person details – Keine'
    log = LayoutDebugInfoDialog('1. Input', w, report_factory=lambda: i18n.tr('1. Eingabe'))
    assert log.windowTitle() == 'Layout debug information / operation log'
    w._set_language('de', persist=False)
    assert w.help_dialog.windowTitle() == 'Hilfe – Ahnen-Netz-Betrachter'
    assert '13. Projekte' in w.help_tabs.widget(1).toPlainText()
    assert w.help_dialog.findChild(QDialogButtonBox).button(QDialogButtonBox.Close).text() == 'Schließen'
    assert log.windowTitle() == 'Layout-Debuginfo / Operationsprotokoll'
    assert log.report_edit.toPlainText() == '1. Eingabe'
    for dialog in (graphics, spacing, details, log):
        dialog.close()


def test_stored_language_is_applied_to_a_new_window(window):
    w, settings = window
    settings.values['language'] = 'en'
    other = MainWindow()
    assert other.language_actions['en'].isChecked()
    assert other.calculate_button.text() == 'Calculate Ancestry Network'
    other.close()


def test_results_button_headers_and_debug_report(window):
    w, _ = window
    doc = document()
    rules = [StartPersonRules('a', True, False)]
    calculation = calculate_multiple_start_persons(doc, rules)
    siblings = calculate_siblings(doc, calculation, SiblingSettings())
    side = SideLineResult()
    w._set_language('en', persist=False)
    result = CalculationResultsDialog(doc, calculation, siblings, side, '', w)
    assert result.layout_button.text() == 'Layout preview / Export…'
    assert result.layout_button.styleSheet() == w.calculate_button.styleSheet()
    assert result.layout_button.font().bold() and result.layout_button.minimumHeight() == 40
    assert result.table.horizontalHeaderItem(4).text() == 'Included through'
    report = _build_calculation_debug_report(doc, rules, calculation, siblings, side,
                                            None, None, SiblingSettings(), None, False)
    assert 'CALCULATION AND LAYOUT INPUT LOG' in report
    assert 'Standard starting rules' in report
    assert 'Keine' in report and 'Vorfahren' in report  # GEDCOM names
    assert 'Personen' not in report
    result.close()


def test_finished_background_report_uses_current_language(window, monkeypatch):
    from dataclasses import replace
    from types import SimpleNamespace
    from genealogy.spouses import SpouseSettings

    w, _ = window
    doc = document()
    rules = [StartPersonRules('a', True, False)]
    w._apply_document(doc, None, ['a'])
    calculation = calculate_multiple_start_persons(doc, rules)
    siblings = calculate_siblings(doc, calculation, SiblingSettings())
    worker = SimpleNamespace(document=doc, rules=rules, sibling_settings=SiblingSettings(),
                             mrca_settings=None, always_show_spouses=False,
                             spouse_settings=SpouseSettings())
    token = w._calculation_token
    w._calculation_workers[token] = worker
    w._calculation_in_progress = True
    w.layout_options = replace(w.layout_options, debug_info=True)
    monkeypatch.setattr(w, '_display_calculation_results', lambda *args: None)
    w._set_language('en', persist=False)
    w._calculation_completed(token, (calculation, siblings, SideLineResult(), None, None,
                                     'old German report'))
    assert 'CALCULATION AND LAYOUT INPUT LOG' in w.calculation_debug_dialog.report_edit.toPlainText()
    w._set_language('de', persist=False)
    assert 'BERECHNUNGS- UND LAYOUT-EINGABEPROTOKOLL' in w.calculation_debug_dialog.report_edit.toPlainText()


def test_english_relationship_terms_and_parameter_safety():
    i18n.set_language('en')
    try:
        assert _term(4, 4, 'F') == '3rd cousin'
        assert _term(4, 5, 'F') == '3rd cousin once removed'
        assert _term(3, 0, 'M') == 'Great-grandfather'
        assert _term(1, 3, 'F') == 'Great-niece'
        assert KinshipIndex(document()).describe('a', 'b', 'F') == 'Sister'
        assert i18n.tr('Personendetails – {0}', 'Keine /Mutter/') == 'Person details – Keine /Mutter/'
    finally:
        i18n.set_language('de')


def test_catalog_placeholder_integrity():
    catalog = json.loads((Path(__file__).parents[1] / 'translations_en.json').read_text(encoding='utf-8'))
    formatter = string.Formatter()
    for source, english in catalog.items():
        fields = lambda value: sorted(field for _, field, _, _ in formatter.parse(value) if field is not None)
        assert fields(source) == fields(english), source


def test_language_does_not_change_routing_or_exported_people(window, tmp_path):
    from genealogy.layout_model import LayoutNode, LayoutEdge, LayoutInput
    from genealogy.layout_engine import layout_graph
    from genealogy.svg_renderer import write_svg
    from genealogy.pdf_renderer import write_pdf
    import xml.etree.ElementTree as ET
    import re

    layout = LayoutInput((LayoutNode('p', 'Mutter'), LayoutNode('m', 'Groß /Müller/'),
                          LayoutNode('c', 'Keine')),
                         (LayoutEdge('pair', 'p', 'm', 'partnership', 'f'),
                          LayoutEdge('pc', 'p', 'c', 'biological_parent_child', 'f', 'father'),
                          LayoutEdge('mc', 'm', 'c', 'biological_parent_child', 'f', 'mother')),
                         LayoutOptions(engine='family_grid'))
    i18n.set_language('de')
    german = layout_graph(layout)
    i18n.set_language('en')
    english = layout_graph(layout)
    assert german.node_rects == english.node_rects
    assert german.routes == english.routes
    assert german.family_junctions == english.family_junctions
    assert german.visible_segments == english.visible_segments
    svg = write_svg(tmp_path / 'network.svg', layout, english)
    root = ET.parse(svg).getroot()
    ns = {'s': 'http://www.w3.org/2000/svg'}
    assert root.find('s:title', ns).text == 'Ancestry-Network-Viewer'
    rendered = ''.join(root.itertext())
    assert 'Mutter' in rendered and 'Groß /Müller/' in rendered and 'Keine' in rendered
    pdf = write_pdf(tmp_path / 'network.pdf', layout, english)
    assert pdf.read_bytes().startswith(b'%PDF-')
    assert len(re.findall(rb'/Type\s*/Page(?!s)', pdf.read_bytes())) == 1
