#!/bin/sh
set -eu

if [ "$(id -u)" -ne 0 ]; then
  echo "Run this installer with sudo on the Debian controller." >&2
  exit 1
fi

script_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
dist="$script_dir/dist"
test -f "$dist/index.html" || { echo "Static web export is missing index.html." >&2; exit 1; }
test -f "$dist/manifest.json" || { echo "Static web export is missing manifest.json." >&2; exit 1; }
test -f "$dist/power-control-icon.png" || { echo "Static web export is missing its Home Screen icon." >&2; exit 1; }
test -f "$script_dir/api.py" || { echo "Updated API source is missing." >&2; exit 1; }
test -f "$script_dir/owner_accounts.py" || { echo "Owner account source is missing." >&2; exit 1; }
test -f "$script_dir/http_security.py" || { echo "API security helper is missing." >&2; exit 1; }

python3 - <<'PY'
import json
import subprocess
import sys

status = json.loads(subprocess.check_output(["tailscale", "serve", "status", "--json"]))
for host, config in status.get("Web", {}).items():
    if host.endswith(":8444") and config.get("Handlers", {}).get("/") != {"Proxy": "http://127.0.0.1:8766"}:
        sys.exit("Tailscale HTTPS port 8444 already serves something else; no changes were made.")
for host, enabled in status.get("AllowFunnel", {}).items():
    if host.endswith(":8444") and enabled:
        sys.exit("Port 8444 has public Funnel enabled; no changes were made.")
PY

install -d -m 0755 /usr/local/share/power-control-web
cp -a "$dist/." /usr/local/share/power-control-web/
install -m 0644 "$script_dir/http_security.py" /usr/local/lib/power-control-api/http_security.py
install -m 0644 "$script_dir/api.py" /usr/local/lib/power-control-api/api.py
install -m 0644 "$script_dir/owner_accounts.py" /usr/local/lib/power-control-api/owner_accounts.py
install -d -m 0755 /etc/systemd/system/power-control-api.service.d
printf '[Service]\nEnvironment=POWER_CONTROL_WEB_ROOT=/usr/local/share/power-control-web\n' > /etc/systemd/system/power-control-api.service.d/20-web.conf
chmod 0644 /etc/systemd/system/power-control-api.service.d/20-web.conf
systemctl daemon-reload
systemctl restart power-control-api.service

ready=false
for attempt in 1 2 3 4 5 6 7 8 9 10; do
  if curl --fail --silent --max-time 2 http://127.0.0.1:8766/v1/health >/dev/null \
    && curl --fail --silent --max-time 2 http://127.0.0.1:8766/ >/dev/null \
    && curl --fail --silent --max-time 2 http://127.0.0.1:8766/manifest.json >/dev/null; then
    ready=true
    break
  fi
  sleep 1
done
if [ "$ready" != true ]; then
  echo "Web app or API did not become healthy. Inspect: sudo journalctl -u power-control-api.service -n 80" >&2
  exit 1
fi

tailscale serve --bg --https=8444 8766
python3 - <<'PY'
import json
import subprocess
import sys

status = json.loads(subprocess.check_output(["tailscale", "serve", "status", "--json"]))
matches = [(host, config) for host, config in status.get("Web", {}).items() if host.endswith(":8444")]
if len(matches) != 1 or matches[0][1].get("Handlers", {}).get("/") != {"Proxy": "http://127.0.0.1:8766"}:
    sys.exit("The app is installed locally, but the private HTTPS route needs inspection.")
if any(host.endswith(":8444") and enabled for host, enabled in status.get("AllowFunnel", {}).items()):
    sys.exit("Port 8444 has public Funnel enabled. Disable Funnel for this port before continuing.")
print("Private Home Screen app: https://" + matches[0][0] + "/")
PY
echo "The same URL serves the app and API; enter it as the controller address in the app."
