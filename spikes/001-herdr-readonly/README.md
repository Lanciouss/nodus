# 001 — Isolated Herdr read-only projection

## Verdict: PARTIAL

The core transport, explicit status events, safe projection and disposable
runtime lifecycle are validated on **hc 0.1.18 / protocol generation 1**.
This is not the Nodus Agent Hub release and must not be installed as a service.
No Nodus frontend/backend runtime imports this directory.

Latest fresh audit: [2026-11-08 revalidation](../../docs/handoffs/NODUS_HERDR_REVALIDATION_20261108.md).
All 26 unit and 8 real-core tests passed again. **Do not run `hc schema` against
host/default state:** hc 0.1.18 autostarts core. The audit caught that side effect,
and the owner chose to leave the recovered shell running. Schema inspection must
remain in disposable isolation. Existing Nodus files/services/routes were preserved.

| Question | Given / when / then | Evidence |
|---|---|---|
| Can metadata be observed without exposing a terminal? | Given a private scratch core, when a fixed read-only request runs, then only opaque IDs, generic labels, lifecycle and reported states are printed. | `test_projection.py`; real `test_07` |
| Are statuses trustworthy? | Given a program that emits OSC 7501, when its state changes, then the matching status events arrive; a plain program remains Unknown. | real `test_01`, `test_02`, `test_07` |
| Does observing own execution? | Given a live terminal, when its framed observer disconnects or the core restarts, then the same program PID remains alive. | real `test_03` |
| Does native cooperation work? | Given a deterministic parent/child pair, when the child uses `hc send`, then the parent receives the report and waits with `hc wait --children all`. | real `test_04`; **not proof of AI cooperation** |
| Is failure isolated? | Given an absent core, when enabled CLI reads, then it returns offline without autostart; disabled CLI performs no application I/O. | real `test_08`; unit tests |

## Run unit checks

Python 3.13 was used; the code uses only the standard library. On Linux, set a
short writable scratch path for AF_UNIX fixtures. The configured Hermes
`TMPDIR` already points to its scratch directory.

```sh
cd spikes/001-herdr-readonly
python3 -W error::ResourceWarning -m unittest test_projection test_sandbox -v
```

Do **not** run unqualified unittest discovery here: `test_live.py` deliberately
refuses to run outside its isolated environment.

## Run the real-core proof

Prerequisites: reviewed Herdr Core 0.1.18 binary; bubblewrap; Linux with
unprivileged user namespaces; `/usr/bin/python3`; a non-root caller. The launcher
never downloads/install binaries, enables services, starts models, or changes
your real core. It uses a fresh private temporary directory for every run.

For the audited host (bubblewrap was unpacked from the Debian package in scratch,
not installed system-wide):

```sh
python3 run_sandbox.py \
  --bwrap /home/your-user/.hermes/cache/scratch/nodus-isolation/package/usr/bin/bwrap \
  --hc /home/your-user/.local/bin/herdr-core \
  --output "$TMPDIR/nodus-herdr-evidence-new.json"
```

Use a new output filename; the launcher refuses to overwrite evidence. On a
machine with reviewed binaries on PATH, supply their resolved paths instead.
The namespace UID/GID are the caller's, with capabilities dropped. Network,
PID and mount namespaces are separate; host home and configuration are absent.
Only scratch `/work` is writable; system binaries/libraries and these tests are
read-only. There is no host TCP listener, service account creation, systemd
unit, privilege escalation or access to the host's Docker socket.

Eight live tests currently exercise real inventory/events, framed observer
attach/disconnect, scratch-core restart, native fixture delegation, process
failure/stop, short resource sampling, actual safe CLI output, and absence with
no autostart. The launcher has a 120-second ceiling. Normal completion and
failure tear down the scratch namespace; the temporary state is removed.

The **test harness** intentionally creates/stops scratch programs and invokes
attach/get/send/wait. Those are test operations—not projection permissions.
Never run its commands against your default session. Raw fixture RPC objects
must stay inside tests; they are not browser response schemas.

## The prototype interface

```sh
python3 projection.py
# Exit 0, no stdout, no configuration/socket lookup, no worker.
```

An explicit enable plus private socket is required:

```sh
python3 projection.py --enabled --socket /absolute/private/test-core.sock
```

Use only an approved disposable test socket for this milestone. It refuses root
clients, wrong-owner peers, non-private socket parents, wrong protocol/version,
malformed/oversized responses and every non-allowlisted operation. It does not
invoke `hc`, start a core, bind a network port, or accept commands from browsers.
On failure it prints only `offline`, `unconfigured` or `incompatible` JSON.

The client permits exactly:

- `hello`: generation 1, plain mode;
- `terminal.list`: all terminals, empty label filter;
- `events.subscribe`: empty label filter on a dedicated connection.

No arbitrary parameters, `terminal.read`, files, sends, approvals, kills or exec.
Only one-shot inventory is exposed by the CLI. It performs two fixed requests.
The Python subscription primitive is for bounded tests, **not a durable worker**:
its five-second frame deadline is shorter than Herdr's fifteen-second heartbeat.
A production follower must handle idle timeouts appropriately without reconnect
storms; it is not implemented here.

```python
from projection import Projection, ReadOnlyClient

p = Projection()
with ReadOnlyClient(private_test_socket) as c:
    c.request("hello")
    initial = c.request("events.subscribe")
    p.snapshot(initial["seq"], initial["terminals"])
    p.consume(c.read_notification())  # bounded demonstration only
safe_metadata = p.view()
# On disconnect: p.offline(); reconnect MUST install a fresh snapshot.
```

Raw client replies remain untrusted and can contain argv/cwd/title fields.
Project immediately; never log, cache, or return those raw replies. The
projection discards them instead of trying to redact arbitrary secrets.
It retains at most 64 sessions and 32 safe events with explicit truncation flags.
Counts describe only retained sessions. Approved project/tool/host labels are
not configured, so labels are deliberately generic. Session IDs are salted,
opaque and ephemeral across projection instances.

Connection freshness and per-session observation age are distinct. Timestamps
are local monotonic seconds, not ISO wall timestamps. Offline is distinct from
stale; events are not a durable replay log. `terminal.list` has no sequence:
the CLI uses 0 as a one-shot baseline, never as a subscription resume cursor.

## What remains unverified

- Full real-agent cooperation. Later [authorized agent tests](../../docs/handoffs/NODUS_HERDR_AGENT_TEST_RESULTS.md)
  proved a Hermes/Astra response and deterministic parent relay; Codex failed for
  credits. Neither emitted native PSP status. This revalidation used no provider
  credentials or new inference. Further inference needs fresh bounded approval.
  Installed Codex rejects hc's documented `--no-daemon` flag; do not infer supported
  interactive ownership from the narrower one-shot response proof.
- Windows/Linux desktop client continuity over SSH, phone UI, deep links and
  host-reboot behavior. Core restart is not host reboot; saved layout is not
  automatic task resumption.
- A dedicated least-privilege deployment identity, owner-only Nodus auth,
  revocation, sanitized IPC, performance budgets and independent rollback.
- Production UI/routes, notification audience controls, stream resume protocol,
  approved catalog labels, long idle monitoring and resource ceilings.

Herdr remains the execution layer. Nodus must not become an alternate terminal
manager or generic orchestrator. See the [audit/runbook](../../docs/handoffs/NODUS_HERDR_PHASE0_1_AUDIT.md)
for deployment mismatches, auth/notification risks, baseline tests and safe next
steps. No deployment command is supplied because this milestone is offline.
