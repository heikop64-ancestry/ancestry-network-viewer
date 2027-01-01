"""Transport adapter for the mobile UI. Genealogy rules live in the shared modules."""

import json
from pathlib import Path
from unicodedata import combining, normalize

from gedcom.importer import import_gedcom
from genealogy.exclusions import excluded_person_xrefs
from genealogy.kinship import KinshipIndex, select_connection_catalog
from genealogy.relative_search import (
    MAX_DEGREE, MAX_GENERATION, RELATIONS, RelativeSearchSettings,
    describe_relative_partner, search_relative_partners, search_relatives,
)
from i18n import set_language, tr
from search_filters import name_parts


def _search_key(text):
    return "".join(c for c in normalize("NFKD", text.casefold()) if not combining(c))


class Session:
    def __init__(self):
        self.document = None
        self.index = None
        self.directory = {}
        self.lookup = {}

    def load(self, path):
        doc = import_gedcom(Path(path))
        available = doc.people.keys() - excluded_person_xrefs(doc)
        if not available:
            raise ValueError(tr("Keine verwendbaren Personen in der GEDCOM-Datei."))
        directory = {}
        for pid in available:
            person = doc.people[pid]
            given, surname = name_parts(person)
            directory[pid] = {
                "id": pid, "name": " ".join(filter(None, (given, surname))) or pid,
                "surname": surname, "birth": person.birth_date, "death": person.death_date,
            }
        self.document = doc
        self.index = KinshipIndex(doc)
        self.directory = dict(sorted(directory.items(), key=lambda item: (
            _search_key(item[1]["surname"]), _search_key(item[1]["name"]), item[0],
        )))
        self.lookup = {pid: _search_key(f'{person["name"]} {person["birth"]} {pid}')
                       for pid, person in self.directory.items()}
        return {"people": len(directory), "families": len(doc.families), "version": doc.version}

    def people(self, query):
        words = _search_key(query).split()
        return [self.directory[pid] for pid, searchable in self.lookup.items()
                if all(word in searchable for word in words)][:25]

    def _connection(self, first, second, entry):
        people = self.directory
        left, ancestors, right = next(self.index.paths_for_connections(first, second, (entry,)))
        return {
            "term": self.index.describe_path_connection(
                first, second, self.document.people[second].sex, entry),
            "label": entry.label,
            "left": [people[pid] for pid in left],
            "ancestors": [people[pid] for pid in ancestors],
            "right": [people[pid] for pid in right],
        }

    def relationships(self, first, second, show_partners=False):
        if first not in self.directory or second not in self.directory or first == second:
            raise ValueError(tr("Bitte zwei verschiedene Personen auswählen."))
        entries = select_connection_catalog(
            self.index.connection_catalog((first, second), representatives_only=True))
        sex = self.document.people[second].sex
        answer = {
            "summary": self.index.describe(first, second, sex, connection=entries[0] if entries else None),
            "paths": [self._connection(first, second, entry) for entry in entries],
        }
        if show_partners:
            partners = search_relative_partners(
                self.document, first, (second,), index=self.index, calculate_couple_dna=False,
            )[second]
            answer["partners"] = [
                {
                    "person": self.directory[partner.person_xref],
                    "term": describe_relative_partner(
                        self.index, first, partner, self.document.people[partner.person_xref].sex),
                    "path": self._connection(first, partner.person_xref, partner.connection)
                            if partner.connection else None,
                }
                for partner in partners
            ]
        return answer

    def relatives(self, start, options):
        if start not in self.directory:
            raise ValueError(tr("Bitte eine Bezugsperson auswählen."))
        hits = search_relatives(self.document, start, RelativeSearchSettings(**options))
        groups = {}
        for hit in hits:
            person = self.directory[hit.person_xref]
            group = groups.setdefault(hit.person_xref, {"person": person, "paths": []})
            group["paths"].append(self._connection(start, hit.person_xref, hit.connection))
        return sorted(groups.values(), key=lambda group: (
            _search_key(group["person"]["surname"]), _search_key(group["person"]["name"]),
            group["person"]["id"],
        ))


_session = Session()


def dispatch(operation, payload):
    data = json.loads(payload)
    if "language" in data:
        set_language(data.pop("language"))
    if operation == "settings":
        answer = {"relations": [(key, tr(label)) for key, label, _ in RELATIONS],
                  "maxDegree": MAX_DEGREE, "maxGeneration": MAX_GENERATION}
    elif operation == "load":
        answer = _session.load(**data)
    elif operation == "people":
        answer = _session.people(**data)
    elif operation == "relationships":
        answer = _session.relationships(**data)
    elif operation == "relatives":
        answer = _session.relatives(**data)
    else:
        raise ValueError("Unknown mobile operation")
    return json.dumps(answer, ensure_ascii=False)
