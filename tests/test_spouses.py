from gedcom.model import Family, GedcomDocument, GedcomNode, Person
from genealogy.spouses import SpouseSettings, calculate_ancestor_spouses, calculate_spouses
from genealogy.mrca import MRCASettings, calculate_mrca_for_starts
from genealogy.layout_adapter import build_layout_input
from genealogy.start_rules import StartPersonRules, calculate_multiple_start_persons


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
