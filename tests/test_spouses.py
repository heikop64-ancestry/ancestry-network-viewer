from dataclasses import replace
from types import SimpleNamespace

from gedcom.model import Family, GedcomDocument, GedcomNode, Person
from genealogy.spouses import SpouseSettings, calculate_ancestor_spouses, calculate_spouses
from genealogy.mrca import MRCASettings, calculate_mrca_for_starts
from genealogy.layout_adapter import build_layout_input
from genealogy.siblings import SiblingSettings, calculate_siblings
from genealogy.start_rules import StartPersonRules, calculate_multiple_start_persons
from test_relationship_view import window


def _family(xref, first, second, married):
    record = GedcomNode(0, "FAM", xref=xref)
    if married:
        record.children.append(GedcomNode(1, "MARR", "Y"))
    return Family(xref, husband_xref=first, wife_xref=second, raw_record=record)


def test_spouse_option_adds_one_hop_and_preserves_relationship_type():
    people = {xref: Person(xref, name=xref) for xref in ("@A@", "@B@", "@C@", "@D@")}
    document = GedcomDocument(people=people, families={
        "@F1@": _family("@F1@", "@A@", "@B@", True),
        "@F2@": _family("@F2@", "@B@", "@C@", True),
        "@F3@": _family("@F3@", "@A@", "@D@", False),
    })
    before = [(family.xref, family.husband_xref, family.wife_xref)
              for family in document.families.values()]

    result = calculate_spouses(document, {"@A@"})

    assert result.people == {"@A@", "@B@", "@D@"}
    assert {(edge.person_xref, edge.partner_xref, edge.relationship_type)
            for edge in result.partner_edges} == {
                ("@A@", "@B@", "marriage"), ("@A@", "@D@", "partnership")
            }
    assert result.provenance == {"@B@": {"@A@"}, "@D@": {"@A@"}}
    assert before == [(family.xref, family.husband_xref, family.wife_xref)
                      for family in document.families.values()]


def test_spouses_of_newly_included_partners_are_not_recursively_added():
    document = GedcomDocument(
        people={xref: Person(xref) for xref in ("@A@", "@B@", "@C@")},
        families={"@F1@": _family("@F1@", "@A@", "@B@", True),
                  "@F2@": _family("@F2@", "@B@", "@C@", True)},
    )
    result = calculate_spouses(document, {"@A@"})
    assert result.people == {"@A@", "@B@"}
    assert len(result.partner_edges) == 1


def test_spouse_edges_are_passed_through_to_layout_as_typed_edges():
    document = GedcomDocument(
        people={"@A@": Person("@A@", name="A"), "@B@": Person("@B@", name="B")},
        families={"@F@": _family("@F@", "@A@", "@B@", True)},
    )
    calculation = calculate_multiple_start_persons(
        document, [StartPersonRules("@A@", ancestors=False)]
    )
    spouses = calculate_spouses(document, calculation.people)
    layout = build_layout_input(document, calculation, spouses=spouses)
    assert {node.xref for node in layout.nodes} == {"@A@", "@B@"}
    assert [(edge.relationship_type, edge.source_xref, edge.target_xref)
            for edge in layout.edges] == [("marriage", "@A@", "@B@")]


def test_spouse_limit_does_not_expand_a_fifth_generation_mrca_tree():
    doc = GedcomDocument()
    def add_family(father, mother, children):
        family_id = f"{father}:{mother}"
        for pid in (father, mother, *children):
            doc.people.setdefault(pid, Person(pid))
        doc.families[family_id] = Family(
            family_id, husband_xref=father, wife_xref=mother, child_xrefs=children)

    for side in ("a", "b"):
        child = side
        for depth in range(1, 6):
            parent = "shared" if depth == 5 else f"{side}{depth}"
            add_family(parent, f"{side}partner{depth}", [child])
            child = parent
    for depth in range(6, 9):
        parent = f"older{depth}"
        add_family(parent, f"olderpartner{depth}", [child])
        child = parent
    # This additional union tests that only one partner hop is followed.
    add_family("outside", "apartner1", [])
    calc = calculate_multiple_start_persons(doc, [
        StartPersonRules("a", False), StartPersonRules("b", False)])
    mrca = calculate_mrca_for_starts(doc, ("a", "b"), MRCASettings("youngest"))
    visible = calc.people | mrca.people
    original = set(visible)
    shallow = calculate_ancestor_spouses(
        doc, calc, SpouseSettings(True, generation_limit=-5), visible_people=visible)
    for limit in (-8, "all"):
        spouses = calculate_ancestor_spouses(
            doc, calc, SpouseSettings(True, generation_limit=limit), visible_people=visible)
        assert spouses.people == shallow.people
        assert spouses.partner_edges == shallow.partner_edges
        assert "older6" not in spouses.people and "outside" not in spouses.people
        assert not spouses.parent_edges
        layout = build_layout_input(doc, calc, mrca=mrca, spouses=spouses)
        assert {n.xref for n in layout.nodes} == visible | spouses.people
    assert visible == original
    restricted = calculate_ancestor_spouses(
        doc, calc, SpouseSettings(True, only_selected_ancestors=True),
        visible_people=visible)
    assert not restricted.people
    own = calculate_ancestor_spouses(
        doc, calc, SpouseSettings(include_own=True), visible_people=visible)
    assert not own.people
    filtered = calculate_ancestor_spouses(
        doc, calc, SpouseSettings(True, generation_limit=-1), visible_people=visible)
    assert "apartner1" in filtered.people and "apartner2" not in filtered.people


def _sibling_line_document():
    doc = GedcomDocument()
    for parent, children in (
        ("common", ["great", "great_sibling"]),
        ("great", ["grand"]), ("grand", ["parent"]), ("parent", ["start"]),
        ("great_sibling", ["older"]), ("older", ["nearer"]), ("nearer", ["young"]),
    ):
        for pid in (parent, *children):
            doc.people.setdefault(pid, Person(pid))
        doc.families[parent] = Family(parent, husband_xref=parent, child_xrefs=children)
    for first, second in (
        ("older", "older_partner"), ("nearer", "nearer_partner"), ("young", "young_partner"),
        ("young_partner", "unrelated_partner"), ("start", "own_partner"),
    ):
        doc.people.setdefault(second, Person(second))
        doc.families[second] = _family(second, first, second, married=False)
    return doc


def test_sibling_line_partners_use_each_persons_generation_not_branch_origin():
    doc = _sibling_line_document()
    calculation = calculate_multiple_start_persons(doc, [StartPersonRules("start")])
    siblings = calculate_siblings(
        doc, calculation, SiblingSettings(generation_boundary="all", after_mode="biological_descendants"))
    assert {"older", "nearer", "young"} <= siblings.people
    assert not siblings.people & {"older_partner", "nearer_partner", "young_partner"}
    options = SpouseSettings(True, generation_limit=-1, include_sibling_lines=True)
    filtered = calculate_ancestor_spouses(doc, calculation, options, siblings=siblings)
    assert set(filtered.provenance) == {"nearer_partner", "young_partner"}
    layout = build_layout_input(doc, calculation, siblings=siblings, spouses=filtered)
    assert {node.xref for node in layout.nodes} == calculation.people | siblings.people | filtered.people
    extended = calculate_ancestor_spouses(
        doc, calculation, replace(options, generation_limit=-2), siblings=siblings)
    assert set(extended.provenance) == {"older_partner", "nearer_partner", "young_partner"}
    off = calculate_ancestor_spouses(
        doc, calculation, replace(options, include_sibling_lines=False), siblings=siblings)
    assert not off.people
    restricted = calculate_ancestor_spouses(
        doc, calculation, replace(options, only_selected_ancestors=True), siblings=siblings)
    assert not restricted.people


def test_calculation_worker_applies_sibling_limit_and_passes_partner_edges_to_layout():
    from main import CalculationWorker

    doc = _sibling_line_document()
    worker = CalculationWorker(
        1, doc, [StartPersonRules("start", ancestors=True)],
        SiblingSettings(generation_boundary="all", after_mode="biological_descendants"),
        spouse_settings=SpouseSettings(
            True, only_selected_ancestors=True, generation_limit=-1, include_sibling_lines=True),
    )
    results, errors = [], []
    worker.signals.completed.connect(lambda _token, payload: results.append(payload))
    worker.signals.failed.connect(lambda _token, message: errors.append(message))
    worker.run()
    assert not errors
    [(calculation, siblings, side_lines, mrca, spouses, report)] = results
    layout = build_layout_input(doc, calculation, siblings=siblings, side_lines=side_lines,
                                mrca=mrca, spouses=spouses)
    assert {(edge.source_xref, edge.target_xref) for edge in layout.edges
            if edge.relationship_type == "partnership"} == {
                ("nearer", "nearer_partner"), ("young", "young_partner"),
            }
    assert "Partnerregel gilt auch für Geschwisterlinien: an" in report


def test_sibling_line_partner_option_restores_legacy_project_defaults_and_translation(window):
    doc = _sibling_line_document()
    window._apply_document(doc, None, ["start"])
    checkbox = window.spouse_sibling_lines_checkbox
    assert not checkbox.isChecked()
    assert not checkbox.isEnabled()
    window.always_show_spouses_checkbox.setChecked(True)
    assert checkbox.isEnabled()
    checkbox.setChecked(True)
    window.spouse_limit_combo.setCurrentIndex(window.spouse_limit_combo.findData(-1))
    window._set_language("en", persist=False)
    assert checkbox.text() == "Also apply to sibling branches"
    saved = {}
    window.project_manager = SimpleNamespace(
        project_name="Test", manifest={}, update_state=lambda **state: saved.update(state))
    window.save_project(show_message=False, check_daily_backup=False)
    assert saved["global_settings"]["spouses"]["include_sibling_lines"] is True
    window._apply_document(doc, None, ["start"], saved["start_person_rules"], saved["global_settings"])
    assert checkbox.isChecked()
    assert window.spouse_settings.generation_limit == -1
    del saved["global_settings"]["spouses"]["include_sibling_lines"]
    window._apply_document(doc, None, ["start"], saved["start_person_rules"], saved["global_settings"])
    assert not checkbox.isChecked()
