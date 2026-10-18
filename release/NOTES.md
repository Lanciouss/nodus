Private power control, schedules, and SSH terminals over Tailscale. Pair a new app with a short-lived eight-digit code; devices are added manually.

Downloads:
- **Controller archive:** verified upgrade for an existing Power Control v4 controller and terminal gateway. Includes the web app, API, gateway, installer, checksums, and rollback support. It is not a fresh-server installer.
- **iPhone unsigned IPA:** native SwiftUI/WKWebView shell using the same private web interface. Sign and install on your computer with xtool; Apple credentials stay local. Free signing expires after seven days. An IPA download cannot install directly from Safari.

See the repository README for the short setup guide. This is a prerelease for supervised device testing. It is not an App Store release or a security certification. Three build/signing-tool dependency advisories remain tracked. Existing controller devices, schedules, SSH settings, and pairings are preserved by the server upgrade; a newly installed iPhone app must pair again.
