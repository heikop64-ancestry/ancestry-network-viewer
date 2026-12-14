"""Neutral internal data model for GEDCOM records."""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import Optional

@dataclass
class GedcomNode:
    level: int
    tag: str
    value: str = ""
    xref: Optional[str] = None
    children: list["GedcomNode"] = field(default_factory=list)
    raw_line: str = ""

    def all(self, tag: str) -> list["GedcomNode"]:
        return [n for n in self.children if n.tag == tag]

    def first(self, tag: str) -> Optional["GedcomNode"]:
        return next((n for n in self.children if n.tag == tag), None)

    def text(self, tag: str, default: str = "") -> str:
        n = self.first(tag)
        return n.value if n else default

@dataclass
class Note:
    text: str
    source_record: str
    level: int
    linked_xref: Optional[str] = None
    raw_node: Optional[GedcomNode] = None

@dataclass
class Person:
    xref: str
    name: str = ""
    given_name: str = ""
    surname: str = ""
    sex: str = "U"
    birth_date: str = ""
    birth_place: str = ""
    death_date: str = ""
    death_place: str = ""
    famc: list[str] = field(default_factory=list)
    fams: list[str] = field(default_factory=list)
    notes: list[Note] = field(default_factory=list)
    media_refs: list[str] = field(default_factory=list)
    raw_record: Optional[GedcomNode] = None

@dataclass
class ChildRelationship:
    child_xref: str
    family_xref: str
    father_relationship: str = "birth"
    mother_relationship: str = "birth"

@dataclass
class Family:
    xref: str
    husband_xref: Optional[str] = None
    wife_xref: Optional[str] = None
    child_xrefs: list[str] = field(default_factory=list)
    child_relationships: dict[str, ChildRelationship] = field(default_factory=dict)
    marriage_date: str = ""
    marriage_place: str = ""
    notes: list[Note] = field(default_factory=list)
    media_refs: list[str] = field(default_factory=list)
    raw_record: Optional[GedcomNode] = None

@dataclass
class MediaObject:
    xref: str
    file_path: str = ""
    form: str = ""
    media_type: str = ""
    title: str = ""
    raw_record: Optional[GedcomNode] = None

@dataclass
class GedcomDocument:
    version: str = ""
    charset: str = ""
    people: dict[str, Person] = field(default_factory=dict)
    families: dict[str, Family] = field(default_factory=dict)
    media: dict[str, MediaObject] = field(default_factory=dict)
    notes: list[Note] = field(default_factory=list)
    records: list[GedcomNode] = field(default_factory=list)
    diagnostics: list[str] = field(default_factory=list)
