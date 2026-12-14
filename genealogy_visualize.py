"""Create a visual SVG/DOT report for biological ancestors or descendants."""
from __future__ import annotations
import argparse
from pathlib import Path
from gedcom.importer import import_gedcom
from genealogy.relationships import biological_ancestors, biological_descendants
from genealogy.metrics import calculate_graph_metrics
from genealogy.visualization import export_graphviz
from genealogy.exclusions import excluded_person_xrefs


def main() -> int:
    parser = argparse.ArgumentParser(description="Genealogischen Beziehungsgraphen als SVG/DOT exportieren")
    parser.add_argument("gedcom", type=Path)
    parser.add_argument("--person", action="append", required=True, help="GEDCOM-ID; mehrfach verwendbar")
    parser.add_argument("--direction", choices=("ancestors", "descendants"), default="ancestors")
    parser.add_argument("--output", type=Path, default=Path("genealogie_graph"))
    args = parser.parse_args()

    doc = import_gedcom(args.gedcom)
    excluded = excluded_person_xrefs(doc)
    result = biological_ancestors(doc, args.person) if args.direction == "ancestors" else biological_descendants(doc, args.person)
    metrics = calculate_graph_metrics(result)
    print(f"Import: {len(doc.people)} Personen, {len(doc.families)} Familien, {len(doc.diagnostics)} Importhinweise")
    print(f"Künstliche Hilfspersonen ausgeschlossen: {len(excluded)}")
    if result.excluded_references:
        print("Ausgeschlossene künstliche Start-IDs:", ", ".join(result.excluded_references))
    print(f"Graph: {len(result.person_xrefs)} eindeutige Personen, {len(result.edges)} Eltern-Kind-Kanten")
    print(f"Maximale kürzeste Distanz: {metrics.shortest_distance_max} Generationen")
    print(f"Längster Abstammungspfad: {metrics.longest_path_max} Generationen")
    print(f"Summe der Pfade zu allen Personen: {metrics.total_distinct_paths_to_all_people}")
    print(f"Maximale Pfadanzahl zu einer Person: {metrics.max_paths_to_one_person}")
    for xref in metrics.max_path_person_xrefs:
        person = doc.people.get(xref)
        print(f"  Ziel mit den meisten Pfaden: {(person.name if person else xref)} [{xref}]")
    dot_path, svg_path = export_graphviz(result, doc, args.output, title="Vorfahren" if args.direction == "ancestors" else "Nachfahren")
    print(f"DOT-Datei: {dot_path}")
    if svg_path:
        print(f"SVG-Datei: {svg_path}")
    else:
        print("Graphviz 'dot' nicht gefunden: DOT-Datei erstellt; SVG kann mit Graphviz nachgerendert werden.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
