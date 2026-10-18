#!/bin/sh
set -eu
[ "$(id -u)" = 0 ] || { echo 'Run with sudo on DebianServer.' >&2; exit 1; }
script_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
test -f "$script_dir/dist/index.html"
backup="/usr/local/share/power-control-web-backup-$(date +%Y%m%d-%H%M%S)"
cp -a /usr/local/share/power-control-web "$backup"
cp -a "$script_dir/dist/." /usr/local/share/power-control-web/
echo "UI installed. Previous build: $backup"
sh "$script_dir/install-terminal.sh"
echo 'Next, enable the controller terminal with: sudo python3 ./setup-terminal-server.py'
