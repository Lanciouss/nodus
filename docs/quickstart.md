# Install and pair Nodus

[Back to Nodus](../README.md)

## Before you start

- An existing Power Control v4 controller, its laptop bridge if needed, and the API and terminal gateway services. Version 1.0.3 is an upgrade, not a fresh-server installer.
- Python, Tailscale, and the existing terminal virtual environment with aiohttp >=3.14.1,<4 on the controller.
- Private HTTPS port 8444 already proxying the gateway on loopback port 8767.
- The phone and controller on the same Tailscale network.

No devices, MAC addresses, or controller addresses ship preloaded. For API and gateway reference, see [backend setup](../backend/README.md) and [terminal setup](../backend/TERMINAL_SETUP.md). Both still require the existing v4 controller.

## 1. Upgrade the controller

Download the archive and checksum from the [1.0.3 release](https://github.com/Lanciouss/nodus/releases/tag/v1.0.3). Run on the controller, from the download directory:

```sh
sha256sum -c nodus-controller-1.0.3-linux.tar.gz.sha256
tar -xzf nodus-controller-1.0.3-linux.tar.gz
cd nodus-1.0.3
python3 -I install.py --check
sudo python3 -I install.py
```

Continue after **Installed and healthy**. Save the printed private app URL and backup path. Existing API connections and terminal shells briefly disconnect. Pairings, schedules, SSH configuration, and private routes are preserved. See [rollback](../release/README.md#server-package) if needed.

## 2. Pair your phone or browser

1. Connect Tailscale on the phone or computer.
2. Open the printed private HTTPS address, including <code>:8444</code>.
3. On the controller, run:

   ```sh
   sudo python3 /usr/local/lib/power-control-api/api.py pair
   ```

4. Choose **Connect a controller** in Nodus. Enter a profile name, the same HTTPS address, and the eight-digit code. Codes expire after two minutes and five failed attempts.
5. Select the controller target. In iPhone Safari, use **Share → Add to Home Screen** if you want the web app on your Home Screen.

Each controller profile pairs separately. A native iPhone app and Safari have separate storage, so pair each installation.

## 3. Add the managed laptop

Open **Devices → +**, choose the paired controller, and select its configured **laptop** target. The reference address in the form does not configure SSH or change the bridge.

For an interactive shell, follow [Connect a laptop](laptop-terminal.md). No second laptop pairing code is needed.

## Optional iPhone app

The release IPA is unsigned. Install [xtool from its official instructions](https://github.com/xtool-org/xtool), download the IPA, and connect the unlocked iPhone by USB:

```sh
xtool auth
xtool install --usb ./Nodus-1.0.3-unsigned.ipa
```

Enter Apple credentials and verification codes locally in xtool. Accept Trust on the phone, enable Developer Mode if prompted, and trust the developer certificate in iPhone Settings if requested. Free Personal Team signing lasts seven days and needs renewal. Downloading the IPA in Safari alone does not install it.

Open the app, save the controller's private HTTPS address, and pair using step 2. The native shell loads the controller's web interface; Tailscale and the controller must remain available.

## Notifications

In **Settings → Notifications**, choose **Normal**, **ntfy**, or **Off**. Normal alerts require device permission and events received while the app is running. For background delivery through the separate ntfy app, enter your HTTPS server, topic, and optional token, then subscribe to that topic in ntfy. Wait at least a minute between tests.

Notification tokens stay in the controller's root-only state and are not returned to the app. [Notification details and limits](../release/README.md#notifications-and-controller-addresses).

## If something fails

| What you see | Next step |
| --- | --- |
| Site cannot be reached | Check Tailscale, controller power, and the exact printed HTTPS address and port. |
| Pairing code rejected | Generate a fresh code on the intended controller; use it within two minutes. |
| Reachable, but Terminal asks for an SSH target | Complete the [separate terminal setup](laptop-terminal.md). |
| Unsupported installed source | Compare with the [release requirements](../release/README.md); do not bypass the hash check. |
| Generic laptop icon | Apply the [OS-metadata update](laptop-terminal.md#show-the-arch-linux-logo), then refresh. |

Revoke a lost app using <code>list-pairings</code> and <code>revoke PAIRING_ID</code> in the controller API CLI. Never publish codes, tokens, passwords, or private keys.
