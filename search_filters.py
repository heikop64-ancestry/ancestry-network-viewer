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

def matches_person(person, given="", surname="", year="", xref=""):
    actual_given, actual_surname = name_parts(person)
    if given and _clean(given) not in _clean(actual_given):
        return False
    if surname and _clean(surname) not in _clean(actual_surname):
        return False
    if xref and _clean(xref) not in _clean(person.xref):
        return False
    if year:
        if not year.isdecimal() or len(year) > 4:
            return False
        if not birth_year(person.birth_date).startswith(year):
            return False
    return True
