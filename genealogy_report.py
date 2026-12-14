"""Small diagnostic CLI for the v0.5.0 genealogy calculation engine."""
from __future__ import annotations
import argparse
from pathlib import Path
from gedcom.importer import import_gedcom
from genealogy.relationships import biological_ancestors, biological_descendants
from genealogy.exclusions import excluded_person_xrefs


def main() -> int:
    parser = argparse.ArgumentParser(description="Biologische Vorfahren/Nachfahren aus GEDCOM ermitteln")
    parser.add_argument("gedcom", type=Path, help="GEDCOM-Datei")
    parser.add_argument("--person", action="append", required=True, help="GEDCOM-ID; mehrfach verwendbar")
    parser.add_argument("--direction", choices=("ancestors", "descendants", "both"), default="both")
    parser.add_argument("--show-paths", action="store_true", help="Einige konkrete Pfade ausgeben")
    parser.add_argument("--path-limit", type=int, default=20, help="Maximale Zahl ausgegebener Pfade pro Zielperson")
    args = parser.parse_args()

    doc = import_gedcom(args.gedcom)
    excluded = excluded_person_xrefs(doc)
    print(f"Import: {len(doc.people)} Personen, {len(doc.families)} Familien, {len(doc.diagnostics)} Importhinweise")
    print(f"Genealogische Berechnung: {len(excluded)} künstliche Hilfspersonen ausgeschlossen (GEDCOM unverändert)")
    for direction in (("ancestors", "descendants") if args.direction == "both" else (args.direction,)):
        result = biological_ancestors(doc, args.person) if direction == "ancestors" else biological_descendants(doc, args.person)
        label = "Vorfahren" if direction == "ancestors" else "Nachfahren"
        print(f"\n{label}: {len(result.person_xrefs)} eindeutige Personen, {len(result.edges)} biologische Eltern-Kind-Kanten")
        print(f"Kürzeste Generationstiefe: {max(result.generations.values(), default=0)}; erkannte Zyklen: {len(result.cycles)}")
        if result.missing_references:
            print("Nicht gefundene Start-IDs:", ", ".join(result.missing_references))
        if result.excluded_references:
            print("Ausgeschlossene künstliche Start-IDs:", ", ".join(result.excluded_references))
        if args.show_paths:
            shown = 0
            for target in sorted(result.person_xrefs, key=lambda x: (result.generations.get(x, 0), x)):
                if target in args.person:
                    continue
                for path in result.iter_paths_to(target, max_paths=args.path_limit):
                    print("  " + " -> ".join(path.person_xrefs) + f"  [Familien: {' / '.join(path.family_xrefs)}]")
                    shown += 1
                    if shown >= args.path_limit:
                        break
                if shown >= args.path_limit:
                    break
            print(f"(höchstens {shown} Pfade angezeigt; die vollständige Pfadstruktur bleibt im Ergebnisgraphen erhalten)")
        for cycle in result.cycles[:5]:
            print("Zyklus:", " -> ".join(cycle))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
