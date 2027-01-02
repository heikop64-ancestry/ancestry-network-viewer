"""Transport adapter for the mobile UI. Genealogy rules live in the shared modules."""

import json
from pathlib import Path
from unicodedata import combining, normalize

from gedcom.importer import import_gedcom
from genealogy.exclusions import excluded_person_xrefs
from genealogy.kinship import KinshipIndex, select_connection_catalog
from genealogy.pedigree_format import pedigree_coefficient, pedigree_percentage
from genealogy.pedigree_relatedness import pedigree_inbreeding
from genealogy.relative_search import (
    MAX_DEGREE, MAX_GENERATION, RELATIONS, RELATIVE_SORT_ORDERS, RelativeSearchSettings,
    describe_relative_partner, reference_relatedness, relative_name_key, search_relative_partners, search_relatives,
    sort_relative_people,
)
from i18n import set_language, tr
from search_filters import birth_year, name_parts, name_search_key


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
        self.lookup = {pid: _search_key(f'{name_search_key(person["name"])} {person["birth"]} {pid}')
                       for pid, person in self.directory.items()}
        return {"people": len(directory), "families": len(doc.families), "version": doc.version}

    def people(self, query):
        words = _search_key(name_search_key(query)).split()
        if not words:
            return []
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

    def _partner(self, start, partner, *, dna=False, inbreeding=None):
        pid = partner.person_xref
        result = {
            "person": self.directory[pid],
            "term": describe_relative_partner(self.index, start, partner, self.document.people[pid].sex),
            "path": self._connection(start, pid, partner.connection) if partner.connection else None,
        }
        if dna:
            result["dna"] = "–" if pid == start else pedigree_percentage(partner.dna_relatedness)
            result["coupleDna"] = pedigree_percentage(partner.couple_relatedness)
        if inbreeding is not None:
            result["inbreeding"] = pedigree_percentage(inbreeding[pid])
        return result

    def relationships(self, first, second, show_partners=False, calculate_dna=False):
        if first not in self.directory or second not in self.directory or first == second:
            raise ValueError(tr("Bitte zwei verschiedene Personen auswählen."))
        entries = select_connection_catalog(
            self.index.connection_catalog((first, second), representatives_only=True))
        sex = self.document.people[second].sex
        answer = {
            "summary": self.index.describe(first, second, sex, connection=entries[0] if entries else None),
            "paths": [self._connection(first, second, entry) for entry in entries],
        }
        people = dict.fromkeys([second, *(person["id"] for path in answer["paths"]
                                         for side in ("left", "right") for person in path[side])])
        details = {
            pid: {"term": tr("Bezugsperson selbst") if pid == first else
                  self.index.describe(first, pid, self.document.people[pid].sex)}
            for pid in people
        }
        if show_partners:
            partners = search_relative_partners(
                self.document, first, people, calculate_dna=calculate_dna, index=self.index,
            )
            for pid, group in partners.items():
                details[pid]["partners"] = [self._partner(first, p, dna=calculate_dna) for p in group]
        if calculate_dna:
            dna = reference_relatedness(self.document, first, people)
            for pid in people:
                details[pid]["dna"] = "–" if pid == first else pedigree_percentage(dna.get(pid))
        answer["comparison"] = details[second]
        answer["details"] = details
        return answer

    def relatives(self, start, options, show_partners=False, show_inbreeding=False):
        if start not in self.directory:
            raise ValueError(tr("Bitte eine Bezugsperson auswählen."))
        settings = RelativeSearchSettings(**options)
        groups = {}
        for hit in search_relatives(self.document, start, settings):
            if hit.person_xref in self.directory:
                groups.setdefault(hit.person_xref, []).append(hit)
        partners = (search_relative_partners(
            self.document, start, groups, calculate_dna=settings.calculate_dna, index=self.index,
        ) if show_partners else {})
        inbreeding = None
        if show_inbreeding:
            displayed = (partner.person_xref for group in partners.values() for partner in group)
            inbreeding = pedigree_inbreeding(self.document, (*groups, *displayed))

        people = {}
        sort_values = {}
        names = {pid: relative_name_key(self.document.people[pid], pid) for pid in groups}
        for pid, hits in groups.items():
            result = {
                "person": self.directory[pid],
                "paths": [self._connection(start, pid, hit.connection) for hit in hits],
            }
            if show_partners:
                result["partners"] = [self._partner(start, partner, dna=settings.calculate_dna,
                                                     inbreeding=inbreeding) for partner in partners[pid]]
            if settings.calculate_dna:
                result["dna"] = pedigree_percentage(hits[0].dna_relatedness)
            if inbreeding is not None:
                result["inbreeding"] = pedigree_percentage(inbreeding[pid])
            people[pid] = result
            no_surname, surname, given, _ = names[pid]
            year = birth_year(self.directory[pid]["birth"])
            sort_values[pid] = {
                "degree": min(hit.degree for hit in hits),
                "surname": None if no_surname else (surname, given),
                "given": given or None,
                "birth": int(year) if year else None,
                "dna": pedigree_coefficient(hits[0].dna_relatedness),
                "inbreeding": pedigree_coefficient(inbreeding[pid]) if inbreeding is not None else None,
            }
        orders = {}
        for key, _ in RELATIVE_SORT_ORDERS:
            descending = key in ("dna", "inbreeding")
            if descending and not any(values[key] is not None for values in sort_values.values()):
                continue
            orders[key] = sort_relative_people(
                groups, names.__getitem__, lambda pid: sort_values[pid][key], descending=descending,
            )
        return {"people": people, "orders": orders}


_session = Session()


def dispatch(operation, payload):
    data = json.loads(payload)
    if "language" in data:
        set_language(data.pop("language"))
    if operation == "settings":
        answer = {"relations": [(key, tr(label)) for key, label, _ in RELATIONS],
                  "sortOrders": [(key, tr(label)) for key, label in RELATIVE_SORT_ORDERS],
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
