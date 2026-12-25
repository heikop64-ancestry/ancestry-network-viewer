#!/bin/sh
set -eu

case "$0" in
    */*) script_dir=${0%/*} ;;
    *) script_dir=. ;;
esac
cd -- "${script_dir:-/}"
python_cmd=${AHNEN_NETZ_PYTHON:-python3}
venv_python=.venv/bin/python

if command -v apt-get >/dev/null 2>&1 && command -v dpkg-query >/dev/null 2>&1; then
    sh ./install_linux_dependencies.sh
fi

if ! command -v "$python_cmd" >/dev/null 2>&1 ||
   ! "$python_cmd" -c 'import sys; sys.exit(sys.version_info < (3, 10))'; then
    printf '%s\n' 'Python 3.10 oder neuer wird benötigt. Siehe LINUX.md.' >&2
    exit 1
fi

if ! command -v dot >/dev/null 2>&1; then
    printf '%s\n' 'Graphviz (dot) fehlt. Bitte über die Paketverwaltung installieren. Siehe LINUX.md.' >&2
    exit 1
fi

if [ ! -x "$venv_python" ] || ! "$venv_python" -m pip --version >/dev/null 2>&1; then
    if ! "$python_cmd" -m venv .venv; then
        printf '%s\n' 'Die Python-Umgebung konnte nicht erstellt werden. Prüfe, ob das Modul venv installiert ist.' >&2
        exit 1
    fi
fi

"$venv_python" -m pip install -r requirements.txt
if ! QT_QPA_PLATFORM=offscreen "$venv_python" -c 'from PySide6.QtWidgets import QApplication; app = QApplication([])'; then
    printf '%s\n' 'Qt konnte nicht initialisiert werden. Prüfe die Qt-Systembibliotheken in LINUX.md.' >&2
    exit 1
fi

printf '%s\n' 'Einrichtung abgeschlossen. Starte das Programm mit sh ./start_linux.sh.'
