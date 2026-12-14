"""GEDCOM 5.5.1/7.0 tolerant reader with loss-preserving raw records.

The parser intentionally retains every tag and value in a tree. The normalized
objects are a convenience layer; unknown/vendor tags remain available in
GedcomDocument.records and each record's raw_record.
"""
from __future__ import annotations
from i18n import tr
from pathlib import Path
import re
from typing import Iterable
from .model import (GedcomDocument, GedcomNode, Person, Family, MediaObject,
                    Note, ChildRelationship)

_LINE = re.compile(r"^(\d+)\s+(?:(@[^\s@]+@)\s+)?([^\s]+)(?:\s(.*))?$")

class GedcomImportError(ValueError):
    pass

def _read_text(path: str | Path) -> str:
    data = Path(path).read_bytes()
    # GEDCOM CHAR is normally declared in HEAD; support common encodings.
    for enc in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    raise GedcomImportError(tr('Datei konnte nicht dekodiert werden'))

def parse_tree(text: str) -> tuple[list[GedcomNode], list[str]]:
    roots: list[GedcomNode] = []
    stack: list[GedcomNode] = []
    diagnostics: list[str] = []
    for line_no, raw in enumerate(text.splitlines(), 1):
        if not raw.strip():
            continue
        m = _LINE.match(raw)
        if not m:
            diagnostics.append(tr('Zeile {0}: nicht erkannt: {1}', f'{line_no}', f'{raw[:160]}'))
            continue
        level_s, xref, tag, value = m.groups()
        level = int(level_s)
        node = GedcomNode(level, tag, value or "", xref, raw_line=raw)
        if level == 0:
            roots.append(node)
            stack = [node]
            continue
        if not stack or level > len(stack):
            diagnostics.append(tr('Zeile {0}: ungültige Ebenenfolge (Level {1})', f'{line_no}', f'{level}'))
            continue
        while stack and stack[-1].level >= level:
            stack.pop()
        if not stack:
            diagnostics.append(tr('Zeile {0}: verwaister Datensatzknoten', f'{line_no}'))
            continue
        stack[-1].children.append(node)
        stack.append(node)
    return roots, diagnostics

def _joined_text(node: GedcomNode) -> str:
    parts = [node.value]
    for child in node.children:
        if child.tag == "CONC":
            if parts:
                parts[-1] += child.value
            else:
                parts.append(child.value)
        elif child.tag == "CONT":
            parts.append(child.value)
    return "\n".join(parts).strip()

def _notes(record: GedcomNode, record_id: str) -> list[Note]:
    out: list[Note] = []
    def walk(parent: GedcomNode):
        for child in parent.children:
            if child.tag == "NOTE":
                linked = child.value.strip() if re.fullmatch(r"@[^@]+@", child.value.strip()) else None
                out.append(Note(_joined_text(child), record_id, child.level, linked, child))
            walk(child)
    walk(record)
    return out

def _media_refs(record: GedcomNode) -> list[str]:
    refs: list[str] = []
    def walk(parent: GedcomNode):
        for child in parent.children:
            if child.tag == "OBJE" and re.fullmatch(r"@[^@]+@", child.value.strip()):
                refs.append(child.value.strip())
            walk(child)
    walk(record)
    return refs

def _event(record: GedcomNode, tag: str) -> tuple[str, str]:
    n = record.first(tag)
    if not n:
        return "", ""
    return n.text("DATE"), n.text("PLAC")

def import_gedcom(path: str | Path) -> GedcomDocument:
    text = _read_text(path)
    roots, diagnostics = parse_tree(text)
    doc = GedcomDocument(records=roots, diagnostics=diagnostics)
    head = next((r for r in roots if r.tag == "HEAD"), None)
    if head:
        gedc = head.first("GEDC")
        doc.version = gedc.text("VERS") if gedc else ""
        doc.charset = head.text("CHAR")

    for rec in roots:
        if rec.tag == "INDI" and rec.xref:
            bdate, bplace = _event(rec, "BIRT")
            ddate, dplace = _event(rec, "DEAT")
            name_node = rec.first("NAME")
            person = Person(
                xref=rec.xref,
                name=name_node.value if name_node else "",
                given_name=rec.text("GIVN"), surname=rec.text("SURN"),
                sex=rec.text("SEX", "U") or "U",
                birth_date=bdate, birth_place=bplace,
                death_date=ddate, death_place=dplace,
                famc=[n.value.strip() for n in rec.all("FAMC")],
                fams=[n.value.strip() for n in rec.all("FAMS")],
                notes=_notes(rec, rec.xref), media_refs=_media_refs(rec), raw_record=rec)
            doc.people[rec.xref] = person
            doc.notes.extend(person.notes)
        elif rec.tag == "FAM" and rec.xref:
            mdate, mplace = _event(rec, "MARR")
            fam = Family(
                xref=rec.xref,
                husband_xref=(rec.text("HUSB") or None),
                wife_xref=(rec.text("WIFE") or None),
                child_xrefs=[n.value.strip() for n in rec.all("CHIL")],
                marriage_date=mdate, marriage_place=mplace,
                notes=_notes(rec, rec.xref), media_refs=_media_refs(rec), raw_record=rec)
            for child_node in rec.all("CHIL"):
                child = child_node.value.strip()
                father_rel = child_node.text("_FREL", "birth").lower() or "birth"
                mother_rel = child_node.text("_MREL", "birth").lower() or "birth"
                fam.child_relationships[child] = ChildRelationship(
                    child, rec.xref, father_rel, mother_rel)
            doc.families[rec.xref] = fam
            doc.notes.extend(fam.notes)
        elif rec.tag == "OBJE" and rec.xref:
            file_node = rec.first("FILE")
            form = file_node.text("FORM") if file_node else ""
            media_type = file_node.text("TYPE") if file_node else ""
            obj = MediaObject(rec.xref,
                              file_path=file_node.value if file_node else "",
                              form=form, media_type=media_type,
                              title=rec.text("TITL"), raw_record=rec)
            doc.media[rec.xref] = obj

    # Collect every NOTE occurrence across the entire GEDCOM document, including
    # header/source/other record notes, not only notes attached to INDI/FAM.
    doc.notes = []
    for record in roots:
        doc.notes.extend(_notes(record, record.xref or record.tag))

    # Validate references without discarding the original values.
    for person in doc.people.values():
        for fam_id in person.famc + person.fams:
            if fam_id not in doc.families:
                doc.diagnostics.append(tr('{0}: nicht aufgelöste Familienreferenz {1}', f'{person.xref}', f'{fam_id}'))
        for media_id in person.media_refs:
            if media_id not in doc.media:
                doc.diagnostics.append(tr('{0}: nicht aufgelöste Medienreferenz {1}', f'{person.xref}', f'{media_id}'))
    for fam in doc.families.values():
        for person_id in ([fam.husband_xref] if fam.husband_xref else []) + ([fam.wife_xref] if fam.wife_xref else []) + fam.child_xrefs:
            if person_id not in doc.people:
                doc.diagnostics.append(tr('{0}: nicht aufgelöste Personenreferenz {1}', f'{fam.xref}', f'{person_id}'))
    return doc
