# Private terminal setup

The gateway runs as `power-terminal`, never root, on loopback port 8767. It forwards the existing app/API to port 8766. Existing power services remain unchanged. It authenticates against the existing API, requires the configured browser Origin for WebSockets, and permits only server-configured targets that also appear in the controller device list. All paired phones gain terminal access to explicitly enabled targets. Do not enable a target for a pairing you do not trust with a shell.

The frontend currently supports Safari/Home Screen/web; native terminal rendering is not implemented.

## Install

Copy this backend folder to the controller and run:

```sh
sudo sh ./install-terminal.sh
```

Requires Python venv support and OpenSSH client. The installer installs the approved aiohttp dependency into its own virtual environment. If `venv` is missing, install the Debian `python3-venv` package first. It does not change any Tailscale route or existing SSH key.

## Default controller account

For the controller itself, after installation run:

```sh
sudo python3 ./setup-terminal-server.py
```

This uses the existing account that invoked sudo, generates a dedicated server-held SSH key, authorizes that public key for that account, pins the host key from the controller's local public host-key file, and enables the gateway at boot. It refuses to overwrite existing terminal configuration. No app devices are added. Every phone paired to this controller can use this enabled terminal target.

## Configure targets

Create `/etc/power-control-terminal.json` as root, readable by `power-terminal`. Set `origin` to your existing app HTTPS origin, including port, without a trailing slash. Start with an empty `targets` object. For each target you explicitly enable, use its controller target ID as the key and a simple SSH alias plus an accurate `user@host` display label as its value:

```json
{
  "origin": "https://YOUR-CONTROLLER:8444",
  "targets": {}
}
```

An enabled target value has the shape `{ "alias": "chosen-ssh-alias", "label": "your-user@your-host" }`. This is configured on the server, not inferred from a device's reference address. The current legacy controller exposes only `server` and `laptop`; additional targets require a compatible controller adapter.

Create `/etc/power-control-terminal/ssh_config` containing one explicit `Host` block per alias with `HostName`, `User`, `IdentityFile`, and `UserKnownHostsFile`. Use a normal device account, not root. Never enable agent forwarding, local commands, or proxy commands. Do not reuse the existing restricted power-agent key: that key intentionally cannot open a shell.

Generate a dedicated key locally on the controller using `ssh-keygen`. Keep its private key readable only by `power-terminal`; install the public key on each intended device account. Do not paste private keys into chat or the app. Verify each device's host-key fingerprint directly on that device before adding it to the dedicated known-hosts file. Do not disable host-key checking.

Test each configured alias without sending power commands:

```sh
sudo -u power-terminal ssh -F /etc/power-control-terminal/ssh_config -o BatchMode=yes -o StrictHostKeyChecking=yes chosen-ssh-alias id
```

Then run the installer again to enable the service at boot. Restart the service after changing targets; existing sessions close.

## Switch the private app route

First verify:

```sh
curl --fail http://127.0.0.1:8767/v1/health
sudo systemctl status power-control-terminal.service
sudo tailscale serve status
```

Confirm your app port is private (no Funnel), and save the current route. For the existing app on port 8444:

```sh
sudo tailscale serve --bg --https=8444 8767
```

Reload the Home Screen app. Device → Terminal → Review connection → Connect terminal. The review names the SSH account and destination. Opening a shell does not execute a power action, but commands typed there run directly with the account's permissions.

No reconnect replays commands. Closing the screen terminates the SSH connection, but detached jobs can continue. Sessions expire after approximately 5 minutes without input or 30 minutes total; revocation is checked every 15 seconds. Maximum four concurrent sessions. Remote terminal output is rendered as terminal data, never HTML. No terminal contents or pairing tokens are written to gateway logs.

## Roll back

```sh
sudo tailscale serve --bg --https=8444 8766
sudo systemctl disable --now power-control-terminal.service
```

This restores the existing API/web route without removing device settings or schedules.
