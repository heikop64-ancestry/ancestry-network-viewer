#!/bin/sh
set -eu

if ! command -v apt-get >/dev/null 2>&1 || ! command -v dpkg-query >/dev/null 2>&1; then
    printf '%s\n' 'Für dieses Skript wird eine Debian-basierte Distribution benötigt. Siehe LINUX.md.' >&2
    exit 1
fi

set --
for package in python3 python3-venv graphviz fonts-liberation libgl1 libegl1 \
    libxcb-cursor0 libxcb-icccm4 libxcb-image0 libxcb-keysyms1 \
    libxcb-render-util0 libxkbcommon-x11-0 libxcb-randr0 libxcb-shape0 \
    libxcb-xfixes0 libxcb-sync1 libx11-xcb1 libxcb-glx0 libsm6 libice6
do
    status=$(dpkg-query -W -f='${db:Status-Status}' "$package" 2>/dev/null) || status=''
    if [ "$status" != installed ]; then
        set -- "$@" "$package"
    fi
done

if [ "$#" -eq 0 ]; then
    printf '%s\n' 'Die Systempakete sind bereits installiert.'
    exit 0
fi

printf 'Installiere fehlende Systempakete: %s\n' "$*"
if [ "$(id -u)" -eq 0 ]; then
    apt-get -o Acquire::Retries=2 update
    apt-get -o DPkg::Lock::Timeout=60 install -y --no-install-recommends "$@"
elif command -v sudo >/dev/null 2>&1; then
    sudo apt-get -o Acquire::Retries=2 update
    sudo apt-get -o DPkg::Lock::Timeout=60 install -y --no-install-recommends "$@"
else
    printf '%s\n' 'Für die erstmalige Installation der Systempakete werden Adminrechte benötigt.' >&2
    exit 1
fi
