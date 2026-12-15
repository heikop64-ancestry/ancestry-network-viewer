# Entwicklung / Development

## Aufbau / Structure

- `main.py`: PySide6-Oberfläche, Regeln, Vorschau und Exportdialoge / application UI.
- `gedcom/`: importierte Rohdatensätze und normalisiertes Modell / GEDCOM importer and model.
- `genealogy/`: biologische Beziehungen, additive Regeln, MRCA, Analysen, Layout und Renderer.
- `project/`: lokale Projekte und Sicherungen / local project management.
- `layout_process.py`, `ancestry_task.py`: abbrechbare Hintergrundprozesse / cancellable work.
- `i18n.py`, `translations_en.json`, `help_content*.py`: Übersetzungen und integrierte Hilfe.
- `legal_info.py`, `legal_metadata.json`, `LICENSE`: Kontakt- und Lizenzanzeige.
- `tests/`, `examples/demo.ged`: synthetische Tests und frei erfundene Beispiele.

Die öffentlichen Tests enthalten keine privaten Referenz-Stammbäume. Alte Tests für
entfernte Engine-/GUI-Auswahlfelder gehören nicht mehr zu dieser Prüfsuite. Die weiterhin
benötigten internen Layout-Helfer sind im Programmcode enthalten. Die Szenarien der
Geschwistertests verwenden die dokumentierte zeitliche Vor-/Nach-Grenze-Semantik.
Produktive Berechnungs- und Routingalgorithmen wurden für diese Veröffentlichung nicht geändert.

The public test suite uses no private reference family trees. Historical tests for removed
engine/UI choices are not part of this current suite. Internal layout helpers still needed
by the application remain present. The sibling scenarios use the documented chronological
before/after boundary semantics. Production calculation and routing algorithms have not
been changed for this publication.

Run `python -m pytest -q` after installing `requirements-dev.txt` in the virtual environment.
Set `QT_QPA_PLATFORM=offscreen` for headless runs. Graphviz must remain on PATH.
The installer retains third-party license files within its separately installed dependencies.

## Suchansichten / Search views (2026-12-15)

`person_group_panel.py` embeds cohort-group search in Person search;
`relative_search_panel.py` provides start-person-relative searches. Their biological
queries live in `genealogy/person_groups.py` and `genealogy/relative_search.py` and
run through `genealogy/analysis_worker.py`. Batch starting rules are handled in
main.py; the MRCA algorithm is unchanged. The new tests use synthetic documents only.
