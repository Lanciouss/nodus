<p align="center"><img src="docs/images/wordmark.svg" width="620" alt="Nodus. Your devices. Connected." /></p>

<p align="center">Power controls, schedules, and SSH terminals for your private machines.</p>

<p align="center">
<a href="https://github.com/Lanciouss/nodus/releases/tag/v1.1.0">Download 1.1.0</a> ·
<a href="docs/quickstart.md">Install guide</a> ·
<a href="docs/laptop-terminal.md">Connect a laptop</a>
</p>

<table>
<tr><th>Device map</th><th>Power controls</th><th>Five themes</th></tr>
<tr>
<td><img src="docs/images/mobile-devices.png" width="280" alt="Device map with a controller, Arch laptop, and swipeable control card" /></td>
<td><img src="docs/images/mobile-controls.png" width="280" alt="Device controls with terminal access and automatic boot and shutdown settings" /></td>
<td><img src="docs/images/mobile-appearance.png" width="280" alt="Appearance panel showing the five dark themes" /></td>
</tr>
</table>

Actual mobile browser captures with sample devices. New installations start empty.

## What you can do

- **Control power:** wake supported machines, review shutdown requests, and cancel pending shutdowns.
- **Schedule:** set automatic boot and shutdown times for configured controller targets.
- **Open terminals:** use separate SSH tabs, with keys stored on the controller and confirmation before leaving live shells.
- **Share your workspace:** sign in on web and iPhone to restore saved devices, controller profiles and appearance.
- **Switch controllers:** save and select separate authorized controller profiles.
- **Choose alerts:** Normal alerts while connected, or your own ntfy server and topic.
- **Adjust appearance:** five dark themes, contrast choices, and reduced-motion support.

## How it connects

<img src="docs/images/connection-diagram.svg" width="1000" alt="A phone connects over private Tailscale HTTPS to the controller, which manages the laptop through separate power and key-only SSH connections" />

Create an owner account on the controller, then sign in from your other clients. The laptop uses that controller’s authorization; it needs no separate phone-to-laptop API.

## Start here

> [!NOTE]
> Version 1.1.0 upgrades an existing Power Control v4 controller with the terminal gateway installed. A fresh-server installer is not included. Supported targets are the controller and its configured laptop bridge. Check the [requirements](docs/quickstart.md#before-you-start) first.

### 1. Upgrade the controller

Download the controller archive and checksum from [Releases](https://github.com/Lanciouss/nodus/releases/tag/v1.1.0). Run on the controller:

```sh
sha256sum -c nodus-controller-1.1.0-linux.tar.gz.sha256
tar -xzf nodus-controller-1.1.0-linux.tar.gz
cd nodus-1.1.0
python3 -I install.py --check
sudo python3 -I install.py
```

Wait for **Installed and healthy**. Existing pairings and schedules are preserved; active API connections and terminal shells briefly disconnect.

### 2. Connect your phone

Turn on Tailscale and open the private HTTPS address printed by the installer. On the controller, generate a code:

```sh
sudo python3 /usr/local/lib/power-control-api/api.py pair
```

In **Settings → Account**, create the owner with your chosen username, password and fresh code. Import saved devices when offered. On another browser or iPhone, open the same address and sign in; your devices and appearance return. For an empty workspace, choose **Connect a controller** and select its target. In Safari, **Share → Add to Home Screen** installs the web app. [Account setup and recovery](docs/accounts.md).

<details>
<summary>Prefer the iPhone app?</summary>

Download the unsigned IPA from the same release. With [xtool](https://github.com/xtool-org/xtool) installed and your unlocked iPhone connected by USB:

```sh
xtool auth
xtool install --usb ./Nodus-1.1.0-unsigned.ipa
```

Enter Apple credentials locally. Complete the iPhone trust and Developer Mode prompts when needed. Free Apple signing needs renewal every seven days; tapping the IPA in Safari does not install it. [iPhone instructions](docs/quickstart.md#optional-iphone-app).

</details>

### 3. Add your laptop and enable Terminal

In **Devices → +**, choose the paired controller and its managed **laptop** target. Power controls require an existing laptop bridge and wake configuration.

Run the guided terminal setup **on the Linux laptop**, as your normal user:

```sh
git clone https://github.com/Lanciouss/nodus.git
cd nodus
python3 backend/setup-laptop-terminal.py --configure
```

It asks for the controller SSH address and LAN IP, detects the laptop account and interface, and prompts for sudo locally. It requires an already trusted, key-based SSH connection to the controller. All phones paired to that controller gain access to the enabled shell.

After **Verified interactive SSH**, open **Laptop → Terminal → Review connection → Connect terminal**. Run <code>whoami</code> to check the account.

**Reachable but Terminal unavailable? Missing the Arch logo?** Follow the [short laptop guide](docs/laptop-terminal.md), including the OS-metadata update. This setup is verified on the MSI Arch laptop and iPhone.

## Help and project details

| Looking for | Go to |
| --- | --- |
| Owner account, sync and recovery | [Account guide](docs/accounts.md) |
| Requirements, install, pairing, iPhone | [Start here](docs/quickstart.md) |
| Laptop SSH, firewall, OS logos | [Connect a laptop](docs/laptop-terminal.md) |
| Backups, rollback, notification limits | [Release guide](release/README.md) |
| SSH policy and manual setup | [Terminal reference](backend/TERMINAL_SETUP.md) |
| Remaining dependency advisories | [Dependency decisions](docs/dependency-decisions.md) |
| Phone testing and signing renewal | [Release acceptance](docs/release-acceptance.md) |
| Run checks or work on the app | [Contributing](CONTRIBUTING.md) |

Keep the controller private to Tailscale. Every valid pairing can control its inventory and enabled terminal targets; pair only trusted devices. [MIT license](LICENSE).
