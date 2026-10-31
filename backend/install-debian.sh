#!/bin/sh
set -eu

if [ "$(id -u)" -ne 0 ]; then
  echo "Run this installer with sudo on the Debian controller." >&2
  exit 1
fi

script_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
test -f /usr/local/sbin/server-power-control || {
  echo "The existing server-power-control installation was not found." >&2
  exit 1
}
test -f /usr/local/sbin/power_loader.py || {
  echo "The existing power_loader.py installation was not found." >&2
  exit 1
}

python3 -m py_compile "$script_dir/api.py" "$script_dir/legacy_v4.py" "$script_dir/owner_accounts.py"
python3 - <<'PY'
import json
import subprocess
import sys

status = json.loads(subprocess.check_output(["tailscale", "serve", "status", "--json"]))
for host, config in status.get("Web", {}).items():
    if host.endswith(":8443") and config.get("Handlers", {}).get("/", {}).get("Proxy") != "http://127.0.0.1:8766":
        sys.exit("Tailscale HTTPS port 8443 already serves something else; no changes were made.")
for host, enabled in status.get("AllowFunnel", {}).items():
    if host.endswith(":8443") and enabled:
        sys.exit("Port 8443 has public Funnel enabled; no changes were made.")
PY

install -d -m 0755 /usr/local/lib/power-control-api
install -m 0644 "$script_dir/http_security.py" /usr/local/lib/power-control-api/http_security.py
install -m 0644 "$script_dir/api.py" /usr/local/lib/power-control-api/api.py
install -m 0644 "$script_dir/owner_accounts.py" /usr/local/lib/power-control-api/owner_accounts.py
install -m 0644 "$script_dir/legacy_v4.py" /usr/local/lib/power-control-api/legacy_v4.py
install -d -m 0700 /var/lib/power-control-api
install -m 0644 "$script_dir/power-control-api.service" /etc/systemd/system/power-control-api.service
systemctl daemon-reload
systemctl enable --now power-control-api.service
systemctl restart power-control-api.service
ready=false
for attempt in 1 2 3 4 5 6 7 8 9 10; do
  if curl --fail --silent --max-time 2 http://127.0.0.1:8766/v1/health >/dev/null; then
    ready=true
    break
  fi
  sleep 1
done
if [ "$ready" != true ]; then
  echo "API service did not become healthy. Inspect: sudo journalctl -u power-control-api.service -n 80" >&2
  exit 1
fi
tailscale serve --bg --https=8443 8766
python3 - <<'PY'
import json
import subprocess
import sys

status = json.loads(subprocess.check_output(["tailscale", "serve", "status", "--json"]))
matches = [(host, config) for host, config in status.get("Web", {}).items() if host.endswith(":8443")]
if len(matches) != 1 or matches[0][1].get("Handlers", {}).get("/", {}).get("Proxy") != "http://127.0.0.1:8766":
    sys.exit("API service started, but the Tailscale HTTPS route needs inspection.")
if any(host.endswith(":8443") and enabled for host, enabled in status.get("AllowFunnel", {}).items()):
    sys.exit("Port 8443 has public Funnel enabled. Disable Funnel for this port before pairing.")
print("Private HTTPS address: https://" + matches[0][0])
PY
echo "The API is private to your tailnet. Generate an eight-digit code with:"
echo "  sudo python3 /usr/local/lib/power-control-api/api.py pair"
