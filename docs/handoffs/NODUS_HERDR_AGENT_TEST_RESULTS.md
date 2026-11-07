# Authorized agent smoke tests — PARTIAL

Diagnostic harness implementation: local commit `4da037e`, independently reviewed.
This is not an approval or success claim for the full real-agent cooperation gate.

## Latest approved retry

The owner approved one further bounded CLI attempt per agent. Both ran:

- **Hermes/Astra passed:** exit 0 in 10.713 seconds, expected real response,
  verified Herdr child/parent relationship and parent receipt via `hc send`.
  A deterministic wrapper relayed the response; this is not proof that an AI
  independently chose and completed a delegation workflow.
- **Codex is credit-blocked:** exit 1 in 4.272 seconds. Its captured diagnostic
  explicitly says, "Your workspace is out of credits. Ask your workspace owner
  to refill in order to continue." It produced no answer. No credits were
  purchased, account switched, or additional retry attempted.
- Neither program emitted a native PSP state in these attempts. Display status
  as **Unknown / not reported**, not idle or working inferred from output.
- Live configuration/auth hashes matched after both attempts. Existing Nodus
  services retained PIDs 1182/1183 and both health endpoints returned apiVersion 1.
  Provider usage/cost was not reported. No UI changes were deployed.

Exact evidence: `evidence/herdr-agent-tests/approved-retry-1.json`.
Further inference requires fresh authorization; the latest retry allowance is used.

## Earlier attempts and diagnostic work (historical)

The owner approved one isolated Codex test and one isolated Hermes/Astra test,
with a 60-second ceiling per test and no changes to working sessions/settings.
Both credentialed CLI attempts ran. Neither produced the required model response
or delivered a response to the parent. **The real-agent cooperation gate is open.**

## Results actually observed

| Check | Codex | Hermes |
|---|---|---|
| Installed runtime | Codex CLI 0.154.0 | Hermes 0.23.0, Python 3.14.9 |
| Requested model | CLI default, not overridden or independently established | gpt-6-astra via AgentRouter |
| CLI elapsed time | 4.373 s | 55.008 s |
| CLI exit | 1 | -9, killed at timeout |
| Expected response | Not received | Not received |
| Native PSP states captured | None | None |
| Herdr child/parent relationship | Verified | Verified |
| Parent received model response | No | No |
| Successful proxy connections | 7 to chatgpt.com | None |
| Original config/auth file hashes | Unchanged | Unchanged |

The top-level sandbox exited 0 after recording each failed test. That is harness
completion, **not** agent success. The worker watchdog is 55 seconds; the monitor
also limits the scratch child. No production Herdr terminal was attached/read.

## Isolation and credential handling

The new experimental harness is in `spikes/002-agent-smoke/`:
`run_agents.py`, `inside.py`, `egress.py`, and their tests. It is not imported by
Nodus, not installed as a service, and not release-ready.

- Separate user/PID/mount/network namespaces; capabilities dropped; non-root UID.
- Existing executable, source and dependency paths are mounted read-only.
  The host profile/configuration, original provider credential paths, Docker
  socket and Nodus data are not mounted. Loopback Nodus API access was refused.
- Only the selected credential is admitted through anonymous memfd mounts.
  CLI credential/state/output paths are private tmpfs, discarded on teardown.
  The Codex refresh token is removed from the disposable auth representation;
  auth.openai.com is denied, preventing a refresh from rotating live credentials.
- HTTPS CONNECT is limited to agentrouter.org, chatgpt.com and api.openai.com,
  port 443, validated public IPs, eight concurrent connections, bounded headers/buffers and
  a 75-second tunnel deadline. TLS stays end-to-end. Host side is AF_UNIX only;
  its TCP-to-Unix bridge is inside the private network namespace.
- Codex PSP and system-proxy support were enabled for this invocation only.
  The unsupported `--no-daemon` flag was not used. No global feature setting changed.
- The original `.hermes/config.yaml`, `.hermes/.env`, `.codex/config.toml` and
  `.codex/auth.json` hashes matched after both attempts.

The proposed response transport is explicitly a deterministic wrapper forwarding
an actual CLI response with `hc send`, not an AI-generated delegation decision.
Since neither response arrived, even that narrower cooperation test did not pass.

## Offline diagnosis and limitations

### Hermes

A credential-free reproduction, with all proxy egress denied, identified the
initial hang: the first-run guard asked `Run setup now? [Y/n]` on the inherited
Herdr TTY. The scratch setup had a named provider stanza but had not set
`model.provider`; CLI `--provider` alone did not satisfy that startup guard.
This was a **test harness setup error**, not evidence of an AgentRouter outage.

The temporary setup now uses `hermes config set` for both the named provider and
model/provider selection; Hermes stdin is closed to prevent unattended setup
prompts. An offline rerun passed this guard, then explicitly rejected the
unsupported `no_tools` toolset. The harness now selects the installed `terminal`
toolset while instructing the smoke task not to call tools. No working profile
was altered.

A third credential-free, egress-denied run reached the gateway conversation pump
and timed out at its deliberately shorter 20-second diagnostic limit. That is
not a successful inference or proof that the revised online launch will work.
No further credentialed Hermes call was made after the original 55-second attempt.

### Codex

The test CLI returned 1 without a final response. Its raw PTY diagnostic was not
retained outside the disposable environment, so the precise error is unknown.
Do not claim an authentication failure, Cloudflare block or model incompatibility
from this result alone.

A separate, bounded **read-only model-catalog GET**, with the existing access token,
returned HTTP 200 and application/json from
`https://chatgpt.com/backend-api/codex/models?client_version=0.154.0`.
This was not an inference request, did not refresh credentials and did not change
the live model cache. It shows catalog access was possible; it does not explain
or resolve the failed CLI attempt. No second Codex inference session was launched.

## Other checks

- 15 egress, 5 launcher, 7 output-limit and 5 publication tests passed, with ResourceWarnings as
  errors. These are offline policy/transport tests, not model-success evidence.
- Credential-free namespace preflight started both installed CLIs successfully.
  HEAD requests traversed the constrained TLS proxy: agentrouter.org returned
  200; chatgpt.com's root returned 403. Those responses are distinct from the
  authenticated catalog GET above.
- Existing `power-control-api.service` and `power-control-terminal.service`
  remained active with PIDs 1182/1183; both health endpoints returned apiVersion 1.
- The original `main` checkout remained clean. No existing runtime source,
  routes, services, provider settings or active agent sessions were changed.

See `evidence/herdr-agent-tests/results.json` for the compact result record.
Earlier baseline/regression evidence remains in `evidence/herdr-phase0-1/`.
The owner approved fixes and remaining review after the earlier approval gates.
Both findings from `evidence/herdr-agent-tests/review-first-pass.json` are now
addressed: complete diagnostics are redacted before slicing; subprocess capture
and file reads/storage have enforced byte limits. Incomplete captures are
omitted to avoid exporting credential fragments. Seven regression tests pass,
including the original fake-secret failure, overflow and process cleanup.
Complete independent review cleared those two fixes but identified a result
publication race. Worker results now use a closed temporary sibling followed
by atomic replacement. Five tests cover concurrent readers, replacement,
failure cleanup and worker integration; all 32 harness tests pass both from
the spike directory and by root-level discovery. Focused independent re-review
passed with no blockers; see `evidence/herdr-agent-tests/review-final.json`.
The first audit/prototype commits remain unchanged. The diagnostic harness
remains experimental and is not a production integration.

## Approved diagnostic follow-up

A tool approval for additional diagnostic harness edits initially timed out.
Those edits did not execute until the owner subsequently approved edits. The
new approval covered diagnostics, not another credentialed inference attempt.

- Codex's own `debug models` succeeded inside the same restricted sandbox: exit
  0, JSON catalog, one connection to chatgpt.com. This extends the earlier curl
  check to the actual CLI transport, but still does not test inference.
- Offline Hermes now captures bounded gateway logs. They show the configured
  AgentRouter/gpt-6-astra request path reached, followed by ProxyError from the
  deliberate deny-all proxy. Ten connection attempts, zero forwarded. The
  scratch setup guard is resolved; the later offline timeout is not unexplained.
- Offline Codex captured 3,538 characters from its own scratch terminal before
  teardown, including expected HTTP CONNECT 403 diagnostics. Thirty-seven
  connection attempts, zero forwarded. This validates diagnostic retention,
  not the cause of the original credentialed CLI failure.
- Both offline CLIs hit their 20-second watchdog; original configuration/auth
  hashes remained unchanged. No additional remote inference was performed.

Exact metadata is in `evidence/herdr-agent-tests/post-approval-diagnostics.json`.
The harness README documents reproducible offline commands and limitations.
It has no cgroup RAM/CPU quota; watchdogs and nice are not hard resource limits.

After the bounds fixes, both credential-free offline probes were rerun with
deny-all egress. Hermes stopped at 20.034 seconds and Codex at 20.032 seconds;
both still show zero forwarded connections and unchanged original config/auth.
The namespace reported an 8,388,608-byte inherited per-file limit. Capture and
result-file truncation flags were false; two Hermes gateway-log tails were
explicitly marked truncated. These checks validate the revised diagnostics,
not inference. See `evidence/herdr-agent-tests/bounds-verification.json`.

Still required: authorization for another bounded credentialed smoke attempt,
successful responses, native status evidence where supported, and parent
receipt. Do not move to production Agent Hub integration or mark the Phase 1
real-agent gate passed yet.
