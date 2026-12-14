"""Graphviz DOT/SVG export for a genealogy traversal graph."""
from __future__ import annotations
from i18n import tr
from pathlib import Path
import html
import re
import shutil
import subprocess
from gedcom.model import GedcomDocument
from .relationships import TraversalResult
from .metrics import calculate_graph_metrics


def _display_name(person) -> str:
    name = (person.name or "").strip()
    if name:
        # GEDCOM NAME convention: Given /Surname/
        name = name.replace("/", "").strip()
    if not name:
        name = tr('Unbekannt')
    return name


def _year(date_text: str) -> str:
    match = re.search(r"(?<!\\d)(1[0-9]{3}|20[0-9]{2})(?!\\d)", date_text or "")
    return match.group(1) if match else ""


def _node_label(person) -> str:
    name = _display_name(person)
    birth = _year(person.birth_date)
    death = _year(person.death_date)
    dates = birth + ("–" + death if death else "") if birth else ("† " + death if death else "")
    return name + (f"\\n{dates}" if dates else "")


def export_graphviz(result: TraversalResult, document: GedcomDocument,
                    output_path: str | Path, *, title: str | None = None) -> tuple[Path, Path | None]:
    """Write a DOT file and, if Graphviz is installed, render an SVG."""
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    dot_path = output_path.with_suffix(".dot")
    svg_path = output_path.with_suffix(".svg")
    metrics = calculate_graph_metrics(result)
    direction = "TB"
    title = title if title is not None else tr('Genealogischer Beziehungsgraph')
    statistics = tr('{0} Personen · {1} Eltern-Kind-Kanten · kürzeste Distanz max. {2} · längster Pfad {3}',
                    len(result.person_xrefs), len(result.edges),
                    metrics.shortest_distance_max, metrics.longest_path_max)
    lines = [
        "digraph genealogy {",
        f'  graph [rankdir={direction}, bgcolor="white", pad="0.25", nodesep="0.16", ranksep="0.48", splines="polyline", overlap="false", label="{title}\\\\n{statistics}", labelloc="t", fontsize=18, fontname="Arial"];',
        '  node [shape="box", style="rounded,filled", fillcolor="#F4F6F8", color="#526273", fontname="Arial", fontsize=9, margin="0.08,0.04"];',
        '  edge [color="#8293A5", penwidth=0.8, arrowsize=0.55];',
    ]
    for node in sorted(result.person_xrefs):
        person = document.people[node]
        label = _node_label(person).replace('"', r'\\"')
        if node in result.start_xrefs:
            lines.append(f'  "{node}" [label="{label}", tooltip="{node}", fillcolor="#DCEBFA", color="#1F5A8A", penwidth=1.8];')
        else:
            lines.append(f'  "{node}" [label="{label}", tooltip="{node}"];')
    for edge in result.edges:
        if edge.parent_xref not in result.person_xrefs or edge.child_xref not in result.person_xrefs:
            continue
        # Keep family provenance in the SVG tooltip without cluttering the picture.
        lines.append(f'  "{edge.parent_xref}" -> "{edge.child_xref}" [tooltip="{edge.family_xref} · {edge.parent_role}"];')
    lines.append("}")
    dot_path.write_text("\n".join(lines), encoding="utf-8")
    dot_exe = shutil.which("dot")
    if not dot_exe:
        return dot_path, None
    subprocess.run([dot_exe, "-Tsvg", str(dot_path), "-o", str(svg_path)], check=True)
    return dot_path, svg_path
