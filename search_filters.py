"""Search criteria independent of the Qt interface."""
import re

def _clean(value):
    return (value or "").casefold().strip()

def birth_year(date):
    """Extract a GEDCOM year only if exactly one unambiguous year is present.

    Year ranges, dual years and dates containing multiple years are deliberately
    excluded to avoid false positives in prefix matching.
    """
    if not date:
        return ""
    years = re.findall(r"(?<!\d)(\d{3,4})(?!\d)", date)
    return years[0] if len(years) == 1 else ""

def name_parts(person):
    # GEDCOM NAME commonly stores surname between slashes, while GIVN/SURN
    # are often stored inside NAME rather than directly on the INDI record.
    raw = person.name or ""
    match = re.search(r"/([^/]*)/", raw)
    surname = (person.surname or (match.group(1) if match else "")).strip()
    given = (person.given_name or (raw[:match.start()] if match else raw)).strip()
    return given, surname

def person_places(person):
    """Personal event places, including baptism/burial/residence PLAC records."""
    places = [getattr(person, "birth_place", ""), getattr(person, "death_place", "")]
    record = getattr(person, "raw_record", None)
    pending = list(record.children) if record is not None else []
    while pending:
        node = pending.pop()
        if node.tag == "PLAC":
            places.append(node.value)
        # A note may mention a place but is handled by the notes filter.
        if node.tag != "NOTE":
            pending.extend(node.children)
    return "\n".join(dict.fromkeys(value.strip() for value in places if value.strip()))


def matches_person(person, given="", surname="", year="", xref="", notes="", place="",
                   note_text=None, place_text=None):
    actual_given, actual_surname = name_parts(person)
    if given and _clean(given) not in _clean(actual_given):
        return False
    if surname and _clean(surname) not in _clean(actual_surname):
        return False
    if xref and _clean(xref) not in _clean(person.xref):
        return False
    if notes:
        actual = note_text if note_text is not None else "\n".join(n.text for n in getattr(person, "notes", ()))
        if _clean(notes) not in _clean(actual):
            return False
    if place and _clean(place) not in _clean(person_places(person) if place_text is None else place_text):
        return False
    if year:
        if not year.isdecimal() or len(year) > 4:
            return False
        if not birth_year(person.birth_date).startswith(year):
            return False
    return True
