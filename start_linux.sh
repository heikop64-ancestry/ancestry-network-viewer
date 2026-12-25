#!/bin/sh
set -eu

case "$0" in
    */*) script_dir=${0%/*} ;;
    *) script_dir=. ;;
esac
cd -- "${script_dir:-/}"
venv_python=.venv/bin/python

if [ ! -x "$venv_python" ]; then
    printf '%s\n' 'Bitte zuerst sh ./install_linux.sh ausführen.' >&2
    exit 1
fi

if ! command -v dot >/dev/null 2>&1; then
    printf '%s\n' 'Graphviz (dot) fehlt. Siehe LINUX.md.' >&2
    exit 1
fi

exec "$venv_python" main.py "$@"
