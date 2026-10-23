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

## Existing laptop with a restricted power endpoint

“Reachable” confirms the power agent responded; it does not mean an interactive SSH shell is configured. The power endpoint on port 2222 deliberately rejects terminal sessions. Keep that endpoint and its key restricted.

For the MSI Arch laptop, use `setup-laptop-terminal.py` from a private `~/nodus-laptop-terminal-setup/` directory on the laptop. Put a `plan.json` beside it with these public settings (replace the example addresses and account):

```json
{
  "controller": "your-user@192.168.1.10",
  "controller_address": "192.168.1.10",
  "laptop_address": "192.168.1.20",
  "laptop_user": "your-user",
  "laptop_interface": "enp5s0",
  "port": 2223
}
```

Run `python3 ~/nodus-laptop-terminal-setup/setup-laptop-terminal.py` as the normal laptop user. It uses your already trusted SSH connection to the controller and prompts for sudo in your terminal on each machine. Do not send passwords in chat. OpenSSH and Python must already be installed; this helper installs no packages.

The helper generates a dedicated client key on the controller, enables a separate laptop SSH service limited to the controller's LAN address, and pins the laptop's host public key read directly from its disk. Private keys stay on their respective machines. It permits a normal-account shell with no forwarding, root login, or password login. All existing controller pairings can use this target. It verifies an interactive `id -un` before enabling the app's `laptop` target, preserves the controller target, and backs up configuration under `/var/backups/nodus-laptop-terminal-*`. Failed activation restores the previous configuration. Changing the laptop or controller LAN address requires reviewing the SSH configuration; reserve both addresses in your router.

After success, open the paired controller profile on the phone, select the managed `laptop` device, then Terminal → Review connection → Connect terminal. No new pairing code or API on the laptop is required. Active controller terminal sessions briefly disconnect when its gateway restarts.

If UFW is active, the helper adds one rule for the chosen interface, controller source address, laptop destination address, and terminal TCP port. Existing rules are retained. It never enables an inactive firewall. Other firewall managers require a matching rule configured separately.

For the guided version, run `python3 backend/setup-laptop-terminal.py --configure` from a source checkout on the laptop. It asks for the controller SSH address and LAN IPv4, detects the laptop account/interface/address, and saves the plan outside the checkout. See the [short laptop tutorial](../docs/laptop-terminal.md).
