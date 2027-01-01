# Ahnen-Netz auf dem Smartphone

Die mobile Web-App zeigt Beziehungen und Ergebnisse der Verwandtensuche als Listen.
Über **App installieren** öffnet sich je nach Browser der Installationsdialog oder eine
kurze Anleitung zum Hinzufügen über das Browser-Menü. Sobald **App offline verfügbar**
angezeigt wird, lassen sich beide Ansichten auch ohne Internet öffnen und benutzen.

1. Öffne **GEDCOM öffnen** und wähle eine lokale GEDCOM-Datei.
2. Wähle im Reiter **Beziehungen** zwei Personen. Tippe auf einen Verbindungsweg, um die beteiligten Personen zu sehen.
   **Ehepartner anzeigen** ergänzt die eingetragenen Partner der zweiten Person und ihre Verwandtschaft zur ersten Person.
3. Für **Verwandtensuche** wähle eine Bezugsperson, die Verwandtschaftsart und den passenden Bereich.

Die App speichert die zuletzt erfolgreich geöffnete GEDCOM-Datei lokal im Browser (IndexedDB)
und öffnet sie beim nächsten Start automatisch. **Datei schließen** beendet die Sitzung.
Eine andere erfolgreich geöffnete Datei ersetzt die gemerkte Datei. Der Webserver liefert
Programmdateien. Es gibt keinen GEDCOM-Upload, keinen Konto-Zwang und keine serverseitige
Berechnung. Für den Offline-Betrieb speichert der Browser die Programmdateien im Cache.

## Entwicklung und Veröffentlichung

`mobile/core.py` verbindet die Web-Oberfläche mit den bestehenden Modulen `gedcom` und
`genealogy`. Der Build paketiert diese Quellen direkt aus dem aktuellen Checkout. Die
eigenständige Browser-Laufzeit Pyodide wird in einer festgelegten und per Prüfsumme
geprüften Version eingebunden. Private Dateien, Projekte und Teststammbäume gehen nicht
in den Web-Build. Nur das synthetische Test-GEDCOM liegt unter `mobile/tests/`.

Vom Stammverzeichnis des Anwendungs-Repos mit Python und Node.js ausführen:

```sh
python mobile/build.py --out _site/mobile
node mobile/tests/parity.mjs _site/mobile python
python -m http.server 8000 --bind 127.0.0.1 --directory _site
```

Dann `http://localhost:8000/mobile/` im Browser öffnen. Mit `--runtime-archive` kann der
Build ein lokal vorhandenes, identisches Pyodide-Archiv verwenden. Die Vergleichsprüfung führt
dieselben Anfragen mit CPython und Pyodide aus und vergleicht die vollständigen JSON-Ergebnisse
einschließlich Verwandtschaftsbezeichnungen, gemeinsamer Vorfahren und Personenpfade.

Der Workflow **Mobile Web App** baut und testet den Stand von `main` und veröffentlicht
die statische App über GitHub Pages. Als Quelle in **Settings → Pages** dient **GitHub Actions**.
Die Web-App zeigt den Git-Stand im Fußbereich. Ein geöffnetes Browserfenster führt seine aktuelle
Version weiter, bis es geschlossen und die aktualisierte App erneut geöffnet wird.
