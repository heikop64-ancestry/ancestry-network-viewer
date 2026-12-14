import pytest

from gedcom.model import Family, GedcomDocument, Person
from genealogy.mrca import MRCASettings, calculate_mrca_for_starts


def add_chain(doc, ancestor, start, depth):
    chain = [ancestor] + [f"{ancestor}-{start}-{i}" for i in range(1, depth)] + [start]
    for parent, child in zip(chain, chain[1:]):
        doc.people.setdefault(parent, Person(parent))
        doc.people.setdefault(child, Person(child))
        family = f"{parent}:{child}"
        doc.families[family] = Family(family, husband_xref=parent, child_xrefs=[child])


@pytest.mark.parametrize("depths,exact,capped", [((3, 4), False, True),
                                               ((5, 5), True, True),
                                               ((5, 8), True, False)])
def test_exact_generation_and_maximum_limit_are_distinct(depths, exact, capped):
    doc = GedcomDocument()
    add_chain(doc, "C", "A", depths[0])
    add_chain(doc, "C", "B", depths[1])
    pair = ("A", "B")
    exact_result = calculate_mrca_for_starts(doc, pair, MRCASettings(-5))
    capped_result = calculate_mrca_for_starts(doc, pair, MRCASettings("all", maximum_generation=-5))
    combined = calculate_mrca_for_starts(doc, pair, MRCASettings(-5, maximum_generation=-5))
    assert bool(exact_result.pairs[pair].connections) is exact
    assert bool(capped_result.pairs[pair].connections) is capped
    assert bool(combined.pairs[pair].connections) is (exact and capped)


def test_cap_is_applied_before_choosing_youngest():
    doc = GedcomDocument()
    for ancestor, depths in (("near", (2, 6)), ("eligible", (5, 5))):
        for start, depth in zip(("A", "B"), depths):
            add_chain(doc, ancestor, start, depth)
    normal = calculate_mrca_for_starts(doc, ("A", "B"), MRCASettings("youngest"))
    capped = calculate_mrca_for_starts(
        doc, ("A", "B"), MRCASettings("youngest", maximum_generation=-5))
    assert normal.pairs["A", "B"].connections[0].ancestor_xref == "near"
    assert capped.pairs["A", "B"].connections[0].ancestor_xref == "eligible"


def test_cap_excludes_long_alternative_paths_to_the_same_ancestor():
    doc = GedcomDocument()
    add_chain(doc, "C", "A", 1)
    add_chain(doc, "C", "A", 3)
    add_chain(doc, "C", "B", 2)
    result = calculate_mrca_for_starts(
        doc, ("A", "B"), MRCASettings("all", maximum_generation=-2))
    assert result.people == {"A", "B", "C", "C-B-1"}
    connection = result.pairs["A", "B"].connections[0]
    paths = list(result.iter_paths(connection, "A"))
    assert [p.person_xrefs for p in paths] == [("A", "C")]


@pytest.mark.parametrize("independent", [False, True])
def test_global_cap_applies_to_every_start_person(independent):
    doc = GedcomDocument()
    for start, depth in (("A", 2), ("B", 3), ("D", 6)):
        add_chain(doc, "C", start, depth)
    result = calculate_mrca_for_starts(
        doc, ("A", "B", "D"),
        MRCASettings("all", True, independent, maximum_generation=-5))
    assert not result.common_to_all_ancestor_xrefs
    assert not result.common_to_all_edges
    assert result.pairs["A", "B"].connections
    assert not result.pairs["A", "D"].connections


def test_independent_side_must_itself_fit_the_cap():
    doc = GedcomDocument()
    add_chain(doc, "young", "A", 1)
    add_chain(doc, "young", "B", 1)
    add_chain(doc, "older", "young", 1)
    add_chain(doc, "older", "A", 4)
    result = calculate_mrca_for_starts(
        doc, ("A", "B"), MRCASettings("all", independent_paths=True, maximum_generation=-3))
    assert {c.ancestor_xref for c in result.pairs["A", "B"].connections} == {"young"}
    assert "older" not in result.people


@pytest.mark.parametrize("limit", [0, 5, -16, True, None, "invalid"])
def test_invalid_limits_are_rejected(limit):
    with pytest.raises(ValueError):
        MRCASettings(maximum_generation=limit)
