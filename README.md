# Ahnen-Netz-Betrachter / Ancestry-Network-Viewer

**Deutsch** · [English below](#english)

Eine lokale Windows-Anwendung zur Analyse und Darstellung komplexer genealogischer
Netzwerke aus GEDCOM-Dateien. Veröffentlichungsstand: **13.12.2026**.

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

## Start unter Windows 10/11 (64 Bit)

1. Repository als ZIP herunterladen und vollständig in einen beschreibbaren Ordner entpacken.
2. `install_windows.bat` ausführen. Die Ersteinrichtung benötigt Internet und richtet
   Python, PySide6 und gegebenenfalls Graphviz ein. Installationen können Systemabfragen auslösen.
3. Danach `start_windows.bat` ausführen.
4. Zunächst `examples/demo.ged` öffnen. Alle enthaltenen Personen und Angaben sind frei erfunden.
5. Für einen MRCA-Test Robin Beispiel und Alex Muster als Startpersonen wählen.
   Vorfahren/Nachfahren jeweils auf Keine stellen, MRCA aktivieren und Nur jüngsten MRCA wählen.
   Anschließend **Ahnen-Netzwerk Berechnen** und die Layoutvorschau öffnen.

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

**Ancestry-Network-Viewer** is a local Windows application for exploring complex family
networks imported from GEDCOM. Source release snapshot: **2026-12-13**.

Features include individual ancestor/descendant rules for multiple starting people,
sibling and partner inclusion, pairwise and group MRCA searches, relationship paths,
pedigree collapse and related partnerships. The cancellable family-junction layout
supports shared preview/SVG/PDF geometry, a single-page PDF export, customizable graphics,
and an optional fast attempt. The application and Easy/Complex help are bilingual.

### Install and run

On 64-bit Windows 10/11, extract the complete source download into a writable folder.
Run `install_windows.bat` once with Internet access, then `start_windows.bat`.
The installer sets up Python, PySide6 and Graphviz where needed. Start with the entirely
fictional `examples/demo.ged`; Robin Beispiel and Alex Muster are a simple cousin/MRCA example.
GEDCOM processing is local. Installation and explicitly clicked information links may use
the Internet. Personal GEDCOM files, projects and exports must not be uploaded here.

For development, use Python 3.12 or newer and put Graphviz `dot` on PATH. Create a virtual
environment, install `requirements-dev.txt`, then run `python -m pytest -q` in that environment.
The release is checked on Windows; cross-platform support is not claimed as fully tested.

### License and contact

Copyright (c) 2026 Heiko Plaas, heikop64@googlemail.com. The program and its own documentation
use the [MIT License](LICENSE). Retain the copyright and permission notice in copies or
substantial portions. No additional mandatory on-screen credit is imposed. Dependencies
retain their own licenses. Imported genealogy data, third-party media and private projects
are not licensed by this project. The integrated legal notice marks incomplete postal
provider details as a draft; the license page remains independently available offline.
