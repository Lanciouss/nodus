# Agent Hub wire contract

This is backend development material, not an enabled feature or an approved UI.
The authoritative behavior is in `backend/agent_hub.py` and the owner-only routes
in `backend/api.py`. See [the HTTP contract](../agent-hub-api.md) for freshness,
authorization, bounds, cursor resets and error semantics.

- `agent-hub-v1.schema.json`: JSON Schema 2020-12 for overview, activity and errors.
- `agent-hub-v1.openapi.json`: OpenAPI 3.1, two authenticated GETs only.
- `agent-hub-v1.fixtures.json`: frozen-time, synthetic output from the real
  collector projection and snapshot reader; not captured user data.
- `generate_agent_hub_contract.py`: deterministic generation with no socket,
  network, browser, provider, subprocess or production-state access.

Generate or check with an existing compatible Python:

```sh
PYTHONDONTWRITEBYTECODE=1 python3 docs/api/generate_agent_hub_contract.py
PYTHONDONTWRITEBYTECODE=1 python3 docs/api/generate_agent_hub_contract.py --check
```

Contract tests in `backend/test_agent_hub_contract.py` use `jsonschema` for actual
Draft 2020-12 validation. It was already installed in the verification interpreter;
no package was installed for this work. The existing release CI does not yet
declare this test dependency. Approve/pin that development tooling separately
before claiming clean CI parity or merging this WIP. Runtime needs no jsonschema.

The schema rejects unknown DTO properties and fixes all mutation capabilities to
false. Additional runtime constraints (matching derived counts, unique IDs,
monotonic event cursors, time freshness and query-field pairing) remain enforced
in Python; a schema pass is not authorization or proof of freshness. JSON Schema
uses mathematical integer semantics, while Python also rejects boolean/numeric
type confusion on snapshot input.

Fixture cases cover disabled, unconfigured, incompatible, offline, offline-stale,
stale, online-empty, every reported status, bounded/truncated inventory/activity,
changed generation, future/old cursor reset, caught-up cursor and activity delta.
They deliberately have no agent name, project, terminal title, cwd, command,
provider information, raw text, credentials or socket paths in their wire DTOs.

Future UI work must follow [the UI-agent handoff](../handoffs/AGENT_HUB_UI_CONTRACT.md)
and obtain approval for an additive proposal after inspecting the populated app.
