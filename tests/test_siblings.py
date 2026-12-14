from gedcom.model import (ChildRelationship, Family, GedcomDocument, GedcomNode,
                          Person)
from genealogy.siblings import SiblingSettings, calculate_siblings
from genealogy.start_rules import StartPersonRules, calculate_multiple_start_persons


def make_document(xrefs):
    return GedcomDocument(people={xref: Person(xref=xref) for xref in xrefs})


def add_family(document, xref, father, mother, children=(), *, relations=None, marriage=False):
    children = list(children)
    family = Family(
        xref=xref,
        husband_xref=father,
        wife_xref=mother,
        child_xrefs=children,
        raw_record=GedcomNode(0, "FAM", xref=xref,
                              children=[GedcomNode(1, "MARR")] if marriage else []),
    )
    for child in children:
        father_rel, mother_rel = (relations or {}).get(child, ("birth", "birth"))
        family.child_relationships[child] = ChildRelationship(
            child, xref, father_rel, mother_rel
        )
    document.families[xref] = family
    return family


def calculate_for(document, start="@ROOT@", settings=None):
    base = calculate_multiple_start_persons(
        document, [StartPersonRules(start, ancestors=True)]
    )
    return base, calculate_siblings(document, base, settings)


def test_boundary_one_splits_ranges_without_cutting_direct_ancestry():
    doc = make_document([
        "@ROOT@", "@P@", "@M@", "@GP@", "@GM@", "@GGP@", "@GGM@",
        "@GGGP@", "@GGGM@", "@P_SIB@", "@GP_SIB@", "@GGP_SIB@",
    ])
    add_family(doc, "@F0@", "@P@", "@M@", ["@ROOT@"])
    add_family(doc, "@F1@", "@GP@", "@GM@", ["@P@", "@P_SIB@"])
    add_family(doc, "@F2@", "@GGP@", "@GGM@", ["@GP@", "@GP_SIB@"])
    add_family(doc, "@F3@", "@GGGP@", "@GGGM@", ["@GGP@", "@GGP_SIB@"])

    base, before = calculate_for(doc, settings=SiblingSettings(-2, "none", "all"))
    _, after = calculate_for(doc, settings=SiblingSettings(-2, "all", "none"))

    assert {"@P_SIB@", "@GP_SIB@"} <= before.people
    assert "@GGP_SIB@" not in before.people
    assert before.start_results["@ROOT@"].provenance["@GP_SIB@"]
    assert "@GGP_SIB@" in after.people
    assert "@P_SIB@" not in after.people
    assert "@GP_SIB@" not in after.people
    # Grenze 1 never truncates the direct ancestry result.
    assert {"@GGP@", "@GGGP@"} <= base.people


def test_sibling_filters_add_only_the_immediate_family_unit():
    doc = make_document([
        "@ROOT@", "@P@", "@M@", "@GP@", "@GM@", "@PARTNERED_SIB@",
        "@PARTNER@", "@SIB_CHILD@", "@GRANDCHILD@", "@CHILD_SIB@",
        "@BIO_CHILD@", "@ADOPTED_SIB@", "@ADOPTED_CHILD@", "@ADOPTIVE_PARTNER@",
    ])
    add_family(doc, "@F0@", "@P@", "@M@", ["@ROOT@"])
    add_family(doc, "@F1@", "@GP@", "@GM@", [
        "@P@", "@PARTNERED_SIB@", "@CHILD_SIB@", "@ADOPTED_SIB@",
    ])
    add_family(doc, "@FPART@", "@PARTNERED_SIB@", "@PARTNER@", marriage=True)
    add_family(doc, "@FCHILD@", "@PARTNERED_SIB@", "@PARTNER@", ["@SIB_CHILD@"])
    add_family(doc, "@FGRAND@", "@SIB_CHILD@", "@PARTNER@", ["@GRANDCHILD@"])
    add_family(doc, "@FCHILDSIB@", "@CHILD_SIB@", None, ["@BIO_CHILD@"])
    add_family(
        doc, "@FADOPT@", "@ADOPTED_SIB@", "@ADOPTIVE_PARTNER@", ["@ADOPTED_CHILD@"],
        relations={"@ADOPTED_CHILD@": ("adopted", "adopted")},
    )

    _, partnered = calculate_for(doc, settings=SiblingSettings(-2, "none", "partnered"))
    _, biological_children = calculate_for(
        doc, settings=SiblingSettings(-2, "none", "biological_children")
    )

    assert "@PARTNERED_SIB@" in partnered.people
    assert "@PARTNER@" in partnered.people
    assert "@SIB_CHILD@" in partnered.people
    assert "@GRANDCHILD@" not in partnered.people
    assert "@CHILD_SIB@" not in partnered.people
    assert any(edge.relationship_type == "marriage" for edge in partnered.partner_edges)
    assert "@ADOPTED_SIB@" in partnered.people  # HUSB/WIFE documents partnership without MARR.
    assert any(edge.relationship_type == "partnership" for edge in partnered.partner_edges)

    assert {"@PARTNERED_SIB@", "@CHILD_SIB@"} <= biological_children.people
    assert "@BIO_CHILD@" in biological_children.people
    assert "@ADOPTED_SIB@" not in biological_children.people
    assert "@ADOPTED_CHILD@" not in biological_children.people
    assert "@GRANDCHILD@" not in biological_children.people


def test_only_biological_shared_parents_count_and_duplicate_discovery_is_preserved():
    doc = make_document([
        "@ROOT@", "@P@", "@M@", "@GP@", "@GM@", "@GM2@", "@GM3@",
        "@FULL_SIB@", "@HALF_SIB@", "@HALF_SIB_MOTHER@", "@SOCIAL_SIB@",
        "@OTHER_FATHER@",
    ])
    add_family(doc, "@FROOT@", "@P@", "@M@", ["@ROOT@"])
    add_family(doc, "@FFULL@", "@GP@", "@GM@", ["@P@", "@FULL_SIB@"])
    add_family(doc, "@FHALF@", "@GP@", "@GM2@", ["@HALF_SIB@"])
    add_family(doc, "@FHALFMOTHER@", "@OTHER_FATHER@", "@GM@", ["@HALF_SIB_MOTHER@"])
    add_family(
        doc, "@FSOCIAL@", "@GP@", "@GM3@", ["@SOCIAL_SIB@"],
        relations={"@SOCIAL_SIB@": ("adopted", "adopted")},
    )

    _, result = calculate_for(doc, settings=SiblingSettings(-2, "none", "all"))

    assert {"@FULL_SIB@", "@HALF_SIB@", "@HALF_SIB_MOTHER@"} <= result.people
    assert "@SOCIAL_SIB@" not in result.people
    assert len(result.start_results["@ROOT@"].provenance["@FULL_SIB@"]) == 2
    assert len({edge.parent_xref for edge in result.start_results["@ROOT@"].parent_edges
                if edge.child_xref == "@FULL_SIB@"}) == 2


def test_sibling_union_is_independent_of_start_person_order():
    doc = make_document([
        "@ROOT1@", "@ROOT2@", "@P1@", "@P2@", "@GP@", "@GM@", "@AUNT@",
    ])
    add_family(doc, "@FROOT1@", "@P1@", "@GP@", ["@ROOT1@"])
    add_family(doc, "@FROOT2@", "@P2@", "@GM@", ["@ROOT2@"])
    add_family(doc, "@FPARENTS@", "@GP@", "@GM@", ["@P1@", "@P2@", "@AUNT@"])
    settings = SiblingSettings(-2, "none", "all")

    forward_base = calculate_multiple_start_persons(doc, [
        StartPersonRules("@ROOT1@", ancestors=True),
        StartPersonRules("@ROOT2@", ancestors=True),
    ])
    reverse_base = calculate_multiple_start_persons(doc, [
        StartPersonRules("@ROOT2@", ancestors=True),
        StartPersonRules("@ROOT1@", ancestors=True),
    ])
    forward = calculate_siblings(doc, forward_base, settings)
    reverse = calculate_siblings(doc, reverse_base, settings)

    assert forward.people == reverse.people
    assert forward.parent_edges == reverse.parent_edges
    assert forward.partner_edges == reverse.partner_edges
    assert forward.people == {
        "@ROOT1@", "@ROOT2@", "@P1@", "@P2@", "@GP@", "@GM@", "@AUNT@"
    }


def test_sibling_rules_are_independent_from_ordinary_ancestor_scope():
    doc = make_document(["@ROOT@", "@P@", "@M@", "@GP@", "@GM@", "@AUNT@"])
    add_family(doc, "@F0@", "@P@", "@M@", ["@ROOT@"])
    add_family(doc, "@F1@", "@GP@", "@GM@", ["@P@", "@AUNT@"])
    base = calculate_multiple_start_persons(doc, [StartPersonRules("@ROOT@")])

    result = calculate_siblings(doc, base, SiblingSettings(-2, "none", "all"))

    assert "@AUNT@" not in base.people
    assert {"@ROOT@", "@P@", "@GP@", "@AUNT@"} <= result.people
    assert any(edge.child_xref == "@ROOT@" and edge.parent_xref == "@P@"
               for edge in result.parent_edges)


def test_before_and_after_modes_apply_to_distinct_paths_to_same_ancestor():
    doc = make_document([
        "@ROOT@", "@P@", "@M@", "@GP@", "@GM@", "@GGP@", "@GGM@",
        "@DIRECT_OTHER_PARENT@", "@U@", "@UM@", "@GGP_SIB@",
    ])
    add_family(doc, "@F0@", "@P@", "@M@", ["@ROOT@"])
    add_family(doc, "@F1@", "@GP@", "@GM@", ["@P@"])
    add_family(doc, "@F2@", "@GGP@", "@GGM@", ["@GP@"])
    # Multiple documented parentage gives @GGP@ paths at generations -1 and -3.
    add_family(doc, "@FDIRECT@", "@GGP@", "@DIRECT_OTHER_PARENT@", ["@ROOT@"])
    add_family(doc, "@FSIB@", "@U@", "@UM@", ["@GGP@", "@GGP_SIB@"])

    base, siblings = calculate_for(doc, settings=SiblingSettings(-2, "all", "none"))
    selected = siblings.start_results["@ROOT@"]
    paths = list(selected.iter_paths_to_branchpoint("@GGP_SIB@"))

    assert "@GGP_SIB@" in selected.people
    assert {path.generations for path in paths} == {1, 3}
    assert {p.selection_range for p in selected.provenance["@GGP_SIB@"]} == {"after"}
    assert {p.ancestor_generation for p in selected.provenance["@GGP_SIB@"]} == {-3}
    assert "@GGP@" in base.people
