# Security update — 2026-10-13

The Cloudflare security-audit skill completed a standard source audit. Its historical report is at `/home/your-user/security-audit-skill/power-control/run-1/REPORT.md`. The report records zero confirmed vulnerabilities and three source-grounded issues needing deployment/browser validation; this is partial coverage, not a security certification. The audit snapshot and finding verdicts remain unchanged.

## Changes made after the audit

- Static files, including extensionless routes and directory index fallback, are opened through directory descriptors without following symbolic links. Only regular files beneath the configured web directory are served.
- Responses reject framing and restrict base/object elements, with `frame-ancestors 'none'`, `X-Frame-Options: DENY`, and `Referrer-Policy: no-referrer`.
- Protected request bodies are received before acquiring controller state locks. Authentication is checked again after reception, so revocation during upload is respected.
- A ten-second absolute deadline covers request headers and bodies, alongside an inactivity timeout. Expired requests cannot cause controller effects. Incoming requests have a bounded 32-worker pool with a clear busy response.
- General Debian/web installers copy the new helper. Reinstalling the Debian API explicitly restarts it. The dedicated security installer preserves existing terminal/Tailscale routing.
- Environment files and a conventional credentials filename are ignored by Git. This does not remove previously tracked secrets or replace a secrets review.

Confirmation, operation ownership, pairing, controller state schemas, power commands, and SSH target policy retain their existing behavior. No new application dependencies were installed.

## Verification

All 41 backend tests passed in an OS-enforced sandbox with isolated loopback, read-only source/dependencies, an empty allowlisted environment, bounded resources, and temporary-only writes. Tests use dummy accounts/data and mocked controller effects. Installer tests cover manifest validation, unsafe files, atomic replacement, successful installation, and health-failure rollback with both an existing and absent helper. Service commands and installer health checks are mocked in those transaction tests; real systemd activation remains unverified until installation.

The earlier unchanged frontend suite passed all 19 tests. Both modified shell installers passed syntax checks; `git diff --check` and both audit-schema validators passed. Existing aiohttp deprecation/AppKey warnings remain. No frontend code changed in this security pass, so no new UI build was needed.

## Activate on DebianServer

The release was copied to `/home/your-user/power-control-security-update-2026-10-13` on DebianServer, with directory mode 0700 and file mode 0600. Remote checksums match the release manifest. The installed API checksum matches the original audited source, and the API and terminal services were active at staging time.

Run on DebianServer:

```sh
cd ~/power-control-security-update-2026-10-13
sudo python3 -I ./install-security-update.py
```

The sudo password must be entered locally on DebianServer. The update is staged, not activated by this task. It checks release hashes and installed source before changing files, backs up the previous API/helper under a private `/var/backups/power-control-security-*` directory, replaces files atomically, and briefly restarts only `power-control-api.service`. It checks the loopback API and app, and restores the previous source if activation fails. It does not modify pairings, schedules, SSH keys/accounts, the web UI, or Tailscale routes. Source guard failure means the installed version must be reviewed before replacement.

The updated API checksum is `ca9beac92f20f82cf471386b1de8d200784a416ae2feef04e7bd553013c419ce`; helper checksum is `f361e09b946c8611cab8a359417e0cf40c171e03d277443bdbf7c6c1977771cb`.

## Remaining scope

The externally installed legacy power-controller/bridge implementation, deployed SSH/sudo permissions, Tailscale ACL/routing policy, browser-specific framing/storage behavior, and current dependency advisories were not fully verified. The installed API path ownership was checked during staging, but that does not establish permissions for every external service or file. No live attack probes or real power/terminal operations were used.

Controller-wide pairing and terminal access to explicitly enabled targets are the current intended authority model. Per-device/terminal roles should be a separate product change before sharing access with less trusted users.
