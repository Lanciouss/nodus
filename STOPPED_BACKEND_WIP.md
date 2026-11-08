# STOPPED — backend work-in-progress checkpoint

> Historical stop record. The owner renewed backend work on 2026-11-08.
> Follow [the current continuation](docs/handoffs/CONTINUATION_2026-11-08_CODEX.md)
> for the resumed scope and fresh evidence. This checkpoint is still not a release.

**Owner requested push/save and stop on 2026-11-08. Do not resume automatically.**

This branch is an archival checkpoint, **not a finished backend, release candidate,
or permission to merge/deploy**. No UI implementation belongs in this work.

## Where work stopped

- Inherited reviewed audit/spike history and fresh revalidation through `d7b4967`.
- Copied the existing backend candidate without changing its original worktree.
  Parent reran **143 backend tests in 45.438s: OK**, before the newly interrupted
  installer/contract files were added. That result does **not** cover this entire
  checkpoint. Final independent backend review was stopped, not accepted.
- Added an isolated backend acceptance launcher and three offline launcher tests:
  RED showed the runner missing; GREEN was **3 passed**. Its `probe.py` was not yet
  written, so the new end-to-end command is **incomplete and must not be reported
  as working**. Prior core/component evidence remains historical.
- Stopped lifecycle/package and contract/development-harness workers. Their latest
  partial files are included for recovery. They may contain stubs, missing imports,
  missing schemas/fixtures, and failing tests. No completion or production-safety
  claim is made for these files.
- Preserved the original candidate's handoff/review/evidence under
  `docs/handoffs/history/backend-draft/`. These are historical snapshots; their
  old pending/verified statements do not certify this branch.

## Partial new artifacts

- `backend/agent_hub_install.py`, `backend/test_agent_hub_install.py`
- `scripts/package-agent-hub.py`, `tests/test_agent_hub_package.py`
- `backend/agent_hub_dev.py`, `backend/test_agent_hub_contract.py`
- `tests/herdr_backend/run.py`, `tests/test_herdr_backend_runner.py`

The requested machine-readable schema, UI-agent handoff, fully verified lifecycle
and new integrated real-core acceptance were not completed before the stop.
Do not let a packaging command or a passing subset substitute for those gates.

## Safety and retained state

No backend deployment, production restart, provider inference, power operation,
Tailscale write, or UI edit was performed in this backend phase. Original main,
backend draft and rejected UI draft were preserved. The earlier `hc schema`
autostart incident is documented in `NODUS_HERDR_REVALIDATION_20261108.md`.
The owner chose to leave that default Herdr core and recovered shell running;
**do not stop those as cleanup**. All task workers received stop requests and no
child-worktree test processes were present at capture.

## GitHub push blocker

At capture, HTTPS Git credentials were absent and GitHub rejected the existing
normal SSH key (`Permission denied (publickey)`). GitHub host keys were obtained
from the official HTTPS `/meta` endpoint and used in a scratch known-hosts file;
no host-key verification was disabled or permanent SSH config changed.

The push cannot be completed without GitHub authorization. Do not put a token or
password into this repository or chat. This local branch and its Git bundle preserve
the work independently of the remote. No merge or deployment was attempted.

## Resume only on a new request

1. Read this file, `AGENTS.md`, `NODUS_AGENT_CONTEXT.md`, and the master handover.
2. Inspect every worktree/branch and current runtime before writing; preserve
   unrelated changes. `hc schema` must run only inside disposable isolation.
3. Treat interrupted artifacts as unreviewed. Complete tests via TDD, run full
   regressions and independent security review, and preserve exact results.
4. Finish the backend contract and UI-agent handoff without implementing UI.
5. Seek separate approval for production deployment, new credentialed inference,
   service identity provisioning, or session-control actions.
