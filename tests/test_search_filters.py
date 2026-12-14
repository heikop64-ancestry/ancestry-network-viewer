from types import SimpleNamespace
from search_filters import birth_year, matches_person, name_parts

def p(name="Johann /Muster/", birth_date="15 MAY 1923", xref="@I123@"):
    return SimpleNamespace(name=name, given_name="", surname="", birth_date=birth_date, xref=xref)

def test_combined_filters():
    assert matches_person(p(), given="joh", surname="MUSTER", year="19", xref="I12")
    assert not matches_person(p(), given="joh", surname="Meyer", year="19")
    assert not matches_person(p(), given="joh", surname="Muster", year="18")

def test_prefix_years():
    assert all(matches_person(p(), year=x) for x in ("1", "19", "192", "1923"))
    assert not matches_person(p(), year="1924")
    assert not matches_person(p(), year="xyz")

def test_missing_or_ambiguous_year():
    assert not matches_person(p(birth_date=""), year="19")
    assert birth_year("BET 1890 AND 1900") == ""

def test_name_parts():
    assert name_parts(p()) == ("Johann", "Muster")
