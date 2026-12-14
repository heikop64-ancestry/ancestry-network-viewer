"""Diagnostic CLI for ancestor, descendant, sibling and side-line rules."""
from __future__ import annotations

import argparse
from pathlib import Path

from gedcom.importer import import_gedcom
from genealogy.side_lines import SideLineSettings, calculate_side_lines
from genealogy.siblings import SiblingSettings, calculate_siblings
from genealogy.start_rules import StartPersonRules, calculate_multiple_start_persons
from genealogy.mrca import MRCASettings, calculate_mrca


_SIBLING_MODES = ("none", "all", "partnered", "biological_children")
_BOUNDARIES = {-1, -2, -3, -4, "all"}


def parse_scope(value: str):
    value = value.strip().lower()
    if value in {"true", "all", "ja"}:
        return True
    if value in {"false", "none", "nein"}:
        return False
    if value in {"x", "y"}:
        return value.upper()
    raise argparse.ArgumentTypeError("Erlaubt: all, none, X oder Y")


def parse_boundary(value: str) -> int | str:
    normalized = value.strip().lower()
    if normalized == "all":
        return "all"
    try:
        number = int(normalized)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("Erlaubt: -1, -2, -3, -4 oder all") from exc
    if number not in _BOUNDARIES:
        raise argparse.ArgumentTypeError("Erlaubt: -1, -2, -3, -4 oder all")
    return number


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Genealogische Regeln und verbindende Seitenlinien diagnostizieren"
    )
    parser.add_argument("gedcom", type=Path)
    parser.add_argument(
        "--start", action="append", nargs=3,
        metavar=("GEDCOM_ID", "VORFAHREN", "NACHFAHREN"), required=True,
        help="Regel je Startperson, z.B. --start @I123@ all none",
    )
    parser.add_argument(
        "--siblings-boundary1", type=parse_boundary, default=-2, metavar="GENERATION",
        help="Grenze 1: -1, -2, -3, -4 oder all (Standard: -2)",
    )
    parser.add_argument(
        "--siblings-before", choices=_SIBLING_MODES, default="none",
        help="Filter für Geschwister im Bereich vor Grenze 1 (Standard: none)",
    )
    parser.add_argument(
        "--siblings-after", choices=_SIBLING_MODES, default="none",
        help="Filter für Geschwister im Bereich nach Grenze 1 (Standard: none)",
    )
    parser.add_argument(
        "--side-lines-for", action="append", default=[], metavar="GEDCOM_ID",
        help="Seitenliniensuche für diese Startperson aktivieren; mehrfach verwendbar",
    )
    parser.add_argument(
        "--side-lines-boundary2", type=parse_boundary, default=-3, metavar="GENERATION",
        help="Grenze 2: -1, -2, -3, -4 oder all (Standard: -3)",
    )
    parser.add_argument(
        "--show-provenance", action="store_true",
        help="Ausgewählte Geschwister-, Seitenlinien- und MRCA-Provenienz ausgeben",
    )
    parser.add_argument("--mrca", action="store_true",
                        help="Paarweise gemeinsame Vorfahren/Verbindungen einbeziehen")
    parser.add_argument("--mrca-mode", choices=("all", "youngest"), default="all",
                        help="all oder youngest (Standard: all; nur mit --mrca)")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    rules = [StartPersonRules(xref, parse_scope(anc), parse_scope(desc))
             for xref, anc, desc in args.start]
    start_ids = {rule.person_xref for rule in rules}
    unknown_side_line_ids = sorted(set(args.side_lines_for) - start_ids)
    if unknown_side_line_ids:
        parser.error("--side-lines-for muss eine angegebene Startperson bezeichnen: "
                     + ", ".join(unknown_side_line_ids))

    doc = import_gedcom(args.gedcom)
    result = calculate_multiple_start_persons(doc, rules)
    sibling_result = calculate_siblings(
        doc, result,
        SiblingSettings(args.siblings_boundary1, args.siblings_before, args.siblings_after),
    )
    side_line_result = calculate_side_lines(
        doc, result, set(args.side_lines_for), SideLineSettings(args.side_lines_boundary2)
    )
    mrca_result = calculate_mrca(result, MRCASettings(args.mrca_mode)) if args.mrca else None
    people = result.people | sibling_result.people | side_line_result.people
    edges = result.edges | sibling_result.parent_edges | side_line_result.edges
    if mrca_result is not None:
        people.update(mrca_result.people)
        edges.update(mrca_result.edges)
    print(f"Import: {len(doc.people)} Personen, {len(doc.families)} Familien")
    print(f"Zusammengeführt: {len(people)} Personen, {len(edges)} biologische Eltern-Kind-Kanten, "
          f"{len(sibling_result.partner_edges)} Partnerverbindungen")
    print(f"Geschwister: Grenze 1 {args.siblings_boundary1}; "
          f"vor={args.siblings_before}, nach={args.siblings_after}")
    print(f"Seitenlinien: Grenze 2 {args.side_lines_boundary2}; "
          f"aktiviert für {', '.join(args.side_lines_for) if args.side_lines_for else 'keine Startpersonen'}")
    if mrca_result is not None:
        pair_count = sum(bool(pair.connections) for pair in mrca_result.pairs.values())
        connection_count = sum(len(pair.connections) for pair in mrca_result.pairs.values())
        print(f"MRCA: Modus {args.mrca_mode}; {pair_count} verbundene Paare, "
              f"{connection_count} ausgewählte gemeinsame Vorfahren")

    for xref, item in result.start_results.items():
        person = doc.people.get(xref)
        label = person.name if person else xref
        sibling_item = sibling_result.start_results.get(xref)
        per_start_people = item.people | (sibling_item.people if sibling_item else set())
        per_start_edges = item.edges | (sibling_item.parent_edges if sibling_item else set())
        per_start_people |= side_line_result.per_start_people.get(xref, set())
        per_start_edges |= side_line_result.per_start_edges.get(xref, set())
        if mrca_result is not None:
            per_start_people |= mrca_result.per_start_people.get(xref, set())
            per_start_edges |= mrca_result.per_start_edges.get(xref, set())
        sibling_count = (sum(len(origins) for origins in sibling_item.provenance.values())
                         if sibling_item else 0)
        side_count = sum(1 for p in side_line_result.provenance
                         if p.start_xref == xref or p.connected_start_xref == xref)
        print(f"\n{label} [{xref}]: {len(per_start_people)} Personen, "
              f"{len(per_start_edges)} Kanten; Geschwisterpfade {sibling_count}; "
              f"Seitenlinien-Verbindungen {side_count}")
        print("Generationen der normalen Regeln (kürzeste Tiefe je Startperson):")
        for pid, depth in sorted(item.generations.items(), key=lambda pair: (pair[1], pair[0])):
            p = doc.people.get(pid)
            print(f"  {depth:>3}: {(p.name if p else pid)} [{pid}]")
        if item.missing_references:
            print("Nicht gefunden:", ", ".join(item.missing_references))
        if item.excluded_references:
            print("Ausgeschlossen:", ", ".join(item.excluded_references))

    if args.show_provenance:
        print("\nGeschwister-Provenienz:")
        for start_id, item in sibling_result.start_results.items():
            for sibling_id in sorted(item.provenance):
                for origin in sorted(item.provenance[sibling_id], key=lambda p: (
                        p.ancestor_generation, p.ancestor_xref, p.shared_parent_xref)):
                    print(f"  {start_id}: Geschwister {sibling_id} über Vorfahr "
                          f"{origin.ancestor_xref} (Gen. {origin.ancestor_generation}), "
                          f"gemeinsamer biologischer Elternteil {origin.shared_parent_xref}; "
                          f"Bereich {origin.selection_range}")
        print("Seitenlinien-Provenienz:")
        for origin in sorted(side_line_result.provenance):
            print(f"  {origin.start_xref} -> {origin.connected_start_xref}: "
                  f"Verzweigung {origin.branchpoint_xref} "
                  f"(Gen. {origin.branchpoint_generation}), gemeinsamer Ahne "
                  f"{origin.common_ancestor_xref}")
        if mrca_result is not None:
            print("MRCA-Verbindungen:")
            for pair_key, pair in sorted(mrca_result.pairs.items()):
                for connection in pair.connections:
                    print(f"  {pair_key[0]} <-> {pair_key[1]}: "
                          f"{connection.ancestor_xref}; Distanzen "
                          f"{connection.first_distance}/{connection.second_distance}; "
                          f"Wertung {connection.distance_score}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
