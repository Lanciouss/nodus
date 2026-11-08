# Optional Agent Hub: stage, inspect, activate and recover

This is an **existing-controller extension**, not a fresh-server installer.
The feature is read-only and OFF without its explicit API/worker configuration.
The ordinary device dashboard does not require Herdr, model keys or this module.

The staging tool never starts the API, gateway, Herdr or agents, never creates an
execution account, and never changes Tailscale, web assets or power schedules.
Actual activation/provisioning requires the owner's approved maintenance window.
Tests below use disposable fixtures; they do not establish production acceptance.

## Build a reviewable candidate

From the reviewed checkout, using existing Python:

```sh
python3 -B scripts/package-agent-hub.py --output /private/new/agent-hub-bundle --version agent-hub-v1a-rc1
```

Choose a NEW directory under a private owner-controlled parent, not public `/tmp`.
The command prints the manifest SHA-256. Independently verify the reviewed source
revision and that hash before using the package with sudo. A checksum is integrity
evidence, not a signature or deployment permission.

The bundle has `manifest.json`, standalone `install.py`, the root-side controller
API/reader pair, three non-root worker modules and an optional unit template. No
web build, configs, owner state, credentials or Herdr binary/session data enters
the package. The installer validates the exact file list, hashes, bounded sizes,
safe version, source types/permissions and installed API baseline before writes.

The sole supported original API is SHA-256
`3d03aadb98258d2ee623a2061f1102d698c819bbbe578a5e91ee93dd27a78041`.
Unknown/newer installed code is refused. Review and explicitly support a new
baseline rather than disabling this guard.

## Plan and check — no activation

Run the package's tool, substituting the independently verified hash:

```sh
python3 -I -B /private/new/agent-hub-bundle/install.py plan --bundle /private/new/agent-hub-bundle --manifest-sha256 VERIFIED_HASH
```

`VERIFIED_HASH` is a placeholder, not a runnable hash. Plan/check have no mutation
or service commands. Checking a previous root-private installation journal may
require local sudo just to read it. No password or token is entered in the tool.
Do not paste sudo credentials into chat or source files.

## Staging and activation are separate

Before an approved real `install --apply`, both `power-control-api.service` and
`nodus-agent-hub-worker.service` must already be inactive. The tool only checks
that condition; it never stops them to make an install pass. It refuses an active,
unknown or missing original controller. The gateway may stay running and report
the temporary API outage. Choose a maintenance window: client requests can fail
while the API is intentionally stopped.

Only after that separate approval:

```sh
sudo python3 -I -B /private/new/agent-hub-bundle/install.py install --bundle /private/new/agent-hub-bundle --manifest-sha256 VERIFIED_HASH --apply
```

This stages files, not a running integration:

- Root controller directory gets only `api.py` and `agent_hub.py`. No core client
  or worker is imported into the root API.
- Worker code goes to `/opt/nodus-agent-hub/<version>/`. The installed unit uses
  that exact versioned path. `/opt/nodus-agent-hub/current` is a regular text
  selector for audit/repair, **not** an executable symlink.
- Original API source and staging journal are retained under root-0700
  `/var/lib/nodus-agent-hub-install/`, with 0600 backup/state files. They contain
  code/integrity metadata only. No account/config/profile backup is performed.
- The unit has no boot-enable section and is not loaded/started by the installer.
  No API environment setting is added. Existing web selection stays unchanged.

Repeating an intact install is a no-op. A journal records `installing` before
replacement, `staged` after success and `rolled-back` after restoration. Complete
worker code and the original backup precede atomic API replacement. A handled
write failure attempts to restore the baseline before reporting failure. A killed
process/power loss leaves the journal for explicit repair or rollback. This is not
a cross-filesystem transaction; real host power-loss recovery is unverified.

### Dedicated execution identity and configuration

Provision only with separate owner approval. Herdr and the collector must run
under the same independently audited non-root identity (`nodus-agent` in the unit),
without supplementary sudo/docker/controller access, direct sudoers or broad ACL
grants. **Do not aim the worker at the existing privileged operator's core**,
weaken identity checks, loosen its socket permissions or copy its provider keys.
Herdr's socket confers shell authority; it is not a per-client read-only boundary.

Use a reviewed root-owned Herdr binary and a separately configured private core.
This installer does not provision or migrate it. Keep its socket parent 0700.
Never run host `hc schema` as harmless introspection: 0.1.18 can autostart core.
The recovered default owner core was explicitly retained; leave it alone.

For exact worker/API JSON and trust boundaries, read the
[historical setup specification](handoffs/history/backend-draft/AGENT_HUB_BACKEND_IMPLEMENTATION.md#future-operator-setup--approval-required-not-executed).
Use the actual dedicated account UID, not a hardcoded example number. Worker
config must be owner-0600 under owner-0700 state; API config is root-0600 under
root-0700 `/etc/nodus-agent-hub/`, loaded only if the reviewed API service gets
`NODUS_AGENT_HUB_CONFIG`. Configs must use the exact enabled/disabled schemas.

The non-executing worker `--check` validates paths/identity but does not establish
core connectivity or compatibility. Service loading, start, API restart and live
owner/legacy authorization checks are distinct approved operations. Keep the
existing Tailscale route; there is no new listener, public port or Funnel.

## Disable, repair, rollback and removal

Use the same pinned bundle. `check` reports absent/installing/staged/damaged/
rolled-back. It does not infer a healthy running service from installed files.

- `disable --apply` stops **only** the exact optional worker unit, under the
  lifecycle lock. It does not stop Herdr/agents or alter config. The API can still
  report offline metadata because its optional setting remains cached. Removing
  that API setting requires a separately approved API restart.
- `repair --apply` replays the verified staged payload for missing/interrupted
  files while API/worker are inactive. Unknown edits, symlinks, hardlinks, unsafe
  permissions, changed journal or original backup are refused for manual review.
  It does not overwrite an unrelated operator's changed API or worker source.
- `rollback --apply` restores the exact original API and removes only hash-matching
  files owned by this candidate, while API/worker are inactive. The original source
  and journal remain as recovery evidence. Unknown changed files stop restoration
  before any planned overwrite.
- `uninstall --apply` uses the same bounded restoration/removal path. Private
  worker config, Herdr state, projects, accounts and all original Nodus settings
  are retained. Empty version directories may remain; no recursive deletion is
  performed. There is no automatic daemon-reload/API restart.

Each applied lifecycle operation uses an exclusive protected file lock. Concurrent
install/repair/rollback/disable is refused. Default action is plan; omitting
`--apply` never performs the action named on the command line.

After approved rollback/removal, the operator must reload the changed unit
selection and start the separately approved original API. Do not restore Nodus
account state or Herdr profiles: this module never changes them. If restoration
itself fails (disk failure/foreign edits), retain the backup and journal, keep the
API stopped and review the fixed paths before retrying. Do not claim rollback
healthy from a partial file restore.

## Verification and current limits

Fixture tests cover plan/check, repeatable install, repair and interrupted journal,
atomic write failure, rollback/remove/reinstall, private sentinels, tampering,
size bounds, foreign API, directory/file symlinks, hardlinks and operation locks.
Mocked service guards prove that no automatic stop/start/restart of the API,
gateway, power bridge or Herdr is available. Only optional-worker stop exists.

The actual real-core component proof uses fresh network-isolated scratch state;
it does not pass the dedicated production identity/service gate. Production
install/rollback, service resource ceilings, prolonged monitoring, Windows/phone,
approved UI and external notification delivery remain separate acceptance tests.
Follow [CURRENT_CONTEXT](handoffs/CURRENT_CONTEXT.md) for the latest evidence.
