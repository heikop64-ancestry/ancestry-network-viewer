import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QApplication

from gedcom.model import Family, GedcomDocument, Person
from genealogy.kinship import KinshipIndex
from main import MainWindow


def relatives_document():
    doc = GedcomDocument()
    def family(father, mother, children):
        family_id = f"{father}:{mother}"
        for pid in (father, mother, *children):
            if pid is not None:
                doc.people.setdefault(pid, Person(pid, name=pid))
        doc.families[family_id] = Family(
            family_id, husband_xref=father, wife_xref=mother, child_xrefs=children)
    family("L", "L2", ["a"])
    family("R", "R2", ["b", "c"])
    family("P1", "P2", ["L", "R"])
    family("Q1", "Q2", ["L2", "R2"])
    family("Grand", None, ["P1"])
    family("Top", None, ["Grand"])
    family("Oldest", None, ["Top"])
    return doc


def test_relative_layers_and_coparent_groups():
    index = KinshipIndex(relatives_document())
    assert index.generation_ancestors("a", "b") == ("P1", "P2", "Q1", "Q2")
    assert index.generation_ancestors("a", "b", 1) == ("Grand",)
    assert index.generation_ancestors("b", "a", 1) == ("Grand",)
    assert index.maximum_generation_offset("a", "b") == 3
    paths = list(index.connection_paths("a", "b", index.nearest("a", "b")))
    assert len(paths) == 2
    assert paths[0][1] == ("P1", "P2")
    assert paths[1][1] == ("Q1", "Q2")


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def test_controls_layers_ties_and_pair_dividers(app):
    w = MainWindow()
    w._apply_document(relatives_document(), None, ["a", "b", "c"])
    assert not w.kinship_younger_button.isEnabled()
    assert not w.kinship_older_button.isEnabled()
    assert not w.kinship_equivalent_checkbox.isEnabled()
    assert not w.kinship_generation_label.isEnabled()
    w.show_kinship_path.setChecked(True)
    assert w.kinship_generation_label.text() == "MRCA-A"
    assert w.kinship_connection_counter.text() == 'Verbindung 1 von 2'
    assert not w.kinship_younger_button.isEnabled()
    assert w.kinship_older_button.isEnabled()
    text = w.start_person_info.toPlainText()
    assert text.count("Gemeinsames Elternpaar:") == 2
    assert "Q1" not in text and "Q2" not in text
    html = w.start_person_info._rendered_html
    assert html.count('height="4"') == 2
    assert 'height="2"' not in html
    w.kinship_older_button.click()
    assert w.kinship_generation_label.text() == 'MRCA-B'
    assert w.kinship_connection_counter.text() == 'Verbindung 2 von 2'
    assert not w.kinship_older_button.isEnabled()
    assert w.kinship_younger_button.isEnabled()
    assert 'P1' not in w.start_person_info.toPlainText()
    assert 'Q1' in w.start_person_info.toPlainText()
    w.kinship_equivalent_checkbox.setChecked(True)
    text = w.start_person_info.toPlainText()
    assert text.count("Gemeinsames Elternpaar:") == 4
    assert "Q1" in text and "Q2" in text
    html = w.start_person_info._rendered_html
    assert html.count('height="4"') == 2
    assert html.count('height="2"') == 2
    w.kinship_older_button.click()
    assert w.kinship_generation_label.text() == "MRCA"
    assert w.kinship_connection_counter.text() == 'Ebene 1 von 1'
    assert w.start_person_info.toPlainText().count("Gemeinsames Elternpaar:") == 4
    assert 'Grand' not in w.start_person_info.toPlainText()
    assert not w.kinship_younger_button.isEnabled()
    w.show_kinship_path.setChecked(False)
    assert not w.kinship_generation_label.isEnabled()
    assert not w.kinship_older_button.isEnabled()
    assert not w.kinship_younger_button.isEnabled()
    assert not w.kinship_equivalent_checkbox.isEnabled()
    assert "Gemeinsamer Vorfahr:" not in w.start_person_info.toPlainText()
    w.show_kinship_path.setChecked(True)
    w.kinship_equivalent_checkbox.setChecked(False)
    assert w.kinship_generation_label.text() == 'MRCA-B'
    w.kinship_younger_button.click()
    assert w.kinship_generation_label.text() == "MRCA-A"
    assert not w.kinship_younger_button.isEnabled()
    for _ in range(3):
        w.kinship_older_button.click()
    assert w.kinship_generation_label.text() == "MRCA-B"
    assert not w.kinship_older_button.isEnabled()
    assert "Oldest" not in w.start_person_info.toPlainText()
    assert 'Gemeinsames Elternpaar:\nQ1\nQ2' in w.start_person_info.toPlainText()
    w._apply_document(relatives_document(), None, ["a", "b"])
    assert w.kinship_generation_label.text() == "MRCA-A"
    w.deleteLater()


def test_no_common_ancestor_and_only_one_person(app):
    doc = GedcomDocument(people={pid: Person(pid, name=pid) for pid in ("a", "b")})
    w = MainWindow()
    w._apply_document(doc, None, ["a", "b"])
    w.show_kinship_path.setChecked(True)
    assert not w.kinship_older_button.isEnabled()
    assert not w.kinship_younger_button.isEnabled()
    assert "Kein ausweisbarer Weg" in w.start_person_info.toPlainText()
    w.selected_list.setCurrentRow(1)
    w.remove_selected_person()
    assert not w.kinship_equivalent_checkbox.isEnabled()
    assert not w.kinship_generation_label.isEnabled()
    w.clear_selected_people()
    assert not w.start_person_info.toPlainText()
    w.deleteLater()
