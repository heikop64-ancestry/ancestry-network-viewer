# Ahnen-Netz-Betrachter unter Linux

Lade den vollständigen Quellcode aus GitHub herunter und öffne ein Terminal im
entpackten Ordner neben `main.py`.

Führe in deiner Desktop-Sitzung einmal `sh ./install_linux.sh` aus. Auf Ubuntu und
Debian installiert das Skript die fehlenden Systempakete automatisch. Dafür kann
`sudo` nach deinem Anmeldepasswort fragen. Anschließend richtet das Skript PySide6
in einer lokalen Python-Umgebung ein. Die Ersteinrichtung benötigt Internetzugang.
Für spätere Starts reicht `sh ./start_linux.sh`.

```sh
sh ./install_linux.sh
sh ./start_linux.sh
```

Für einen ersten Test kannst du `examples/demo.ged` öffnen. Die integrierte Hilfe
steht auf Deutsch und Englisch zur Verfügung.

Auf anderen Distributionen installierst du Python 3.10 oder neuer mit `venv`,
Graphviz und die Qt-Systembibliotheken über die jeweilige Paketverwaltung.
Die Paketliste für Debian-basierte Systeme steht in
[`install_linux_dependencies.sh`](install_linux_dependencies.sh).

Die GitHub-Prüfung verwendet Ubuntu 24.04 mit einem virtuellen X11-Bildschirm.
Sie prüft die Installation, den Start, einen GEDCOM-Import, die Verwandtensuche
und den Grafik- und PDF-Export.

## English

Extract the full repository download and open a terminal next to `main.py`.
Run `sh ./install_linux.sh` once with internet access. On Ubuntu and Debian it
installs missing system packages and may ask for your `sudo` password. Then run
`sh ./start_linux.sh` in a desktop session. You can try the application with
`examples/demo.ged`. On other distributions, install Python with `venv`, Graphviz
and Qt system libraries through your package manager before running the installer.

[Qt requirements on Linux](https://doc.qt.io/qt-6/linux-requirements.html) · [Graphviz packages](https://graphviz.org/download/)
