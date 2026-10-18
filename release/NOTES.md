1.0.3 restores the compact navigation pill and positions it lower without adding blank padding inside it, keeps foreground iPhone alerts in Notification Centre, reports unsuccessful system-alert tests honestly, and adds a custom ntfy server/topic per pairing.

Normal alerts require the app to receive events while running. ntfy can use the existing controller publisher or your own HTTPS server, topic, and optional access token. Saved tokens stay on the controller and are never returned to the app. Custom publishing verifies DNS destinations and TLS, pins the checked address, and rejects redirects. The test button is rate-limited, and routine polling/restarts do not replay delivered events. Existing Telegram and scheduler alerts are unchanged.

Private power control, schedules, and SSH terminals over Tailscale. Pair a new app with a short-lived eight-digit code; devices are added manually.

Downloads:
- **Controller archive:** verified upgrade for an existing Power Control v4 controller and terminal gateway. Includes the web app, API, gateway, installer, checksums, and rollback support. It is not a fresh-server installer.
- **iPhone unsigned IPA:** native SwiftUI/WKWebView shell using the same private web interface. Sign and install on your computer with xtool; Apple credentials stay local. Free signing expires after seven days. An IPA download cannot install directly from Safari.

See the repository README for the short setup guide. This is a prerelease for supervised device testing. It is not an App Store release or a security certification. Three build/signing-tool dependency advisories remain tracked. Existing controller devices, schedules, SSH settings, and pairings are preserved by the server upgrade; a newly installed iPhone app must pair again.
