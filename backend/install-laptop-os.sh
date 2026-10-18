#!/bin/sh
set -eu

if [ "$(id -u)" -ne 0 ]; then
  echo "Run this installer with sudo on the laptop." >&2
  exit 1
fi

script_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
installed=/usr/local/sbin/laptop-power-agent
expected=2d1eaa16d1ecfca4206b81080cc0d24ba3f9a9daff33fb24ca00627bf0c9d4ff
current=$(sha256sum "$installed" | cut -d ' ' -f 1)
if [ "$current" != "$expected" ]; then
  echo "The laptop agent has changed since review. No files were changed." >&2
  exit 1
fi

python3 -m py_compile "$script_dir/legacy-v4/laptop-power-agent"
backup="$installed.before-power-control-os"
if [ -e "$backup" ]; then
  echo "Backup already exists at $backup. No files were changed." >&2
  exit 1
fi
cp -p "$installed" "$backup"
install -m 0755 "$script_dir/legacy-v4/laptop-power-agent" "$installed"
systemctl restart laptop-power-agent.service
systemctl is-active --quiet laptop-power-agent.service
echo "Laptop agent updated. Previous version: $backup"
