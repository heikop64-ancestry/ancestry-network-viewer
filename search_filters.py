"""Search criteria independent of the Qt interface."""
from functools import lru_cache
import re


_OR = re.compile(r'(?<!\S)OR(?!\S)', re.IGNORECASE)
_NAME_SEPARATORS = re.compile(r'[\s\-‐‑]+')


def _clean(value):
    return (value or "").casefold().strip()


def name_search_key(value):
    """Treat whitespace and ordinary or Unicode hyphens as name separators."""
    return _NAME_SEPARATORS.sub(" ", _clean(value)).strip()


@lru_cache(maxsize=256)
def _search_terms(query, year, name):
    clean = name_search_key if name else _clean
    alternatives = tuple(part for term in _OR.split(query) if (part := clean(term)))
    if not alternatives:
        alternatives = (_clean(query),) if not name else tuple(filter(None, (clean(query),)))
    if year:
        alternatives = tuple(term for term in alternatives
                             if term and len(term.replace('%', '')) <= 4
                             and all(char.isdecimal() or char == '%' for char in term))
    return tuple(tuple(term.split('%')) if '%' in term else term for term in alternatives)


def _wildcard_matches(value, parts):
    first, *middle, last = parts
    if not value.startswith(first) or not value.endswith(last):
        return False
    start = len(first)
    end = len(value) - len(last)
    for part in middle:
        found = value.find(part, start, end)
        if found < 0:
            return False
        start = found + len(part)
    return start <= end


def _matches_field(value, query, *, year=False, name=False, wildcard_values=()):
    clean = name_search_key if name else _clean
    value = clean(value)
    if year and not value:
        return False
    candidates = tuple(map(clean, wildcard_values)) or (value,)
    for term in _search_terms(query, year, name):
        if isinstance(term, tuple):
            matches = any(_wildcard_matches(candidate, term) for candidate in candidates)
        else:
            matches = value.startswith(term) if year else term in value
        if matches:
            return True
    return False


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
    if given and not _matches_field(actual_given, given, name=True):
        return False
    if surname and not _matches_field(actual_surname, surname, name=True):
        return False
    if xref and not _matches_field(person.xref, xref,
                                   wildcard_values=(person.xref, person.xref.strip('@'))):
        return False
    if year and not _matches_field(birth_year(person.birth_date), year, year=True):
        return False
    if notes:
        actual = note_text if note_text is not None else "\n".join(n.text for n in getattr(person, "notes", ()))
        if not _matches_field(actual, notes):
            return False
    if place:
        actual = person_places(person) if place_text is None else place_text
        if not _matches_field(actual, place, wildcard_values=actual.splitlines() if '%' in place else ()):
            return False
    return True
