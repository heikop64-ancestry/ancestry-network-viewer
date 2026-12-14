# Auf GitHub veröffentlichen / Publishing on GitHub

## Deutsch

Diese vorbereitete Kopie enthält noch kein .git-Verzeichnis und keine frühere Historie.
Nur den Inhalt dieses bereinigten Ordners veröffentlichen, nicht den ursprünglichen
Entwicklungsordner oder dessen Sicherungsverzeichnis.

1. Auf GitHub ein neues, leeres Repository anlegen, zum Beispiel `ancestry-network-viewer`.
2. Die gewünschte Sichtbarkeit auswählen. Für eine öffentliche Open-Source-Veröffentlichung
   ist Public vorgesehen; die Auswahl trifft der Herausgeber.
3. Nicht zusätzlich README, Lizenz oder .gitignore erzeugen: Diese Dateien liegen bereits bei.
4. Die bereinigten Dateien mit vollständiger Ordnerstruktur hochladen, oder Git verwenden.
   Das ZIP ist zum Transport beziehungsweise als zusätzliches Release-Download gedacht.

Mit lokal installiertem Git im bereinigten Ordner:

```powershell
git init -b main
git add .
git status --short
git diff --cached --stat
git commit -m "Initial public source release"
git remote add origin https://github.com/DEIN_GITHUB_NAME/ancestry-network-viewer.git
git push -u origin main
```

Die Beispieladresse durch die URL des eigenen leeren Repositorys ersetzen. Vor dem Commit
die angezeigten Dateien prüfen. Die Anmeldung erfolgt über die von Git/GitHub angebotene
Authentifizierung; keine Kennwörter oder Zugriffsschlüssel in Dateien oder Repository-URLs speichern.
Mit GitHub-Profil und verifizierter Commit-E-Mail kann der Copyright-Kontakt identisch sein,
muss es aber nicht. Die lokale Veröffentlichung wird durch diese Anleitung nicht automatisch hochgeladen.

## English

This clean copy has no .git directory or previous history. Publish only this folder's
contents, not the original development tree or backups. Create a new empty GitHub repository,
choose its visibility, and do not generate additional README/license/ignore files. Upload
the complete source tree or run the commands above after replacing the example URL with
your own repository URL. Inspect the staged files before committing. Use normal Git/GitHub
authentication; never put passwords or access tokens into source files or repository URLs.
The ZIP is a transport archive or optional release attachment. This guide performs no upload.
