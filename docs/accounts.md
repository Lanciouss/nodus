# One workspace on web and iPhone

Your controller hosts one owner account. It shares saved devices, controller profiles, appearance and notification destination across signed-in clients. Live terminal shells stay with their client. SSH keys stay on the controller.

1. Update the controller to 1.1.0 and open its private HTTPS address over Tailscale.
2. On the controller, generate a fresh setup code:
   ```sh
   sudo python3 /usr/local/lib/power-control-api/api.py pair
   ```
3. Open **Settings → Account**. Choose a username, password of 15–128 characters, and client name. Enter the code within two minutes. Import saved devices when offered; otherwise the workspace starts empty.
4. On your other browser or iPhone, open the **same controller address** and sign in. Do not recreate or re-import the workspace. Choose the controller profile to open its map.

An empty workspace uses **Connect a controller** to select the configured controller target, then **Devices → +** to add its laptop. Signed-in access to the same origin needs no second code. Additional controller origins still require separate authorization; profile sync never copies their bearer credentials.

## Access and recovery

- **Settings → Account → Signed-in devices** shows account sessions and old pairings. Revoke a lost client there. It loses access immediately; active shells close on the gateway’s next access check. Sent commands and detached jobs are not undone.
- Account sessions expire after 30 days. Signing out revokes this client; other clients stay signed in. Existing pre-account pairings keep their access until explicitly revoked.
- If offline, sign-out can clear this client locally without confirming server revocation. Revoke it from another client once the controller returns.
- Forgot the password? Run this **on the controller**. Enter the new password privately when prompted:
  ```sh
  sudo python3 /usr/local/lib/power-control-api/api.py reset-owner-password
  ```
  This revokes account sessions and preserves the workspace. Legacy pairings remain authorized until separately revoked. There is no email recovery or public registration.

## Sync and installation limits

Changes from other active clients normally appear within 15 seconds. Saves require the controller online; conflicting device edits are rejected so you can refresh and review the draft. Appearance sync excludes OS notification permission, which must be granted on each phone or browser.

The owner account is local to this controller, with owner-level control over its enabled targets. It is not a public multiuser service or a global cloud identity. Keep Tailscale and HTTPS restrictions in place.

Accounts do **not** extend Apple signing. A free-signed iPhone app still expires after seven days; renew it or use Safari **Share → Add to Home Screen**. The standalone web app has dark translucent status-area metadata; ordinary Safari still has browser controls. Actual iPhone appearance needs a device check after updating/re-adding the Home Screen app.

[Install guide](quickstart.md) · [Laptop setup](laptop-terminal.md) · [Signing limits](release-acceptance.md#iphone-signing-and-renewal)
