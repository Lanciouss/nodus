#!/bin/sh
set -eu
[ "$(id -u)" = 0 ] || { echo 'Run with sudo on the controller.' >&2; exit 1; }
script_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
command -v ssh >/dev/null
python3 -m venv /opt/power-control-terminal
/opt/power-control-terminal/bin/pip install -r "$script_dir/terminal-requirements.txt"
id power-terminal >/dev/null 2>&1 || useradd --system --home-dir /var/lib/power-control-terminal --create-home --shell /usr/sbin/nologin power-terminal
install -d -m 0755 /usr/local/lib/power-control-terminal
install -d -m 0750 -o root -g power-terminal /etc/power-control-terminal
install -m 0644 "$script_dir/terminal_gateway.py" /usr/local/lib/power-control-terminal/
install -m 0644 "$script_dir/power-control-terminal.service" /etc/systemd/system/
systemctl daemon-reload
if [ ! -f /etc/power-control-terminal.json ] || [ ! -f /etc/power-control-terminal/ssh_config ]; then
  echo 'Installed. Complete TERMINAL_SETUP.md before enabling the service. No routing was changed.'
  exit 0
fi
/opt/power-control-terminal/bin/python -c 'import sys; sys.path.insert(0,"/usr/local/lib/power-control-terminal"); from terminal_gateway import load_config, CONFIG; load_config(CONFIG)'
systemctl enable --now power-control-terminal.service
systemctl restart power-control-terminal.service
echo 'Gateway enabled on loopback port 8767. Verify its health, then switch the private Tailscale route as documented.'
