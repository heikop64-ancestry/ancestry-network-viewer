from types import SimpleNamespace
from search_filters import birth_year, matches_person, name_parts

def p(name="Johann /Plaas/", birth_date="15 MAY 1923", xref="@I123@"):
    return SimpleNamespace(name=name, given_name="", surname="", birth_date=birth_date, xref=xref)

def test_combined_filters():
    assert matches_person(p(), given="joh", surname="PLAAS", year="19", xref="I12")
    assert not matches_person(p(), given="joh", surname="Meyer", year="19")
    assert not matches_person(p(), given="joh", surname="Plaas", year="18")

def test_prefix_years():
    assert all(matches_person(p(), year=x) for x in ("1", "19", "192", "1923"))
    assert not matches_person(p(), year="1924")
    assert not matches_person(p(), year="xyz")

def test_missing_or_ambiguous_year():
    assert not matches_person(p(birth_date=""), year="19")
    assert birth_year("BET 1890 AND 1900") == ""

def test_name_parts():
    assert name_parts(p()) == ("Johann", "Plaas")


def test_or_in_each_field_with_all_filled_fields_required():
    person = p("Johann /Haumann/")
    filters = dict(given="Peter OR Johann", surname="Westermann or Haumann",
                   year="18 OR 192", xref="I998 OR I123",
                   notes="Bäcker OR Schmied", place="Burgdorf OR Kirchdorf",
                   note_text="Gelernter Schmied", place_text="Kirchdorf\nMühlendorf")
    assert matches_person(person, **filters)
    assert not matches_person(person, **(filters | {"given": "Peter OR Martin"}))
    assert not matches_person(person, **(filters | {"notes": "Bäcker OR Gärtner"}))
    assert matches_person(p("Johann /Westermann/"), surname=filters["surname"])
    assert not matches_person(p("Johann /Meyer/"), surname="Westermann OR Haumann OR ")
    assert matches_person(p("Johann /Nordorf/"), surname="Nordorf")


def test_wildcards_cover_spelling_and_optional_separators():
    pattern = "gro%e%Herrent%ey"
    for surname in ("Große Herrenthey", "Grosse-Herrentey", "GroseHerrentey",
                    "Grosse - Herrenthey", "GroeHerrentey"):
        assert matches_person(p(f"Johann /{surname}/"), surname=pattern)
    assert not matches_person(p("Johann /Große Herrentheim/"), surname=pattern)
    assert matches_person(p("Johann /Haumann/"), surname=pattern + " OR Haum%")
    assert not matches_person(p("Johann /Haumannsen/"), surname="%mann")


def test_name_filters_treat_hyphens_and_spaces_as_equivalent():
    assert matches_person(p("Anna Maria /Große Oetringhaus/"), given="Anna-Maria", surname="Grosse-Oetringhaus")
    assert matches_person(p("Anna-Maria /Große‑Oetringhaus/"), given="Anna Maria", surname="Grosse Oetringhaus")
    assert matches_person(p("Johann /Große - Oetringhaus/"), surname="Plas OR Grosse-Oetring%")
    assert not matches_person(p("Johann /GroßeOetringhaus/"), surname="Grosse-Oetringhaus")
    assert not matches_person(p(), place="Grosse-Oetringhaus", place_text="Grosse Oetringhaus")


def test_patterns_apply_to_years_ids_notes_and_individual_places():
    assert matches_person(p(), given="Jo%n", year="18% OR 19%3", xref="I12%",
                          notes="%Pfarrer%", note_text="Notiz\nDer Pfarrer bestätigte alles.",
                          place="Mühlen%dorf", place_text="Burgdorf\nMühlendorf\nKirchdorf")
    assert not matches_person(p(), year="%23 OR 18%", notes="%Bäcker%", note_text="Pfarrer")
    assert not matches_person(p(birth_date="BET 1890 AND 1900"), year="18% OR 19%")
    assert not matches_person(p(), year="19x% OR 18%")
