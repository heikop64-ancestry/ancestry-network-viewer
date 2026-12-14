from gedcom.model import Family, GedcomDocument, GedcomNode, Person
from genealogy.layout_adapter import build_layout_input
from genealogy.mrca import MRCASettings, calculate_mrca, calculate_mrca_for_starts
from genealogy.start_rules import StartPersonRules, calculate_multiple_start_persons


def _add_family(doc, xref, father, children, mother=None):
    doc.families[xref] = Family(
        xref=xref, husband_xref=father, wife_xref=mother, child_xrefs=list(children),
        raw_record=GedcomNode(0, "FAM", xref=xref),
    )


def _tied_mrca_document():
    ids = ["@A@", "@B@", "@C@", "@P1@", "@P2@", "@Q1@", "@Q2@",
           "@R1@", "@G1@", "@G2@", "@OLD@"]
    doc = GedcomDocument(people={xref: Person(xref=xref) for xref in ids})
    _add_family(doc, "@FA@", "@P1@", ["@A@"], "@P2@")
    _add_family(doc, "@FB@", "@Q1@", ["@B@"], "@Q2@")
    _add_family(doc, "@FC@", "@R1@", ["@C@"])
    children = ["@P1@", "@P2@", "@Q1@", "@Q2@", "@R1@"]
    _add_family(doc, "@FG1@", "@G1@", children)
    _add_family(doc, "@FG2@", "@G2@", children)
    _add_family(doc, "@FOLD@", "@OLD@", ["@G1@", "@G2@"])
    return doc


def test_independent_fifth_generation_requires_only_one_clear_side():
    doc = GedcomDocument()
    def chain(*people):
        for parent, child in zip(people, people[1:]):
            doc.people.setdefault(parent, Person(xref=parent))
            doc.people.setdefault(child, Person(xref=child))
            _add_family(doc, parent + child, parent, [child])

    for start in ("A", "B", "C"):
        chain("Young", start + "parent", start)
    chain("Older", "G", "H", "Young")
    chain("Inherited", "G", "H", "Young")
    chain("Older", "W", "X", "Y", "Z", "A")
    for starts, global_mode in ((["A", "B"], False), (["A", "B", "C"], True)):
        result = calculate_mrca_for_starts(doc, starts, MRCASettings(-5, global_mode, True))
        pair = result.pairs["A", "B"]
        assert [c.ancestor_xref for c in pair.connections] == ["Older"]
        assert [p.person_xrefs for p in result.iter_paths(pair.connections[0], "A")] == [
            ("A", "Z", "Y", "X", "W", "Older")]
        assert "Aparent" not in result.people
        assert "Inherited" not in result.people
        assert {"Young", "Bparent", "Older"} <= result.people
        if global_mode:
            assert result.common_to_all_ancestor_xrefs == {"Older"}
            assert all(e.child_xref != "Aparent" for e in result.common_to_all_edges)
    original = calculate_mrca_for_starts(doc, ["A", "B"], MRCASettings(-5))
    assert {"Inherited", "Older", "Aparent"} <= original.people


def test_all_and_youngest_modes_keep_pairwise_provenance_and_ties():
    doc = _tied_mrca_document()
    doc.people["@D@"] = Person(xref="@D@")
    calculation = calculate_multiple_start_persons(doc, [
        StartPersonRules("@A@", ancestors=True),
        StartPersonRules("@B@", ancestors=True),
        StartPersonRules("@C@", ancestors=True),
        StartPersonRules("@D@", ancestors=True),
    ])

    all_result = calculate_mrca(calculation, MRCASettings("all"))
    youngest = calculate_mrca(calculation, MRCASettings("youngest"))

    assert set(all_result.pairs) == {
        ("@A@", "@B@"), ("@A@", "@C@"), ("@A@", "@D@"),
        ("@B@", "@C@"), ("@B@", "@D@"), ("@C@", "@D@"),
    }
    assert {c.ancestor_xref for c in all_result.pairs[("@A@", "@B@")].connections} == {
        "@G1@", "@G2@", "@OLD@"
    }
    assert {c.ancestor_xref for c in youngest.pairs[("@A@", "@B@")].connections} == {
        "@G1@", "@G2@"
    }
    assert "@OLD@" in all_result.people
    assert "@OLD@" not in youngest.people
    assert all_result.pairs[("@A@", "@D@")].connections == ()
    assert "@D@" not in all_result.people
    connection = next(c for c in youngest.pairs[("@A@", "@B@")].connections
                      if c.ancestor_xref == "@G1@")
    assert len(list(youngest.iter_paths(connection, "@A@"))) == 2
    assert len(list(youngest.iter_paths(connection, "@B@"))) == 2

    reversed_calculation = calculate_multiple_start_persons(doc, [
        StartPersonRules("@D@", ancestors=True),
        StartPersonRules("@C@", ancestors=True),
        StartPersonRules("@B@", ancestors=True),
        StartPersonRules("@A@", ancestors=True),
    ])
    reversed_result = calculate_mrca(reversed_calculation, MRCASettings("all"))
    assert all_result.pairs.keys() == reversed_result.pairs.keys()
    assert all_result.people == reversed_result.people
    assert all_result.edges == reversed_result.edges
    assert {key: pair.connections for key, pair in all_result.pairs.items()} == {
        key: pair.connections for key, pair in reversed_result.pairs.items()
    }


def test_youngest_scoring_uses_max_distance_after_equal_distance_sum():
    doc = GedcomDocument(people={xref: Person(xref=xref) for xref in
        ("@A@", "@B@", "@AP@", "@AM@", "@BP@", "@B2@", "@B3@", "@M1@", "@M2@")})
    _add_family(doc, "@FA0@", "@AP@", ["@A@"])
    _add_family(doc, "@FA1@", "@AM@", ["@AP@"])
    _add_family(doc, "@FA2@", "@M1@", ["@AM@"])
    _add_family(doc, "@FA3@", "@M2@", ["@A@"])
    _add_family(doc, "@FB0@", "@BP@", ["@B@"])
    _add_family(doc, "@FB1@", "@M1@", ["@BP@"])
    _add_family(doc, "@FB2@", "@B2@", ["@BP@"])
    _add_family(doc, "@FB3@", "@B3@", ["@B2@"])
    _add_family(doc, "@FB4@", "@M2@", ["@B3@"])
    calculation = calculate_multiple_start_persons(doc, [
        StartPersonRules("@A@", ancestors=True),
        StartPersonRules("@B@", ancestors=True),
    ])

    result = calculate_mrca(calculation, MRCASettings("youngest"))

    candidates = result.pairs[("@A@", "@B@")].connections
    assert [(c.ancestor_xref, c.distance_score) for c in candidates] == [("@M1@", (5, 3))]


def test_mrca_uses_each_start_persons_active_ancestor_traversal():
    doc = _tied_mrca_document()
    calculation = calculate_multiple_start_persons(doc, [
        StartPersonRules("@A@", ancestors=True),
        StartPersonRules("@B@", ancestors=False),
    ])

    result = calculate_mrca(calculation)

    assert result.pairs[("@A@", "@B@")].connections == ()


def test_mrca_button_can_compute_pairwise_connections_without_ordinary_ancestors():
    doc = GedcomDocument(people={xref: Person(xref=xref) for xref in
        ("@A@", "@B@", "@C@", "@X@", "@Y@")})
    _add_family(doc, "@FAX@", "@X@", ["@A@", "@B@"])
    _add_family(doc, "@FYA@", "@Y@", ["@A@"])
    _add_family(doc, "@FYC@", "@Y@", ["@C@"])
    ordinary = calculate_multiple_start_persons(doc, [
        StartPersonRules("@A@", ancestors=False),
        StartPersonRules("@B@", ancestors=False),
        StartPersonRules("@C@", ancestors=False),
    ])

    mrca = calculate_mrca_for_starts(doc, ordinary.start_results, MRCASettings("youngest"))

    assert ordinary.people == {"@A@", "@B@", "@C@"}
    assert ordinary.edges == set()
    assert {c.ancestor_xref for c in mrca.pairs[("@A@", "@B@")].connections} == {"@X@"}
    assert {c.ancestor_xref for c in mrca.pairs[("@A@", "@C@")].connections} == {"@Y@"}
    assert mrca.pairs[("@B@", "@C@")].connections == ()
    assert mrca.people == {"@A@", "@B@", "@C@", "@X@", "@Y@"}
    assert len(mrca.edges) == 4


def test_layout_only_displays_selected_youngest_mrca_corridor():
    doc = GedcomDocument(people={xref: Person(xref=xref) for xref in
        ("@A@", "@B@", "@X@", "@OLDER@")})
    _add_family(doc, "@FX@", "@X@", ["@A@", "@B@"])
    _add_family(doc, "@FOLDER@", "@OLDER@", ["@X@"])
    ordinary = calculate_multiple_start_persons(doc, [
        StartPersonRules("@A@", ancestors=False, descendants=False),
        StartPersonRules("@B@", ancestors=False, descendants=False),
    ])
    mrca = calculate_mrca_for_starts(
        doc, ordinary.start_results, MRCASettings("youngest")
    )

    layout = build_layout_input(doc, ordinary, mrca=mrca)

    assert {node.xref for node in layout.nodes} == {"@A@", "@B@", "@X@"}
