import os
from types import SimpleNamespace

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QApplication, QGroupBox
from PySide6.QtTest import QTest
from gedcom.model import GedcomDocument, Person
from main import MainWindow, CalculationWorker
from genealogy.start_rules import StartPersonRules
from genealogy.mrca import MRCASettings
from genealogy.siblings import SiblingSettings


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def test_legacy_side_lines_migrate_once_and_new_limit_round_trips(app):
    doc = GedcomDocument(people={pid: Person(pid) for pid in ("A", "B")})
    rules = {pid: {"ancestors": "none", "descendants": "none", "side_lines": True}
             for pid in doc.people}
    w = MainWindow()
    w._apply_document(doc, None, list(doc.people), rules,
                      {"siblings": {"generation_boundary_2": -5}})
    assert w.mrca_enabled and w.mrca_mode == "all"
    assert w.mrca_maximum_generation == -5
    assert w.mrca_limit_combo.isEnabled()
    assert not any(g.title() == "Verbindende Seitenlinien" for g in w.findChildren(QGroupBox))
    w.mrca_limit_combo.setCurrentIndex(w.mrca_limit_combo.findData(-3))
    saved = {}
    w.project_manager = SimpleNamespace(
        project_name="Test", manifest={}, update_state=lambda **state: saved.update(state))
    w.save_project(show_message=False, check_daily_backup=False)
    assert saved["global_settings"]["mrca"]["maximum_generation"] == -3
    assert saved["global_settings"]["mrca"]["side_lines_merged"]
    assert all("side_lines" not in rule for rule in saved["start_person_rules"].values())
    w._apply_document(doc, None, list(doc.people),
                      saved["start_person_rules"], saved["global_settings"])
    assert w.mrca_maximum_generation == -3
    assert not w.mrca_migration_label.text()
    w.mrca_enabled_checkbox.setChecked(False)
    assert not w.mrca_limit_combo.isEnabled()
    w.deleteLater()


def test_existing_mrca_selection_survives_old_side_line_settings(app):
    doc = GedcomDocument(people={pid: Person(pid) for pid in ("A", "B")})
    w = MainWindow()
    w._apply_document(doc, None, list(doc.people), {"A": {"side_lines": True}},
                      {"mrca": {"enabled": True, "mode": "youngest"},
                       "siblings": {"generation_boundary_2": -3}})
    assert w.mrca_enabled and w.mrca_mode == "youngest"
    assert w.mrca_maximum_generation == "all"
    assert w.mrca_migration_label.text()
    w.deleteLater()


def test_worker_uses_the_mrca_limit_without_separate_side_lines(app):
    doc = GedcomDocument(people={pid: Person(pid) for pid in ("A", "B")})
    worker = CalculationWorker(
        7, doc, [StartPersonRules(p, False) for p in doc.people],
        SiblingSettings(), MRCASettings("all", maximum_generation=-3))
    outputs, errors = [], []
    worker.signals.completed.connect(lambda token, result: outputs.append(result))
    worker.signals.failed.connect(lambda token, msg: errors.append(msg))
    worker.run()
    assert not errors
    assert outputs and not outputs[0][2].people
    assert "Maximales MRCA-Gen.-Limit: -3" in outputs[0][-1]


def test_help_menu_variants_and_internal_links(app):
    w = MainWindow()
    w.open_help("Easy")
    QTest.qWait(50)
    assert w.help_tabs.currentIndex() == 0
    easy = w.help_tabs.widget(0)
    assert "−5 / −8" in easy.toPlainText()
    easy.scrollToAnchor("mrca")
    assert easy.verticalScrollBar().value() > 0
    w.open_help("Complex")
    QTest.qWait(50)
    assert w.help_tabs.currentIndex() == 1
    complex_view = w.help_tabs.widget(1)
    complex_view.scrollToAnchor("limit")
    assert complex_view.verticalScrollBar().value() > 0
    w.help_dialog.close()
    w.deleteLater()
