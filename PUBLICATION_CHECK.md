# Prüfung der Veröffentlichungskopie / Publication checks

Stand / Snapshot: **2026-12-13**

## Deutsch

- Separate Quellcodekopie nach ausdrücklicher Dateiauswahl erstellt; keine bisherige
  Git-Historie, Arbeitsnotizen, Sicherungen oder privaten Projektverzeichnisse übernommen.
- Keine originalen GEDCOM-Dateien, realen Referenz-Datensätze, privaten Personenkennungen,
  Bilder, PDFs, SVGs oder ZIP-Sicherungen enthalten. Einzige GEDCOM-Datei ist die neu
  erfundene `examples/demo.ged` mit 13 fiktiven Personen und 5 Familien.
- Name und Kontakt des Herausgebers bleiben auf Wunsch in Lizenz und Kontaktangaben enthalten.
  Eine private Postanschrift wurde nicht ergänzt. Der Anbieter-/Impressumsteil kennzeichnet
  fehlende postalische Angaben weiterhin als Entwurf.
- Im abschließenden Scan keine privaten Benutzerpfade, ursprünglichen Personenkennungen,
  alten Kontaktadressen oder erkennbaren Zugangsschlüssel gefunden.
- .gitignore schließt private Eingaben, Projekte, Exporte, Sicherungen und lokale Umgebungen
  aus; die fiktive Demo ist ausdrücklich zugelassen. Das ersetzt keine Prüfung zukünftiger Commits.
- Produktive Berechnungs- und Routingalgorithmen unverändert. Ein Suchfeld-Beispiel wurde
  durch einen neutralen Musternamen ersetzt. Persönliche Quelldaten und Sicherungen wurden nicht verändert.
- Öffentliche Tests verwenden ausschließlich fiktive Daten. Private Referenztests und alte
  Tests für entfernte Engine-/GUI-Auswahlfelder sind nicht Teil dieser Ausgabe. Verbleibende
  Szenarien wurden an die aktuelle zeitliche Gen.-Limit-Semantik und den einseitigen PDF-Export
  angepasst. Der Renderer wird anhand der aktuellen kanonischen Geometrie geprüft.
- **270 Tests bestanden**, 0 fehlgeschlagen, 0 übersprungen; 65 bestehende Qt-Veraltungswarnungen.
  Laufzeit dieses Prüflaufs: etwa 124 Sekunden.
- Nachfolgende reine Oberflächenänderung: „Max. Cousin-Grad“ heißt nun „Max. Grad-Tiefe“
  (Englisch: „Max. kinship degree“). Tooltip und beide Hilfevarianten erklären den
  zugrunde liegenden Cousin-Grad und die Abgrenzung zur Generationstiefe. Filterlogik
  unverändert; **52 einschlägige Tests nach dieser Änderung bestanden**.
- Zusätzlich normaler Berechnen-Button mit der Demo geprüft: MRCA-Beispiel mit 6 Personen,
  erfolgreiche Graphviz-Geometrie, SVG und PDF. Englische Oberfläche, Hilfe und Offline-Lizenzanzeige geprüft.
- Alle wörtlichen tr(...)-Texte im Programm besitzen eine englische Übersetzung; Easy/Complex-Hilfe
  liegt in beiden Sprachen vor. README und Startanleitung sind für diese Ausgabe neu erstellt.
- Syntax aller 81 Pythondateien gegen Python-3.12-Grammatik sowie PowerShell-Installer geprüft.
  Laufzeitumgebung des Tests: Windows, Python 3.14.2, PySide6 6.12.0, pytest 9.2.0, Graphviz 14.1.1.
- Eine Erstinstallation auf einem vollständig neuen Windows-Rechner wurde in diesem Prüflauf
  nicht durchgeführt; Linux und macOS wurden nicht vollständig getestet.
- Vollständiger MIT-Lizenztext liegt lokal vor. Laufzeitbibliotheken und Graphviz werden separat
  installiert und behalten ihre eigenen Lizenzbedingungen.
- Noch kein Online-Repository eingerichtet, kein Commit erstellt und nichts hochgeladen.

`PUBLICATION_MANIFEST.sha256` enthält die SHA256-Prüfsummen aller veröffentlichten Dateien
außer der Manifestdatei selbst. Das ZIP enthält nur dieses Quellcodeverzeichnis.

## English

This is a new, allowlisted source copy without the old Git history, private notes, backups,
projects, real GEDCOM data or exports. The only GEDCOM file is a newly invented 13-person,
5-family demo. Publisher credit and the explicitly supplied contact address are intentionally
retained. No postal address has been invented; incomplete provider details remain marked as a draft.

The final scan found no private user paths, original person identifiers, obsolete contact
addresses or recognizable credentials. Production calculation and routing algorithms are
unchanged; a search placeholder was made generic and the requested UI label was updated. Private and obsolete tests were
omitted, remaining historical boundary/export expectations aligned with current documented
behaviour, and public tests use fictional inputs only.

**270 tests passed, with no failures or skips** and 65 existing Qt deprecation warnings.
The subsequent label-only change to “Max. Grad-Tiefe” / “Max. kinship degree” also passed
52 relevant tests. Tooltips and both help variants clarify the underlying cousin degree
and distinguish it from generation depth; filtering logic is unchanged.
The normal demo calculation, Graphviz layout, SVG/PDF export, English UI/help and offline
license page also passed. All literal tr(...) messages have English translations. Both
Easy/Complex help variants are available in German and English. Python 3.12 syntax and
the PowerShell installer were checked. Runtime checks used Windows, Python 3.14.2,
PySide6 6.12.0, pytest 9.2.0 and Graphviz 14.1.1.

A clean-machine Windows installation and full Linux/macOS compatibility were not tested
in this run. Dependency license obligations remain separate from this project's MIT license.
No online repository, commit or upload has been made. The SHA256 manifest lists every
distributed file except itself. The ZIP contains this source folder only.
