from gedcom.model import GedcomDocument, Person, Family, ChildRelationship
from genealogy.start_rules import (StartPersonRules, calculate_start_person,
                                   calculate_multiple_start_persons)


def fixture():
    # A (male) + B (female) -> C; C + D -> E; E + F -> G
    people = {x: Person(xref=x, name=x, sex=s) for x, s in {
        '@A@':'M','@B@':'F','@C@':'M','@D@':'F','@E@':'F','@F@':'M','@G@':'M',
        '@H@':'F'}.items()}
    families = {
        '@F1@': Family('@F1@', husband_xref='@A@', wife_xref='@B@', child_xrefs=['@C@']),
        '@F2@': Family('@F2@', husband_xref='@C@', wife_xref='@D@', child_xrefs=['@E@']),
        '@F3@': Family('@F3@', husband_xref='@F@', wife_xref='@E@', child_xrefs=['@G@']),
    }
    for fam in families.values():
        for child in fam.child_xrefs:
            fam.child_relationships[child] = ChildRelationship(child, fam.xref)
    return GedcomDocument(people=people, families=families)


def test_all_ancestors_and_descendants():
    doc = fixture()
    result = calculate_start_person(doc, StartPersonRules('@E@', ancestors=True, descendants=True))
    assert result.people == {'@A@','@B@','@C@','@D@','@E@','@G@'}
    assert len(result.edges) == 5


def test_x_ancestor_selects_mother_then_all_ancestors():
    doc = fixture()
    result = calculate_start_person(doc, StartPersonRules('@E@', ancestors='X'))
    assert result.people == {'@E@','@D@'}
    assert result.generations['@D@'] == 1


def test_y_ancestor_selects_father_then_all_ancestors():
    doc = fixture()
    result = calculate_start_person(doc, StartPersonRules('@E@', ancestors='Y'))
    assert result.people == {'@E@','@C@','@A@','@B@'}


def test_x_descendant_selects_daughter_then_all_descendants():
    doc = fixture()
    result = calculate_start_person(doc, StartPersonRules('@C@', descendants='X'))
    assert result.people == {'@C@','@E@','@G@'}


def test_false_does_not_globally_exclude_other_start_result():
    doc = fixture()
    result = calculate_multiple_start_persons(doc, [
        StartPersonRules('@E@', ancestors=False),
        StartPersonRules('@A@', descendants=True),
    ])
    assert '@C@' in result.people


def test_multiple_starts_keep_generation_provenance_and_are_order_independent():
    doc = fixture()
    rules = [StartPersonRules('@E@', ancestors=True), StartPersonRules('@A@', descendants=True)]
    a = calculate_multiple_start_persons(doc, rules)
    b = calculate_multiple_start_persons(doc, list(reversed(rules)))
    assert a.people == b.people
    assert a.edges == b.edges
    assert ('@E@', '@A@') in a.generation_depths
    assert ('@A@', '@A@') in a.generation_depths


def test_missing_start_is_not_added_to_result_even_with_no_rules():
    result = calculate_start_person(fixture(), StartPersonRules('@MISSING@'))
    assert result.people == set()
    assert result.generations == {}
    assert result.missing_references == ['@MISSING@']


def test_excluded_start_is_not_added_to_result_even_with_no_rules():
    doc = fixture()
    doc.people['@HELPER@'] = Person('@HELPER@', name='Urahn /Placeholder/')

    result = calculate_start_person(doc, StartPersonRules('@HELPER@'))

    assert result.people == set()
    assert result.generations == {}
    assert result.excluded_references == ['@HELPER@']


def test_start_result_retains_distinct_paths_and_signed_path_generations():
    doc = fixture()
    # @A@ reaches @E@ directly and through @C@, at different depths.
    doc.families['@F4@'] = Family('@F4@', '@A@', '@H@', ['@E@'], {
        '@E@': ChildRelationship('@E@', '@F4@')
    })

    result = calculate_start_person(doc, StartPersonRules('@E@', ancestors=True))
    paths = list(result.iter_paths_to('ancestors', '@A@'))

    assert sorted(path.generations for path in paths) == [1, 2]
    assert sorted(result.path_generation('ancestors', path) for path in paths) == [-2, -1]
    assert {path.family_xrefs for path in paths} == {
        ('@F4@',), ('@F2@', '@F1@')
    }
    assert result.generations['@A@'] == 1  # legacy shortest-depth view remains intact
    assert list(result.iter_paths_to('descendants', '@A@')) == []
