from gedcom.model import GedcomDocument, Person, Family, ChildRelationship
from genealogy.relationships import biological_ancestors, biological_descendants, biological_parent_edges


def mini_doc():
    people = {f"@I{i}@": Person(f"@I{i}@") for i in range(1, 8)}
    families = {
        "@F1@": Family("@F1@", "@I1@", "@I2@", ["@I3@"], {
            "@I3@": ChildRelationship("@I3@", "@F1@", "birth", "birth")}),
        "@F2@": Family("@F2@", "@I4@", "@I5@", ["@I6@"], {
            "@I6@": ChildRelationship("@I6@", "@F2@", "adopted", "birth")}),
        # I3 is the mother of I7; I6 is not a biological child of I4.
        "@F3@": Family("@F3@", "@I4@", "@I3@", ["@I7@"], {
            "@I7@": ChildRelationship("@I7@", "@F3@", "birth", "birth")}),
    }
    return GedcomDocument(people=people, families=families)


def test_biological_ancestor_and_descendant_paths():
    doc = mini_doc()
    anc = biological_ancestors(doc, ["@I7@"]).person_xrefs
    assert anc == {"@I7@", "@I3@", "@I4@", "@I1@", "@I2@"}
    desc = biological_descendants(doc, ["@I4@"]).person_xrefs
    assert desc == {"@I4@", "@I7@"}


def test_parent_relationships_are_independent():
    edges = biological_parent_edges(mini_doc())
    pairs = {(e.parent_xref, e.child_xref) for e in edges}
    assert ("@I4@", "@I6@") not in pairs
    assert ("@I5@", "@I6@") in pairs


def test_multiple_paths_to_same_ancestor_are_preserved():
    doc = mini_doc()
    # I4 is a biological parent of I7 and also ancestor of I3 through I1? add a second route.
    doc.families["@F4@"] = Family("@F4@", "@I4@", "@I2@", ["@I3@"], {
        "@I3@": ChildRelationship("@I3@", "@F4@", "birth", "birth")})
    result = biological_ancestors(doc, ["@I7@"]).paths_to("@I4@")
    assert len(result) == 2  # direct and indirect kinship routes remain distinct
    assert {path.person_xrefs for path in result} == {
        ("@I7@", "@I4@"), ("@I7@", "@I3@", "@I4@")
    }


def test_unknown_start_and_cycle_are_reported_safely():
    doc = mini_doc()
    doc.families["@FCYCLE@"] = Family("@FCYCLE@", "@I7@", "@I1@", ["@I1@"], {
        "@I1@": ChildRelationship("@I1@", "@FCYCLE@", "birth", "birth")})
    result = biological_ancestors(doc, ["@I7@", "@UNKNOWN@"])
    assert result.missing_references == ["@UNKNOWN@"]
    assert result.cycles
    assert "@I7@" in result.person_xrefs


def test_legacy_urahn_and_virtual_ancestry_are_excluded():
    people = {
        "@IREAL@": Person("@IREAL@", name="Real /Person/"),
        "@IURAHN@": Person("@IURAHN@", name="Urahn /Placeholder/"),
        "@IVIRTUAL@": Person("@IVIRTUAL@", name="Virtual Master Ancestry //"),
    }
    family = Family("@FSYN@", "@IVIRTUAL@", None, ["@IURAHN@"], {
        "@IURAHN@": ChildRelationship("@IURAHN@", "@FSYN@", "birth", "birth")
    })
    doc = GedcomDocument(people=people, families={"@FSYN@": family})
    assert biological_parent_edges(doc) == []
    result = biological_ancestors(doc, ["@IURAHN@"])
    assert result.person_xrefs == set()
    assert result.excluded_references == ["@IURAHN@"]
