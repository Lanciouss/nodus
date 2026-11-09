# AI connection compatibility and recording-consent API

Backend source contract; not deployed and not a working conversation connector.
All routes require a current origin-bound owner session. Legacy device pairing
is insufficient. Targets cannot contain a query/fragment or encoded route aliases.
Connection identifiers and gateway configuration come from the server, never a
browser-supplied URL, filesystem path or profile lookup.

## Routes

- `GET /v1/ai-connections`: inventory only; never performs a gateway check.
- `POST /v1/ai-connections/{id}/check`, body `{}`: explicit compatibility probe.
- `POST /v1/ai-connections/{id}/consent`: compare-and-set future-only permission.

The default inventory is `{schemaVersion: 1, controllerId, enabled: false,
connections: []}`. With an independently provisioned server registry, each row
contains `id`, `installationId`, `controllerId`, `deviceId`, `tool`, `connection`,
`capabilities`, `consent`, and `captureActive`.

Consent body:

```json
{
  "expectedRevision": 0,
  "installationId": "the-observed-installation-id",
  "messages": false,
  "images": false,
  "scope": "future-only"
}
```

Use the current observed revision, not a fixed zero. Every accepted change,
including OFF, advances it. The first observation pins OFF/revision zero durably.
Owner recovery, installation changes or device revisions invalidate old consent.
A fingerprint also binds the complete device and monotonic workspace revision:
ANY workspace edit, including appearance, conservatively invalidates consent.
Deleting/recreating an identical device ID/revision cannot restore old grants,
even if no inventory read observes its absence. Legacy entries without this
fingerprint become OFF at a newer revision. Refresh and obtain renewed consent;
never silently resubmit an old ON draft with the newer revision. Bounded
tombstones prevent stale revisions from becoming reusable. Stale unrelated
device registrations are omitted so they cannot prevent another device's revoke.
Consent response changes are staged and committed together: rejected requests
and failed projections write nothing; failed saves restore previous memory.

Only Hermes compatibility is implemented. The probe allows one fixed
`runtime.describe` JSON-RPC request against a literal loopback `/api/ws` endpoint.
It checks the WebSocket protocol, instance/profile identity, canonical readiness
and the exact advertised `session-transcript-v1` capability. Redirects, proxies,
unexpected frames, oversized replies and incompatible identities fail closed.
No session discovery, transcript, reply, attachment or approval RPC is sent.

The registry caps connections at 16 and caches projected metadata for 30 seconds.
Checks run outside the controller state lock. The 2.25-second caller deadline
covers ticket lookup and probing; the network probe has its own 2-second limit.
Only one check can run per registry. A timed-out worker retains that slot until
it exits, preventing retries from accumulating threads. Late results cannot
publish permissions, and a lookup that finishes after cancellation does not start
a gateway call. A production ticket provider must still be a bounded cached
getter. Tickets and raw provider errors never appear in returned metadata.

Owner authority and registry identity are rechecked after the probe, before any
response is published. Capability expiry is HTTP 409, not an authentication
failure; the same owner can recheck and retry. Authentication/owner failures use
401/403, unknown targets 404, conflicting revisions/rebinds 409, concurrent checks
429, and unavailable consent persistence 503. Persistence failure restores the
previous in-memory consent as well as preserving the previous atomic state file.

## Explicitly unavailable

`images`, `reply`, `approve`, and `captureActive` remain false. A messages
capability or saved future permission does **not** mean capture has started.
No transcripts or images are stored. There is no automatic discovery, arbitrary
runtime proxy, provider execution, notification delivery or automatic approval.

`ConnectionService` is a server-injection boundary, not a production provisioning
mechanism. The installed controller has not been wired to a Hermes gateway.
Do not provide its privileged process with a live user's profile or broad runtime
credentials. Authorized least-privilege provisioning and a supported runtime are
separate gates. The inspected Hermes source lacked the documented transcript
method; fixture compatibility tests are not a live-runtime acceptance test.

Detailed progress: [backend-only handoff](handoffs/BACKEND_FOCUS_2026-11-09.md).
