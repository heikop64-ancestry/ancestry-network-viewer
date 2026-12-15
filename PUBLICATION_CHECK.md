# Veröffentlichung / Publication checks — 2026-12-15

## Deutsch

- Ausdrücklich ausgewählte Quellcode-Dateien auf Basis der bestehenden öffentlichen
  Git-Historie. Keine private Entwicklungshistorie, Zuordnungsliste, Projekte oder Sicherungen.
- `examples/demo.ged` bleibt vollständig erfunden (13 Personen, 5 Familien).
  Alle automatisierten Tests verwenden synthetische Dokumente oder diese kleine Demo.
- Auf ausdrücklichen Wunsch des Herausgebers ist `examples/source_testdaten.ged`
  zusätzlich enthalten: 2122 Personen, 976 Familien, ersetzte Namen/Kennungen/Orte,
  bereinigte Notizen und Jahresfilter. Diese größere Datei ist pseudonymisiert und reduziert;
  Ereignisdaten und Familienstruktur bleiben erhalten. Keine Garantie vollständiger
  Anonymität. Private Zuordnung und ursprüngliche Quelldatei sind nicht enthalten.
- Erneuter Import des großen Beispiels: keine Diagnosen und alle Familienverweise auflösbar.
- Dateiauswahl und Textscan geprüft: keine privaten Benutzerpfade, ursprünglichen langen
  Personenkennungen, veraltete Kontaktadresse oder erkennbaren Zugangsschlüssel enthalten.
  Gewünschte Kontakt-/MIT-Angaben des Herausgebers bleiben bestehen.
- Neue Einzel-/Gruppensuche, Verwandtensuche, Gruppenübernahme und Sammelregelbuttons.
  Neue Startpersonen beginnen mit Vorfahren/Nachfahren=Keine. Explizite gespeicherte
  Regeln bleiben beim Laden erhalten. Bestehende MRCA-/Routingalgorithmen unverändert.
- Vollständige öffentliche Testsuite: **335 bestanden, 0 fehlgeschlagen, 0 übersprungen**;
  102 bekannte Qt-Veraltungswarnungen, Laufzeit 117,91 Sekunden. Prüfung aus dieser
  Veröffentlichungskopie unter Windows, Python 3.12.10, PySide6 6.12.1, Graphviz 14.1.1.
- Bestehende separat installierte Python-/PySide6-Umgebung wiederverwendet. Eine neue
  Ersteinrichtung auf einem vollständig neuen PC wurde nicht wiederholt. Linux/macOS
  sind nicht vollständig geprüft. Installer/Startskripte unverändert, keine neuen Bibliotheken.
- `PUBLICATION_MANIFEST.sha256` enthält alle veröffentlichten Dateien außer sich selbst.

## English

An allowlisted update of the existing public source history, without private development
history, mappings, projects, backups or original genealogy sources. The small demo is entirely
fictional. At the publisher's explicit request, a larger pseudonymized and reduced GEDCOM
is also provided (2,122 people, 976 families); retained dates and family structures remain.
This is not a guarantee of complete anonymity. It imports with no diagnostics and valid
family references. Automated tests use synthetic documents or the small fictional demo.

**335 tests passed, with no failures or skips** and 102 known Qt deprecation warnings,
in 117.91 seconds on Windows, Python 3.12.10, PySide6 6.12.1 and Graphviz 14.1.1.
The existing installed environment was reused; a fresh-machine installation was not repeated.
Existing MRCA/routing algorithms and installer/start scripts are unchanged. No additional
third-party dependencies are required. Search views, bulk rules and bilingual help were updated.
No private user paths, original long person IDs, obsolete contact address or recognizable
credentials were found in the publication scan. Publisher/MIT credit is intentionally retained.
The SHA256 manifest covers every distributed file except itself.
