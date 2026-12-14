from dataclasses import FrozenInstanceError

import pytest

from gedcom.model import Family, GedcomDocument, GedcomNode, Person
from genealogy.layout_adapter import build_layout_input
from genealogy.layout_model import LayoutInput, LayoutNode, LayoutOptions, LayoutProfile
from genealogy.relationships import ParentEdge
from genealogy.start_rules import (
    CalculationResult, StartPersonResult, StartPersonRules,
    calculate_multiple_start_persons,
)
from genealogy.spouses import calculate_spouses


def _document():
    return GedcomDocument(
        people={
            "@P@": Person("@P@", name="Parent /Example/"),
            "@C@": Person("@C@", name="Child /Example/"),
        },
        families={
            "@F@": Family("@F@", husband_xref="@P@", child_xrefs=["@C@"]),
        },
    )


def test_layout_input_projects_calculation_without_changing_it():
    document = _document()
    calculation = calculate_multiple_start_persons(
        document, [StartPersonRules("@C@", ancestors=True)]
    )
    before = (
        set(calculation.people), set(calculation.edges),
        dict(calculation.start_results["@C@"].generations),
        tuple(calculation.start_results["@C@"].edges),
    )

    layout = build_layout_input(document, calculation)

    assert [(node.xref, node.label, node.is_start) for node in layout.nodes] == [
        ("@C@", "Child Example", True),
        ("@P@", "Parent Example", False),
    ]
    assert len(layout.edges) == 1
    edge = layout.edges[0]
    assert (edge.source_xref, edge.target_xref, edge.relationship_type) == (
        "@P@", "@C@", "biological_parent_child"
    )
    assert edge.provenance == ("calculation:@C@",)
    after = (
        set(calculation.people), set(calculation.edges),
        dict(calculation.start_results["@C@"].generations),
        tuple(calculation.start_results["@C@"].edges),
    )
    assert after == before


def test_layout_labels_include_extracted_birth_and_death_years():
    document = GedcomDocument(
        people={"@P@": Person("@P@", name="Example /Person/",
                              birth_date="ABT 1809", death_date="BET 1944 AND 1946")},
        families={},
    )
    calculation = calculate_multiple_start_persons(
        document, [StartPersonRules("@P@", ancestors=False)]
    )
    layout = build_layout_input(document, calculation)
    assert layout.nodes[0].label == "Example Person\n1809–1944"


def test_layout_uses_baptism_year_and_estimates_missing_years_privately():
    document = GedcomDocument(
        people={
            "@P@": Person("@P@", name="Parent /Example/", birth_date="1800"),
            "@C@": Person("@C@", name="Child /Example/", raw_record=GedcomNode(
                0, "INDI", children=[GedcomNode(
                    1, "BAPM", children=[GedcomNode(2, "DATE", "ABT 1830")]
                )]
            )),
            "@G@": Person("@G@", name="Grandchild /Example/"),
        },
        families={
            "@F1@": Family("@F1@", husband_xref="@P@", child_xrefs=["@C@"]),
            "@F2@": Family("@F2@", husband_xref="@C@", child_xrefs=["@G@"]),
        },
    )
    calculation = calculate_multiple_start_persons(
        document, [StartPersonRules("@G@", ancestors=True)]
    )
    layout = build_layout_input(document, calculation)
    nodes = {node.xref: node for node in layout.nodes}
    assert nodes["@C@"].layout_year == 1830
    assert not nodes["@C@"].layout_year_estimated
    assert nodes["@G@"].layout_year == 1860
    assert nodes["@G@"].layout_year_estimated
    assert "1860" not in nodes["@G@"].label


def test_layout_models_are_immutable_and_keep_profile_options():
    profile = LayoutProfile(0.5, 3.0, 2.0, 1.0)
    options = LayoutOptions(allow_short_diagonal_branches=True, profile=profile)
    assert options.allow_short_diagonal_branches
    assert profile.as_weights() == (
        ("compactness", 0.5),
        ("crossing_minimization", 3.0),
        ("keep_name_line_together", 2.0),
        ("keep_male_line_together", 1.0),
        ("width_minimization", 1.0),
    )
    with pytest.raises(FrozenInstanceError):
        options.allow_short_diagonal_branches = False


def test_layout_input_rejects_dangling_edges_and_duplicate_nodes():
    with pytest.raises(ValueError, match="doppelte Personenknoten"):
        LayoutInput((LayoutNode("@A@", "A"), LayoutNode("@A@", "A")), ())


def test_layout_adds_missing_documented_parent_edge_for_visible_family_unit():
    document = GedcomDocument(
        people={
            "@FATHER@": Person("@FATHER@", name="Father /Example/"),
            "@MOTHER@": Person("@MOTHER@", name="Mother /Example/"),
            "@CHILD@": Person("@CHILD@", name="Child /Example/"),
        },
        families={
            "@FAMILY@": Family(
                "@FAMILY@", husband_xref="@FATHER@", wife_xref="@MOTHER@",
                child_xrefs=["@CHILD@"],
            ),
        },
    )
    included_path_edge = ParentEdge("@MOTHER@", "@CHILD@", "@FAMILY@", "mother")
    start_result = StartPersonResult(
        "@CHILD@", people={"@CHILD@", "@MOTHER@"},
        edges={included_path_edge}, generations={"@CHILD@": 0, "@MOTHER@": -1},
    )
    calculation = CalculationResult(
        {"@CHILD@": start_result}, {"@CHILD@", "@MOTHER@"}, {included_path_edge}
    )
    calculation_before = (set(calculation.people), set(calculation.edges),
                          set(start_result.people), set(start_result.edges))
    spouses = calculate_spouses(document, calculation.people)

    layout = build_layout_input(document, calculation, spouses=spouses)
    assert {node.xref for node in layout.nodes} == {"@FATHER@", "@MOTHER@", "@CHILD@"}
    context_edge = next(edge for edge in layout.edges
                        if edge.source_xref == "@FATHER@" and edge.target_xref == "@CHILD@")
    assert context_edge.relationship_type == "biological_parent_child"
    assert context_edge.provenance == ("display_context:@FAMILY@",)
    assert (set(calculation.people), set(calculation.edges),
            set(start_result.people), set(start_result.edges)) == calculation_before


def test_visible_family_context_adds_one_partner_join_without_marriage_record():
    document = GedcomDocument(
        people={
            "@P1@": Person("@P1@", name="First /Parent/"),
            "@P2@": Person("@P2@", name="Second /Parent/"),
            "@C@": Person("@C@", name="Child /Person/"),
        },
        families={"@F@": Family("@F@", "@P1@", "@P2@", ["@C@"])}
    )
    calculation = calculate_multiple_start_persons(
        document, [StartPersonRules("@C@", ancestors=True)]
    )
    layout = build_layout_input(document, calculation)
    partners = [edge for edge in layout.edges
                if edge.relationship_type in {"marriage", "partnership"}]
    assert len(partners) == 1
    assert partners[0].relationship_type == "partnership"
    assert partners[0].provenance == ("family_context:@F@",)
    assert len([edge for edge in layout.edges
                if edge.relationship_type == "biological_parent_child"]) == 2


def test_visible_partnership_is_added_for_two_visible_people_without_children():
    document = GedcomDocument(
        people={"@A@": Person("@A@", name="A /Person/"),
                "@B@": Person("@B@", name="B /Person/")},
        families={"@F@": Family("@F@", "@A@", "@B@", [])},
    )
    calculation = calculate_multiple_start_persons(document, [
        StartPersonRules("@A@"), StartPersonRules("@B@"),
    ])
    layout = build_layout_input(document, calculation)
    partner_edges = [edge for edge in layout.edges
                     if edge.relationship_type in {"marriage", "partnership"}]
    assert len(partner_edges) == 1
    assert partner_edges[0].relationship_type == "partnership"
    assert partner_edges[0].provenance == ("family_context:@F@",)


def test_layout_context_edges_do_not_add_people_not_already_visible():
    document = GedcomDocument(
        people={
            "@FATHER@": Person("@FATHER@", name="Father /Example/"),
            "@MOTHER@": Person("@MOTHER@", name="Mother /Example/"),
            "@CHILD@": Person("@CHILD@", name="Child /Example/"),
        },
        families={
            "@FAMILY@": Family(
                "@FAMILY@", husband_xref="@FATHER@", wife_xref="@MOTHER@",
                child_xrefs=["@CHILD@"],
            ),
        },
    )
    calculation = calculate_multiple_start_persons(
        document, [StartPersonRules("@CHILD@", ancestors=False)]
    )
    layout = build_layout_input(document, calculation)
    assert {node.xref for node in layout.nodes} == {"@CHILD@"}
    assert layout.edges == ()

