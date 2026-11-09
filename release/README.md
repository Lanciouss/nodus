# Nodus 1.1.2 — private controller release

Nodus connects your phone or browser to an existing Power Control v4 Linux controller over your private Tailscale network. Create the owner account with a short-lived eight-digit controller code, then sign in from each client. No devices, MAC addresses, account passwords, or controller addresses are preloaded.

## Server package

This first release is an **upgrade for an existing v4 controller with the terminal gateway installed**. It is not a standalone power-controller installer for an arbitrary new server. It requires the existing root-owned `server-power-control`, `power_loader.py`, and `laptop_controls.py` bridge, the API and terminal systemd units, Python, Tailscale, and the terminal virtual environment with aiohttp >=3.14.1,<4. It supports the configured `server` and optional `laptop` bridge targets. Additional arbitrary machines need another backend adapter.

Download the controller archive and its `.sha256` from the same GitHub release. Check the GitHub repository and release you trust, then on the controller:

```sh
sha256sum -c nodus-controller-1.1.2-linux.tar.gz.sha256
tar -xzf nodus-controller-1.1.2-linux.tar.gz
cd nodus-1.1.2
python3 -I ./install.py --check
sudo python3 -I ./install.py
```

The installer verifies payload hashes and the supported installed source. It refuses unknown versions or unsafe files, creates a root-owned versioned web directory and a private backup, switches the API's web-root drop-in, and enables/restarts the existing API and terminal units. Open terminal shells will disconnect briefly. Pairings, schedules, legacy services, SSH keys/targets, and Tailscale routes are preserved. Failed local health checks restore the previous code and web selection. To roll back later, use this release’s installer and its printed backup path. Restoring a pre-account release revokes account sessions before loading older authentication code. Owner data remains for a later upgrade; legacy pairings and schedules are kept:

```sh
sudo python3 -I ./install.py --rollback /var/backups/nodus-PRINTED-SUFFIX
```

Port 8444 must already privately proxy `http://127.0.0.1:8767`. Never publish this controller with Funnel. The installer leaves unrelated routes unchanged. The service starts at boot through its existing systemd units. The web app is also usable in Safari; Add to Home Screen is optional.

## Backend-only upgrades (no frontend export)

From a reviewed source checkout, build without Node, Expo, or any `dist` directory:

```sh
python3 scripts/package-release.py --backend-only --version 1.1.3-backend --output builds/releases
```

This produces `nodus-backend-1.1.3-backend-linux.tar.gz` and its SHA-256 file.
Verify/extract it, then use the same `install.py --check`, installation and rollback
commands above. The existing-controller prerequisites and source/permission gates
still apply. Backend-only installation and rollback never write web assets or the
web-root drop-in, and preserve unit enablement, owner/configuration and schedules.
Both local API health routes must pass; the selected web version may differ.
Only explicitly listed runtime modules ship; no collector/service provisioning,
frontend build, recording enablement or new connector configuration is performed.
New modules may be absent before upgrading; unknown existing contents are refused.
Rollback verifies the entire backup and every affected destination/ancestor
before changing code, removing new modules or retiring sessions. Manual rollback
holds the same exclusive upgrade lock as installation; automatic failure rollback
uses the lock already held. Historical five-module full-release backups are recognized only as that
exact set; unrelated modules are left alone. Full-web packaging with `--dist`
retains its existing manifest, archive naming and web-selection behavior.

## Connect the app

1. Connect the phone to the same Tailscale network as the controller.
2. Open the private HTTPS app address printed by the installer, including `:8444`.
3. On the controller run `sudo python3 /usr/local/lib/power-control-api/api.py pair`.
4. In **Settings → Account**, create the owner with your chosen username, password and fresh code. Import saved devices when offered. Other clients sign in to restore the workspace. An empty workspace uses **Connect a controller** to select its target. [Account guide](https://github.com/Lanciouss/nodus/blob/main/docs/accounts.md).
5. Add the laptop from Devices, choose this controller, and select its configured `laptop` target. Wake-on-LAN and terminal access require their existing bridge/SSH setup; app pairing alone does not configure the operating system or SSH keys.

For a laptop whose power controls work but Terminal asks for an SSH target, follow the [guided laptop terminal setup](https://github.com/Lanciouss/nodus/blob/main/docs/laptop-terminal.md). The helper is in the source checkout, separate from this controller upgrade archive.

Each valid pairing controls that controller's inventory and its enabled terminal targets. Use this release with trusted private owners. Revoke a lost app with the controller's `list-pairings` and `revoke PAIRING_ID` commands. Never share codes, bearer tokens, passwords, or private keys on GitHub.

## iPhone release

The iPhone download is an **unsigned IPA**, built with xtool on a GitHub Mac runner. The app is a native SwiftUI/WKWebView shell for the same private HTTPS interface; terminal rendering and device controls run in that interface. It does not turn the Expo project into a native React Native terminal. It asks for your controller address at first launch and uses normal TLS verification. Sign in, pairing, and web storage remain inside the controller's origin. Existing Safari pairings do not migrate automatically.

On the Linux computer, install the verified xtool release and connect your iPhone over USB. Then:

```sh
xtool auth
xtool install --usb ./Nodus-1.1.2-unsigned.ipa
```

Enter Apple credentials and two-factor codes locally in xtool, not in this project or chat. Trust the computer, enable Developer Mode if prompted, and trust your developer certificate in iPhone Settings. Installing an already-built IPA does not require downloading a local Xcode SDK. Free Personal Team signing expires after seven days and must be renewed; xtool does not remove this Apple restriction. A GitHub IPA download cannot be installed by tapping it in Safari. The phone still needs Tailscale and the running controller.

An unsigned build is not proof of physical-device compatibility. Complete the [phone and hardware acceptance checks](https://github.com/Lanciouss/nodus/blob/main/docs/release-acceptance.md) before broader distribution. Build tooling still has three [tracked dependency advisories](https://github.com/Lanciouss/nodus/blob/main/docs/dependency-decisions.md).

## Notifications and controller addresses

Saved controller addresses are in Settings in the iPhone app. Notifications offers Normal, ntfy, and Off per pairing. Normal delivers events received while the app is running; iOS may suspend it after backgrounding. Enable device permission explicitly in Settings. ntfy can reuse the root-owned `/usr/local/sbin/server-power-manager` publisher and `/etc/n8n-power.conf`, or use a server and topic entered under “Set up my own ntfy server and topic.” Legacy custom setup is pairing-scoped. Account sessions share their notification destination and mode; device permission stays local. An optional access token is sent over HTTPS, saved in the root-only controller state, never returned to the app, and removed when that pairing is revoked. Changing the destination clears its old token. Custom servers require a public HTTPS address or a Tailscale `.ts.net` hostname with valid TLS. Redirects, localhost, link-local and other private-network addresses are rejected. Subscribe to its existing topic in the ntfy iPhone app. A paired app can queue one test per minute. Existing Telegram and scheduler alerts remain independent.

Alerts distinguish an accepted power command from an observed device state. They cover rejected/unconfirmed results, schedule saves and five-minute reminders, pending shutdown changes, managed-device availability, and unexpected terminal closure while the app is connected. The controller cannot report its own loss of power or internet while offline. Self-hosted ntfy iPhone delivery depends on the existing server’s upstream push configuration and phone access to that server.
