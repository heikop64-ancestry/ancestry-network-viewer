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
- Vollständige öffentliche Testsuite: **348 bestanden, 0 fehlgeschlagen, 0 übersprungen**;
  bekannte Qt-Veraltungswarnungen, Laufzeit 120,81 Sekunden. Prüfung aus dieser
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

**348 tests passed, with no failures or skips** and known Qt deprecation warnings,
in 120.81 seconds on Windows, Python 3.12.10, PySide6 6.12.1 and Graphviz 14.1.1.
The existing installed environment was reused; a fresh-machine installation was not repeated.
Existing MRCA/routing algorithms and installer/start scripts are unchanged. No additional
third-party dependencies are required. Search views, bulk rules and bilingual help were updated.
No private user paths, original long person IDs, obsolete contact address or recognizable
credentials were found in the publication scan. Publisher/MIT credit is intentionally retained.
The SHA256 manifest covers every distributed file except itself.

## MRCA-Boxfüllung / MRCA box fill

Grafik → Darstellung… enthält eine gesonderte MRCA-Boxfüllfarbe, anfangs hellgelb.
Nur ausgewählte gemeinsame Vorfahren werden markiert, einschließlich gemeinsamer
Elternpaare, älterer ausgewählter Verbindungen und all-gemeinsamer Vorfahren.
Startpersonen behalten vorrangig ihre Farbe. Speicherung/Laden inklusive alter Projekte,
Vorschau, SVG und tatsächliche PDF-Füllung sind durch acht zusätzliche Tests geprüft.
MRCA-Auswahl und Routengeometrie bleiben unverändert.

Graphics → Appearance… now has a separate MRCA person box fill, initially pale yellow.
It colours selected common ancestors, not all connection people. Starting-person fill
retains priority. Eight additional tests cover ancestor selection metadata, box fill
priority, settings persistence and old-project defaults, preview, SVG and actual PDF fill.
MRCA selection and routing geometry are unchanged.

## Zwischenablage / Clipboard

Alle fünf Beziehungsreiter besitzen Kopierbuttons, inklusive vollständiger unaufgeklappter
Heiratskreislisten. Diagramm-Aktionslinks werden aus Richtext entfernt, Personennamen bleiben
erhalten. Auswahl/Scrollposition begrenzen den Export nicht; aktive Beziehungsfilter gelten.
Der Heiratskreisexport läuft abbrechbar im separaten Analyseprozess. Abbruch, Fehler und
veraltete Antworten überschreiben die Zwischenablage nicht. Fünf neue Tests prüfen diese
Fälle, vollständige Generationstabellen, echte Hintergrundberechnung und DE/EN-Beschriftung.
MRCA-Hilfetexte erklären die linke Zweignavigation. Der alte Titelzusatz entfällt.

All five relationship tabs offer clipboard export. Unexpanded marriage-loop results are
included; exports run in a cancellable analysis process. Diagram action links are omitted
while person text is retained. Cancelled, failed and stale replies preserve the clipboard.
Five new tests cover these cases, full generation tables, the real background worker and
bilingual captions. Updated help explains branch navigation; the obsolete title suffix is removed.

## Windows-Startkorrektur / Windows launcher fix

Bei sehr langen Entpackpfaden konnte Qt seine Plattformbibliothek nicht laden.
Installer und Startdatei verwenden nun vorhandene kurze Windows-Pfadnamen. Falls
kein ausreichend kurzer Pfad verfügbar ist, wird vor dem Start eine verständliche
Meldung angezeigt. Dann bitte in einen kurzen Ordner wie C:\AhnenNetz entpacken.
Installer einschließlich Oberflächen- und Graphviz-Test in der betroffenen vorhandenen
Installation erfolgreich wiederholt. Keine erneute vollständige Neuinstallation auf
einem leeren PC behauptet. Die bestehende Anwendungstestsuite umfasst348 bestandene
Tests; Programm-/Berechnungslogik ist in dieser Startkorrektur unverändert.

Long extraction paths could prevent Qt from loading its platform plugin. Installation
and startup now use available Windows short path names, or display guidance to extract
to a shorter folder such as C:\AhnenNetz. The installer, Qt check and Graphviz check
passed in the affected existing installation. This was not a fresh-machine installation.
Application logic is unchanged; the preceding application suite passed348 tests.

## Korrektur großer MRCA-Gruppen / Large MRCA group correction

Reduzierte Ansichten ermitteln bei großen Suchräumen die kürzesten unabhängigen Wege
direkt, einschließlich unterschiedlicher gemeinsamer Elternpaare, ohne zuerst die
vollständige Matrix aufzubauen. Die vollständige Matrix wird oberhalb von500.000
rechnerisch möglichen Kombinationen mit einer klaren Meldung abgelehnt; Ausschalten
startet die reduzierte Suche. Keine stillschweigende Kürzung einer vollständigen Matrix.
Fehlerdateien werden atomar veröffentlicht; beschädigte Fehlerprotokolle verdecken
den Prozess-Exitcode nicht mehr. Die linke Ansicht ist bei Platzmangel scrollbar.
Beziehungen hat einen eigenen Maximieren-/Wiederherstellen-Button. Die Überschrift
MRCA aller Startpersonen erscheint fett. Tooltips/Hilfe sind zweisprachig angepasst.
Der konkrete Elf-Personen-Fall aus dem großen Beispiel wurde separat erfolgreich
nachgestellt; der vollständige Hintergrundablauf dauerte rund8–10 Sekunden.

Reduced large-group searches find shortest independent paths directly, preserving
distinct co-parent groups. Oversized complete matrices are explicitly rejected rather
than silently truncated. Worker errors are published atomically and invalid error files
retain the exit code. The left area scrolls when necessary. The relationship panel has
its own maximize/restore button and the all-starting-people MRCA heading is bold.
Help and tooltips are bilingual. The reported eleven-person example passed an
independent end-to-end background check in approximately8–10 seconds.

Final application suite for this update: **359 passed**, no
failures or skips. This update continues the public GitHub history after51533dd.
Only the explicitly selected public source files and approved examples are included.

## Neue Suchfelder / New search fields

Personensuche enthält jetzt Notizen und Ort. Teiltextsuche ohne Groß-/Kleinschreibung,
UND-verknüpft mit den bestehenden Filtern. Verknüpfte GEDCOM-Notizen werden aufgelöst;
Orte umfassen Geburt, Tod und weitere persönliche Ereignisse wie Taufe, Bestattung und
Wohnort. Reset leert alle Felder; Sprachwechsel bewahrt die Suchbegriffe. Ortsangaben
werden beim Import indexiert. Suchbegriffe verändern keine GEDCOM-Daten.
Tooltips sowie Easy-/Complex-Hilfe sind auf Deutsch und Englisch angepasst.

Person search now includes Notes and Place, with case-insensitive substring matching
AND-combined with existing filters. Linked GEDCOM notes are resolved. Places include
birth, death and other personal events such as baptism, burial and residence. Reset
clears every field; language changes preserve search terms. Place text is indexed on
import. GEDCOM data is not changed. Tooltips and both help variants are bilingual.

Final source-release validation: **362 tests passed**, no failures or skips,
using the existing Windows/Python3.12 environment. The full suite includes regression
coverage for shared notes, personal event places, combined filters, reset, translation
and unchanged source data. No fresh-machine installation was repeated.

## Kompaktere Geschwister und große PDFs / Sibling spacing and large PDFs

Geschwister ohne weitere sichtbare Verbindungen rücken auf derselben Ebene bei
großen freien Lücken zusammen. Die bestehenden Kollisionsprüfungen prüfen alle
Routen. Schlägt eine Prüfung fehl, wird die ursprüngliche Platzierung erneut
verwendet. Der PDF-Export passt große Zeichnungen proportional auf eine Vektorseite
mit höchstens 14.400 Punkten pro Seitenkante ein.

Siblings without other visible connections are moved closer together on the same
row when a wide gap is clear. The existing collision checks cover every route.
If routing fails, the original placement is retried. Large drawings are scaled
proportionally onto one vector PDF page with a maximum side of 14,400 points.

The focused layout, routing and PDF suite passed 29 tests. The broader suite
passed 369 of 370 tests. The intermittent relationship-pane size restoration
test also failed when rerun against the unchanged baseline.

## Routing, Druck und Geschwisterregeln / Routing, print and sibling rules

- Der Layout-Fortschritt zeigt den Platzierungsversuch und Routing-Schritt an.
  Das Zeitlimit ist einstellbar. Die beschleunigte Kollisionsprüfung berücksichtigt
  die bestehenden Mindestabstände und Regeln.
- PDF und SVG unterstützen Druckformate, Ränder, Schwarz-Weiß-Export,
  feste Linienstärken und Punktgrößen sowie mehrzeilige Drucktitel.
- Die Geschwisterregeln enthalten Optionen für Partner von Geschwisternachfahren
  und für die automatische Ergänzung biologischer Kinder ab einem Geburtsjahr.

- Layout progress shows the placement attempt and routing step. The time limit is
  configurable. Indexed collision checks retain the existing clearances and rules.
- PDF and SVG support print formats, margins, monochrome output, fixed stroke and
  junction sizes, and multiline print titles.
- Sibling rules can include partners of siblings’ descendants and add biological
  children based on a parent birth-year threshold.
