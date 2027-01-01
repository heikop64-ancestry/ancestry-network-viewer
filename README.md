# Ahnen-Netz-Betrachter / Ancestry-Network-Viewer

**Deutsch** · [English below](#english)

Eine lokale Desktop-Anwendung zur Analyse und Darstellung komplexer genealogischer
Netzwerke aus GEDCOM-Dateien. Veröffentlichungsstand: **15.12.2026**.

## Funktionen

- Mehrere Startpersonen mit getrennten Vorfahren-/Nachfahrenregeln und Vorfahrentiefe.
- Geschwister- und Partnerergänzungen mit Generationengrenzen.
- Gemeinsame Vorfahren (MRCA) paarweise oder für alle Startpersonen, einschließlich
  unabhängiger Verbindungswege und begrenzbarer Beziehungslisten.
- Verwandtschaftsgrade, anklickbare Einzelwege, Ahnenimplex, Verwandtenpartnerschaften
  und Heiratskreise in der Beziehungsansicht.
- Familienknoten-Layout mit abbrechbarer Berechnung und optionalem Schnellversuch.
- Gemeinsame Routengeometrie für Vorschau, SVG und einseitigen PDF-Export.
- Einstellbare Farben, Linienbreiten, Boxfüllungen, Knoten- und Objektabstände.
- Lokale Projektverwaltung, Datensicherung und Operationsprotokoll.
- Oberfläche und integrierte Hilfe in Deutsch/Englisch, jeweils Easy und Complex.

## Neu im Stand vom 15.12.2026

- **Personensuche** mit Reitern **Einzelpersonen** und **Gruppensuche**. Gruppensuche
  nach Geburtszeitraum, Cousin-/Onkel-Neffen-Grad und Gradbereich, wahlweise mit
  **Alle untereinander verwandt**, **Nur Blutsverwandte** und **Geschwister als Gruppe**.
  Jede gefundene Gruppe lässt sich gesammelt als Startpersonen übernehmen.
- Neuer Reiter **Verwandtensuche** für die markierte Startperson: Verwandtschaftsart,
  getrennte Generationsstufe und Gradbereich, Treffer mit einzeln aufrufbaren Grafiken.
- Suchbereich vergrößern/wiederherstellen; Personen auch aus Grafikdetails hinzufügen.
- Neue Startpersonen beginnen mit **Vorfahren: Keine / Nachfahren: Keine**.
  **Für alle Startpersonen übernehmen** kopiert die sichtbaren drei Einzelregeln,
  **Alle auf Standard zurücksetzen** stellt Keine/Alle/Keine wieder her.
  Gespeicherte Einzelregeln bleiben beim Laden erhalten. Die unabhängige MRCA-Suche
  benötigt keine aktivierten normalen Vorfahren und bleibt unverändert.
- Suche und Ergebnisse bleiben beim Reiterwechsel erhalten. Suchen sind abbrechbar;
  Tooltips und Easy-/Complex-Hilfe sind in beiden Sprachen aktualisiert.

Unter **Grafik → Darstellung… → Boxfüllung der MRCA-Personen** kann die Füllfarbe
der ausgewählten gemeinsamen Vorfahren eingestellt werden (anfangs hellgelb). Beide
Personen eines gemeinsamen Elternpaares erhalten die Farbe. Startpersonen behalten
ihre eigene Farbe; Vorschau, SVG und PDF verwenden dieselbe Einstellung. Die MRCA-
Linienfarbe wird separat gewählt. Die Boxfarbe wird im Projekt gespeichert.

Einzelne MRCA-Zweige lassen sich links unter **Markierte Startperson – Beziehungen**
anzeigen: **Verbindung anzeigen** aktivieren, mit **Vorherige/Nächste** ab der jüngsten
Verbindung durchblättern und beim gewünschten Eintrag **Grafik anzeigen** wählen.
Für gemeinsame Zweige der gesamten Auswahl dort **MRCA aller Startpersonen** aktivieren.
Ohne geöffnetes Projekt lautet der Fenstertitel einfach **Ahnen-Netz-Betrachter**;
bei geöffnetem Projekt steht dessen Name zusätzlich im Titel.

## Start unter Linux

Die [Linux-Anleitung](LINUX.md) beschreibt Einrichtung und Start. Der [Ubuntu-Test](.github/workflows/ubuntu.yml) prüft den Start, einen GEDCOM-Import, die Verwandtensuche und den Grafikexport.

## Start unter Windows 10/11 (64 Bit)

1. Repository als ZIP herunterladen und vollständig in einen beschreibbaren Ordner entpacken.
2. `install_windows.bat` ausführen. Die Ersteinrichtung benötigt Internet und richtet
   Python, PySide6 und gegebenenfalls Graphviz ein. Installationen können Systemabfragen auslösen.
3. Danach `start_windows.bat` ausführen.
4. Zunächst `examples/demo.ged` öffnen. Alle enthaltenen Personen und Angaben sind frei erfunden.
5. Für einen MRCA-Test Robin Beispiel und Alex Muster als Startpersonen wählen.
   Vorfahren/Nachfahren jeweils auf Keine stellen, MRCA aktivieren und Nur jüngsten MRCA wählen.
   Anschließend **Ahnen-Netzwerk Berechnen** und die Layoutvorschau öffnen.

Zusätzlich enthält [examples/source_testdaten.ged](examples/source_testdaten.ged)
einen größeren, bereinigten Teststammbaum mit **2122 Personen und 976 Familien**.
Diese Datei ist pseudonymisiert und reduziert; Ereignisdaten und Familienstruktur
bleiben erhalten. Sie ist vom Herausgeber als öffentliches Testbeispiel freigegeben.
Einzelheiten und die Anleitung zum Öffnen stehen unter [Beispieldaten](examples/README.md).

Die GEDCOM-Verarbeitung findet lokal statt. Installation und angeklickte externe
Informationslinks können eine Internetverbindung verwenden. Eigene GEDCOM-Dateien,
Projekte oder Exporte gehören nicht in dieses öffentliche Repository.

Bei vorhandener Entwicklungsumgebung (Python 3.12 oder neuer, Graphviz `dot` im PATH):

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

## Bedienung und Hilfe

**Hilfe → Easy / Complex** erklärt die Regeln und ihre Wechselwirkungen. Die Sprache
wird unter **Hilfe → Sprache / Language** umgeschaltet. Namen aus GEDCOM bleiben unverändert.
Links im Regeln-Bereich stehen Geschwister und darunter Ehepartner; MRCA steht rechts.
**Übernahme aus aktueller Beziehung** fixiert einen konkreten Weg für die normale
Netzwerkberechnung. Alternativ zeigt jeder Beziehungseintrag die tatsächliche Pfadtiefe
und passende manuelle MRCA-Einstellungen, ohne Regeln automatisch zu ändern.

Die grafische Anordnung kann je nach Graphgröße und Einstellungen unterschiedlich
ausfallen. Eine öffentliche Quellcode-Ausgabe ist keine Zusicherung fehlerfreier Ergebnisse.

## Entwicklung und Tests

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q
```

Graphviz muss auch für die Layouttests erreichbar sein. Testdaten werden ausschließlich
synthetisch erzeugt oder aus `examples/demo.ged` gelesen. Die Entwicklung wird derzeit
unter Windows geprüft; andere Betriebssysteme sind nicht als vollständig getestet ausgewiesen.
Weitere Hinweise: [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md), [CONTRIBUTING.md](CONTRIBUTING.md).

## Lizenz und Kontakt

Copyright (c) 2026 **Heiko Plaas**, **heikop64@googlemail.com**.
Programmcode und eigene Dokumentation stehen unter der [MIT-Lizenz](LICENSE).
Bei Weitergabe von Kopien oder wesentlichen Teilen müssen Copyright- und Lizenzhinweis
erhalten bleiben. Es gibt keine zusätzliche Pflicht zur sichtbaren Nennung in jeder Oberfläche.
Python, PySide6/Qt und Graphviz behalten ihre eigenen Bedingungen; siehe
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
GEDCOM-Dateien, Personendaten, fremde Medien und private Projekte sind nicht freigegeben.

**Hilfe → Impressum und Lizenzen…** zeigt den lokalen Lizenztext und Kontaktangaben.
Nicht hinterlegte postalische Anbieterangaben sind weiterhin als Entwurf gekennzeichnet;
der Lizenzteil ist unabhängig davon vollständig. Eine Veröffentlichung als Website kann
weitere Anbieterpflichten mit sich bringen und ist gesondert zu prüfen.

## English

**Ancestry-Network-Viewer** is a local desktop application for exploring complex family
networks imported from GEDCOM. Source release snapshot: **2026-12-15**.

Features include individual ancestor/descendant rules for multiple starting people,
sibling and partner inclusion, pairwise and group MRCA searches, relationship paths,
pedigree collapse and related partnerships. The cancellable family-junction layout
supports shared preview/SVG/PDF geometry, a single-page PDF export, customizable graphics,
and an optional fast attempt. The application and Easy/Complex help are bilingual.

### New in the 2026-12-15 snapshot

- **Individuals / Group search** tabs in Person search. Find birth-cohort groups using
  relationship degrees or ranges, mutual-relatedness and blood-only criteria, and
  optional sibling grouping. Add every member of a found group to the starting list
  in one operation without duplicates.
- **Relative search** for the highlighted starting person, with separate generation
  and degree controls and on-demand connection diagrams.
- Enlarge/restore the search area and add starting people from diagram person details.
- New starting people default to **Ancestors: None / Descendants: None**. **Apply to all
  starting people** copies the three displayed rules; **Reset all to defaults** restores
  None/All/None. Explicitly saved rules remain intact on load. Independent MRCA search
  works with the normal ancestor rule disabled and is unchanged.
- Tab changes retain search state. Searches are cancellable, with bilingual tooltips
  and Easy/Complex documentation.

**Graphics → Appearance… → MRCA person box fill** sets the fill of the selected
common ancestors (initially pale yellow), including both members of a common parent
couple. Starting people keep their own fill. Preview, SVG and PDF share this setting,
which is saved with the project and independent of MRCA line highlighting.

Inspect individual MRCA branches on the left under **Highlighted starting person –
Relationships**: enable **Show connection**, use **Previous/Next** starting with the nearest
connection, then choose **Show diagram** beside the desired entry. Enable **MRCA of all
starting people** there for whole-group branches. Without an open project, the window title
is simply **Ancestry-Network-Viewer**; open projects additionally show their name.

### Install and run

On 64-bit Windows 10/11, extract the complete source download into a writable folder.
Run `install_windows.bat` once with Internet access, then `start_windows.bat`.
The installer sets up Python, PySide6 and Graphviz where needed. Start with the entirely
fictional `examples/demo.ged`; Robin Beispiel and Alex Muster are a simple cousin/MRCA example.

For a larger example, open [examples/source_testdaten.ged](examples/source_testdaten.ged),
containing **2,122 people and 976 families**. The publisher explicitly provided this
pseudonymized and reduced test dataset; retained dates and family structures remain.
See [example data](examples/README.md) for its scope and opening instructions.
GEDCOM processing is local. Installation and explicitly clicked information links may use
the Internet. Personal GEDCOM files, projects and exports must not be uploaded here.

For development, use Python 3.12 or newer and put Graphviz `dot` on PATH. Create a virtual
environment, install `requirements-dev.txt`, then run `python -m pytest -q` in that environment.
For Linux, see the [setup guide](LINUX.md) and [Ubuntu workflow](.github/workflows/ubuntu.yml).

### License and contact

Copyright (c) 2026 Heiko Plaas, heikop64@googlemail.com. The program and its own documentation
use the [MIT License](LICENSE). Retain the copyright and permission notice in copies or
substantial portions. No additional mandatory on-screen credit is imposed. Dependencies
retain their own licenses. Imported genealogy data, third-party media and private projects
are not licensed by this project. The integrated legal notice marks incomplete postal
provider details as a draft; the license page remains independently available offline.

## Inhalte kopieren / Copy contents

Kopierbuttons in allen fünf Reitern der Startpersonen-Beziehungsansicht übernehmen
vollständige berechnete Listen statt nur markierter oder sichtbarer Zeilen. Heiratskreise
werden auch aus noch nicht aufgeklappten Einträgen exportiert; die Hintergrundberechnung
ist abbrechbar. Reine Grafiklinks werden weggelassen. Filter und Ansichtsgrenzen der
Beziehungsansicht gelten weiterhin. Berechnung, MRCA-Auswahl und Layout bleiben unverändert.

Copy buttons in all five relationship tabs export complete calculated lists rather than
just selected or visible rows. Marriage loops include unexpanded entries and are computed
in a cancellable background process. Diagram action links are omitted. Relationship-view
filters and limits still apply. Calculation, MRCA selection and layout are unchanged.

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

## Linienabstände und Geschwisterlinien / Routing clearance and sibling branches

Der parallele Linienabstand gilt zwischen verschiedenen Familien auch an
Knickpunkten und Linienenden. Mit **Gültig auch für Geschwisterlinien** kann
**Ehepartner einblenden** das Gen.-Limit auf ausgewählte Geschwisterzweige anwenden.

Parallel line spacing now also applies to bends and endpoints between families.
Under **Show partners**, **Also apply to sibling branches** extends the
generation limit to selected sibling branches.

## Mobile Web App

Für Beziehungen und Verwandtensuche auf dem Smartphone gibt es eine Web-App mit lokalem GEDCOM-Import. [Zur mobilen Dokumentation](mobile/README.md).
