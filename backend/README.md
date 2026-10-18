# Private controller backend

This adapter calls the existing Debian v4 power controller. It does not install or replace the original Telegram service, laptop bridge, SSH key, or root-owned bridge configuration. It exposes only the two target IDs already implemented by that bridge: `server` and `laptop`. The app must be paired and the targets must be selected manually. A fresh app has no devices.

The API listens on `127.0.0.1:8766`. Tailscale Serve publishes private HTTPS on port `8443`. The installer rejects a public Funnel configuration on that port and leaves the existing port `443` route alone. It must run as root because the v4 controller state and service are root-owned. Review `install-debian.sh`, `api.py`, `legacy_v4.py`, and `power-control-api.service` before running it.

## Safari Home Screen app

The native app has a private Home Screen web build as a no-membership option. The PWA and its `/v1` API use one same-origin private Tailscale URL on port `8444`; the existing native API URL on port `8443` remains available. To stage it, export with `sh scripts/build-web.sh /tmp/power-control-pwa-export`, then copy the `dist` contents into an `install-web.sh` staging folder alongside the updated `api.py`. On Debian run:

```bash
cd ~/power-control-pwa-stage
sudo sh ./install-web.sh
```

On the iPhone, connect Tailscale, open `https://controller.example.ts.net:8444/` in Safari, tap Share → Add to Home Screen, enable **Open as Web App**, and tap Add. Apple documents this flow in [Safari for iPhone](https://support.apple.com/guide/iphone/open-as-web-app-iphea86e5236/27/ios/27).

In the PWA, use `https://controller.example.ts.net:8444` as the controller address so API requests stay same-origin. Web pairing is stored in that installed web app's local browser storage and survives relaunch; removing website data or revoking the token requires pairing again. Native app pairing continues to use SecureStore.

On the Debian controller, from the staged directory:

```bash
sudo sh ./install-debian.sh
sudo python3 /usr/local/lib/power-control-api/api.py pair
```

The eight-digit code expires after two minutes and allows five attempts. In the app, add the Debian machine as a controller, enter the private HTTPS address printed by the installer, save, and tap **Pair controller**. Then edit that device and select the `server` target. Add the laptop as a separate device, choose the Debian controller, select the `laptop` target, and save. No target is chosen automatically.

The existing bridge owns the laptop Wake-on-LAN MAC, broadcast network, and UDP port. Once paired, Edit device displays those reported values. Choose Wake-on-LAN and enter matching values with the Debian controller as sender. The app hides Wake now when these values differ. Changing the app settings alone does not change the root-owned bridge. Laptop Auto Boot likewise runs through the existing Debian bridge; laptop Auto Shutdown runs on the laptop agent. Server Auto Boot is an RTC policy, and the actual hardware alarm is reported separately.

The laptop's current agent needs the small OS-reporting update for an Arch mark to appear. On the laptop, review and run:

```bash
sudo sh ./install-laptop-os.sh
```

The script checks the installed agent checksum, saves a backup, installs the version with `/etc/os-release` reporting, restarts the service, and verifies it is active. It does not change power schedules.

To inspect/revoke pairings on Debian:

```bash
sudo python3 /usr/local/lib/power-control-api/api.py list-pairings
sudo python3 /usr/local/lib/power-control-api/api.py revoke PAIRING_ID
```

The app's **Disconnect this phone** action also revokes its token when the controller is reachable. Removing a controller in the app requires disconnecting first, so a token is not orphaned. Tokens are stored hashed in root-only controller state and in iPhone SecureStore. Pairing requires HTTPS and private Tailscale access. No browser CORS access is enabled.

## Operation behavior

The API's `prepare` step checks capabilities and returns an action-specific confirmation valid for two minutes. `execute` records a unique request ID before invoking the v4 controller. Reusing that ID returns the prior result and never replays the action. If a response or downstream acknowledgement is lost, the app shows **unconfirmed** and requires a status refresh. The API does not run shell commands constructed from phone input; it calls the original fixed bridge methods.

The API has simulated tests, but actual wake, shutdown, cancellation, and RTC operation still need supervised testing after installation. Do not assume a machine is off merely because its agent is unavailable. The app's signed iPhone build and on-device Tailscale connectivity also remain to be verified.
