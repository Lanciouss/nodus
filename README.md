<img src="docs/images/wordmark.svg" width="620" alt="Nodus — Your devices. Connected." />

Private device controls, schedules, and SSH terminals over Tailscale.

<img src="docs/images/app-preview.jpg" width="300" alt="Actual app preview: device map, swipeable control card, and navigation" />

*Sample devices shown. A new app starts empty.*

### Server

Version 1.0 upgrades an **existing Power Control v4 controller and terminal gateway**. It is not a fresh-server installer.

Download the controller archive and checksum from [Releases](https://github.com/Lanciouss/nodus/releases/tag/v1.0.2), then run on the server:

```sh
sha256sum -c nodus-controller-1.0.2-linux.tar.gz.sha256
tar -xzf nodus-controller-1.0.2-linux.tar.gz
cd nodus-1.0.2
python3 -I install.py --check
sudo python3 -I install.py
```

Open the printed HTTPS address with Tailscale connected. Existing devices, pairings, and schedules are preserved.

### iPhone

Download the **unsigned IPA** from [Releases](https://github.com/Lanciouss/nodus/releases/tag/v1.0.2). On your Linux computer with [xtool](https://github.com/xtool-org/xtool) installed and your iPhone connected by USB:

```sh
xtool auth
xtool install --usb ./Nodus-1.0.2-unsigned.ipa
```

Enter Apple credentials locally. Free Apple signing needs renewal every seven days. The IPA cannot install directly from Safari.

### Connect

On the server, run `sudo python3 /usr/local/lib/power-control-api/api.py pair`. In the app, enter your private HTTPS address and the eight-digit code. Add your laptop manually afterward.

[Setup, requirements & rollback](release/README.md) · [Security and release status](RELEASE_V1.md)
