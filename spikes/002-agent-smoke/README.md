# 002 — Bounded agent smoke diagnostics

**Experimental, not deployed. Real-agent cooperation has NOT passed.**
This directory is a disposable test harness, not an adapter, service or agent
orchestrator. It has no imports from Nodus runtime code. The optional read-only
projection remains in `../001-herdr-readonly/`.

## Verified results

- Latest authorized retry: **Hermes/Astra returned the expected response and its
  parent received the deterministic `hc send` relay**. Codex explicitly failed
  with a workspace-out-of-credits error. Neither reported native PSP status.
  See `approved-retry-1.json` in the evidence directory below. Full AI cooperation
  remains unproved; the Nodus UI has not been changed or deployed.

- The initially authorized Codex CLI attempt exited 1; Hermes hit its 55-second
  watchdog. Neither returned a model response or reported a native PSP status.
- Codex's own `debug models` command subsequently succeeded through the sandbox
  proxy: exit 0, JSON catalog, one connection to chatgpt.com. This is a read-only
  metadata operation, **not** inference success.
- Offline Hermes diagnostics now pass temporary configuration/startup and reach
  the configured AgentRouter/gpt-6-astra request path. Denied proxy requests
  appear explicitly in its logs. Ten local connection attempts, zero forwarded.
- Offline Codex diagnostics capture its own scratch terminal's failure text
  before teardown. The capture showed CONNECT 403 from deliberate offline
  denial: 37 local connection attempts, zero forwarded. This does not establish
  why the earlier credentialed Codex attempt exited 1.
- Thirty-two offline unit tests passed, including the redaction-cutoff,
  output/storage bounds, child-cleanup and atomic-publication regressions.
  Existing config/auth hashes were unchanged
  after the executed probes. See `docs/handoffs/NODUS_HERDR_AGENT_TEST_RESULTS.md`
  and `docs/handoffs/evidence/herdr-agent-tests/` from repository root.

## Commands

From this directory, with the repository owner's Linux scratch environment:

```sh
python3 -W error::ResourceWarning -m unittest test_egress test_launcher test_output_limits test_publication -v
python3 run_agents.py offline-hermes --output "$TMPDIR/hermes-offline-new.json"
python3 run_agents.py offline-codex --output "$TMPDIR/codex-offline-new.json"
```

Offline modes supply no provider credentials and deny every outbound destination.
They intentionally cannot pass the response test. The Hermes dummy key is not a
credential. A watchdog terminates each CLI at 20 seconds; namespace destruction
also removes scratch gateways/children. Evidence filenames must be new.

`preflight` runs CLI startup/help and TLS HEAD checks, without credentials.
`codex-catalog` reads the selected account's model catalog without inference.
It requires explicit owner approval and `--approved-agent-tests`, as do the
**potentially billed** `codex` and `hermes` modes. The flag is an operator
acknowledgment, not a substitute for asking the owner. The latest one-attempt-per-
agent retry allowance has been used: **additional credentialed inference needs
fresh owner approval**. A Codex retry also needs its workspace-credit blocker resolved.

## Isolation and limitations

`run_agents.py` discovers the installed Hermes interpreter/dependencies and
uses the already reviewed hc/Codex executables. Its bubblewrap path is specific
to this audited host; it does not install anything or change live profiles.
Linux unprivileged namespaces and a non-root caller are required.

The host-side endpoint is a private Unix socket. Only an isolated network
namespace has the TCP bridge. TLS CONNECT allows exactly three provider hosts,
public resolved IPs and port 443, with eight **concurrent** tunnels and bounded
request/relay deadlines. No wildcard domains, plaintext HTTP or auth refresh
endpoint are allowed. It cannot inspect TLS HTTP methods; the fixed catalog
subcommand, not the proxy, determines that the metadata probe is read-only.

Credentials, output, agent state, Herdr history and gateway logs live in private
namespace tmpfs. Selected credentials enter through anonymous memfd mounts;
live auth/config files are not mounted and their hashes are checked afterward.
Only bounded, redacted failure diagnostics and result metadata leave the
sandbox. Codex failure capture uses `hc read` against the newly created scratch
child only; it is **never** used to infer status or as a Nodus browser endpoint.
Hermes detailed log capture runs only in credential-free offline mode.

The output helper enforces a combined stdout/stderr limit of 65,536 bytes
(262,144 for the catalog). It kills and reaps newly owned capture process groups
on timeout/overflow; incomplete captures are omitted, not exported as potential
credential fragments. Complete diagnostics are redacted before display slicing.
Worker/sandbox JSON reads are capped at 262,144 bytes. Offline log tails retain
at most 3,000 bytes each, with explicit truncation flags. Only inside the scratch
namespace, inherited `RLIMIT_FSIZE` limits each regular file to 8,388,608 bytes.
This is a per-file ceiling, not an aggregate disk or memory quota.
Worker results are published by closing a unique sibling temporary file and
atomically replacing the target, so polling readers never see partial JSON.

Limits: the proxy bounds concurrent connections, not cumulative retry count.
There is no cgroup RAM/CPU quota; `nice` plus watchdogs are not hard resource
isolation. Do not use this harness for arbitrary agent tasks or hostile code.
Provider billing/token counts were not obtained; no cost claim is made.
Native PSP remains unknown, not idle. A deterministic wrapper forwarding an
actual response with `hc send` would still not prove agent-chosen delegation.

Rollback: stop the disposable test; remove this directory and its evidence.
No service, production route, active terminal, or Nodus runtime import needs
reverting. This harness must not be installed or enabled in production.
