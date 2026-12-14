"""Central rules for excluding legacy synthetic GEDCOM helper people."""
from __future__ import annotations

import re
from gedcom.model import GedcomDocument


_URAHN_GIVEN_NAME = re.compile(r"^\s*urahn\d*\b", re.IGNORECASE)
_VIRTUAL_GIVEN_NAME = re.compile(
    r"^\s*virtual\s+(?:master\s+)?ancestry\b", re.IGNORECASE
)


def is_legacy_synthetic_person(person) -> bool:
    """True for artificial 'Urahn' placeholders or Virtual Ancestry records."""
    raw_name = (person.name or "").strip()
    given_part = raw_name.split("/", 1)[0].strip()
    return bool(
        _URAHN_GIVEN_NAME.search(given_part)
        or _VIRTUAL_GIVEN_NAME.search(given_part)
    )


def excluded_person_xrefs(document: GedcomDocument) -> set[str]:
    """Return all legacy helper IDs, including the synthetic father of Urahn nodes.

    The parent is found through the GEDCOM family links rather than by assuming
    a particular ID or exact spelling. The source GEDCOM is never modified.
    """
    excluded = {
        xref for xref, person in document.people.items()
        if is_legacy_synthetic_person(person)
    }
    # In older exports the Urahn placeholders were attached to one synthetic
    # father. Exclude that parent even if its display name differs.
    urahn_ids = {
        xref for xref, person in document.people.items()
        if _URAHN_GIVEN_NAME.search((person.name or "").split("/", 1)[0].strip())
    }
    if urahn_ids:
        for family in document.families.values():
            if any(child in urahn_ids for child in family.child_xrefs):
                if family.husband_xref:
                    excluded.add(family.husband_xref)
    return excluded
