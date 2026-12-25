# Ahnen-Netz-Betrachter unter Linux

Lade den vollständigen Quellcode aus GitHub herunter und öffne ein Terminal im
entpackten Ordner neben `main.py`.

Auf Ubuntu oder Debian lassen sich Python, Graphviz und die üblichen Qt-Bibliotheken
mit der Systempaketverwaltung einrichten.

```sh
sudo apt update
sudo apt install python3 python3-venv graphviz fonts-liberation libgl1 libegl1 \
  libxcb-cursor0 libxcb-icccm4 libxcb-image0 libxcb-keysyms1 \
  libxcb-render-util0 libxkbcommon-x11-0 libxcb-randr0 libxcb-shape0 \
  libxcb-xfixes0 libxcb-sync1 libx11-xcb1 libxcb-glx0 libsm6 libice6
```

Die Ersteinrichtung installiert PySide6 mit Internetzugang in eine lokale
Python-Umgebung. Danach kannst du die Anwendung aus einer Desktop-Sitzung starten.

```sh
sh ./install_linux.sh
sh ./start_linux.sh
```

Für einen ersten Test kannst du `examples/demo.ged` öffnen. Die integrierte Hilfe
steht auf Deutsch und Englisch zur Verfügung.

Die GitHub-Prüfung verwendet Ubuntu 24.04 mit einem virtuellen X11-Bildschirm.
Sie prüft die Installation, den Start, einen GEDCOM-Import, die Verwandtensuche
und den Grafik- und PDF-Export.

## English

Extract the full repository download and open a terminal next to `main.py`.
On Ubuntu or Debian, install the system packages listed above. Run
`sh ./install_linux.sh` once with internet access, then run `sh ./start_linux.sh`
in a desktop session. You can try the application with `examples/demo.ged`.

[Qt requirements on Linux](https://doc.qt.io/qt-6/linux-requirements.html) · [Graphviz packages](https://graphviz.org/download/)
