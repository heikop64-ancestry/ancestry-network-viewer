from gedcom.model import Family, GedcomDocument, GedcomNode, Person
from genealogy.side_lines import SideLineSettings, calculate_side_lines
from genealogy.start_rules import StartPersonRules, calculate_multiple_start_persons


def _document():
    ids = ["@A@", "@B@", "@C@", "@PA@", "@PB@", "@PC@", "@GA@", "@GB@",
           "@GC@", "@GGA@", "@GGB@", "@GGC@", "@LINK@", "@LINK2@"]
    doc = GedcomDocument(people={xref: Person(xref=xref) for xref in ids})

    def family(xref, father, mother, children):
        fam = Family(xref=xref, husband_xref=father, wife_xref=mother,
                     child_xrefs=list(children), raw_record=GedcomNode(0, "FAM", xref=xref))
        doc.families[xref] = fam

    family("@FA@", "@PA@", "@GA@", ["@A@"])
    family("@FPA@", "@GGA@", "@LINK@", ["@PA@"])
    family("@FB@", "@PB@", "@GB@", ["@B@"])
    family("@FPB@", "@GGB@", "@LINK2@", ["@PB@"])
    family("@FLINK@", "@GGC@", None, ["@LINK@", "@LINK2@"])
    family("@FC@", "@PC@", "@GC@", ["@C@"])
    return doc


def _calc(doc):
    return calculate_multiple_start_persons(doc, [
        StartPersonRules("@A@", ancestors=True),
        StartPersonRules("@B@", ancestors=True),
        StartPersonRules("@C@", ancestors=True),
    ])



def test_side_lines_include_only_paths_that_connect_within_the_limit():
    doc = _document()
    result = calculate_side_lines(doc, _calc(doc), {'@A@'}, SideLineSettings(-3))
    assert '@B@' in result.people and '@C@' not in result.people
    assert {'@PA@', '@LINK@', '@GGC@', '@PB@', '@LINK2@'} <= result.people
    assert '@GGA@' not in result.people and '@GGB@' not in result.people
    assert any(p.start_xref == '@A@' and p.connected_start_xref == '@B@'
               and p.branchpoint_xref == '@PA@' for p in result.provenance)


def test_limit_applies_to_the_whole_path_not_only_its_branchpoint():
    doc = _document()
    calculation = _calc(doc)
    # The first branchpoint is one step back, but its connector is three
    # steps back. A shallow boundary must therefore reject the whole route.
    for limit in (-1, -2):
        result = calculate_side_lines(doc, calculation, {'@A@'}, SideLineSettings(limit))
        assert not result.people and not result.edges and not result.provenance
    result = calculate_side_lines(doc, calculation, {'@A@'}, SideLineSettings(-3))
    assert result.provenance and '@GGC@' in result.people
    assert all(abs(depth) <= 3 for generations in result.per_start_generations.values()
               for depth in generations.values())


def test_deeper_limit_and_all_never_remove_existing_valid_paths():
    doc = _document()
    calculation = _calc(doc)
    results = [calculate_side_lines(doc, calculation, {'@A@'}, SideLineSettings(limit))
               for limit in (-1, -2, -3, -4, 'all')]
    for near, deeper in zip(results, results[1:]):
        assert near.people <= deeper.people and near.edges <= deeper.edges
    assert results[-1].people == results[-2].people == results[-3].people
