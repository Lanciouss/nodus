# Conversation connector investigation, 2026-11-09

Source/UI work only. No provider request, credential access, installed package
upgrade, gateway activation or modification of the working Hermes profile.

## Owner intent and actual status

The owner requested an AI Questions view with replies/images, restricted
auto-confirm, and prompt scheduling. They selected allowlisted low-risk requests
only, always review commands/file changes/external actions, and review scheduled
prompts before submission. Later clarification names Herdr and Claude in addition
to Hermes and Codex. Nodus is the unified workspace; Herdr is one main integration,
not the source of truth. Activity detection is separate from per-tool/device
permission to record messages/images. The latest contract is
[Unified AI workspace](UNIFIED_AI_WORKSPACE_2026-11-09.md).

The reviewed Herdr metadata adapter cannot answer these requests. Its capabilities
remain all false, with no conversation/session mapping, request identity, image
transport, model usage/reset timestamps, or execution endpoints. Current Nodus
Questions UI explains the gap. Local review reminders are not the requested
durable, usage-aware notification/scheduler integration.

## Verified sources

- [Official Hermes API server documentation](https://hermes-agent.nousresearch.com/docs/user-guide/features/api-server)
  describes feature discovery, run status/events, identity-bound clarification
  and approval replies, structured image input and session history. Its current
  canonical control protocol uses a request ID plus execution generation; a stale
  request must not be converted into a new inference turn.
- [Official plugin documentation](https://github.com/NousResearch/hermes-agent/blob/main/website/docs/user-guide/features/plugins.md)
  describes approval transport plugins as human decision transport, not policy.
- Installed source `/opt/hermes-agent/pyproject.toml` declares `0.21.0`. This
  installation has no `.git` metadata, so no exact upstream commit was verified.
  Do not silently call it identical to current upstream documentation.
- Installed `gateway/platforms/api_server.py` contains bearer auth, capabilities,
  runs/approvals, session resources and structured image normalization. Read-only
  searches found no `/v1/runs/{run_id}/clarify` route or canonical clarification
  handler in that version's API/runner/stream-event modules.
- Installed `tools/clarify_gateway.py` has structured internal question identity
  and blocking callbacks. `hermes_cli/approval_transport.py` binds decisions to a
  host-created request ID/digest and validates scope/timeouts. These are source
  observations, not a tested Nodus integration or public endpoint promise.

No stable provider reset-time contract was established. Do not infer a reset by
scraping assistant output or repeatedly retry inference until it succeeds.

## Safe next implementation boundary

1. For each independent integration, inspect/pin the actual supported gateway version
   and detect advertised runtime capabilities using a synthetic/fake upstream
   first. Upgrading installed Hermes is a separately approved software change.
2. Establish explicit mapping of one Nodus owner/controller/device to one agent
   host and exact gateway session/run identity. Herdr terminal IDs, API controller
   IDs, local profile IDs and gateway run IDs are different namespaces.
3. Preserve current Herdr-hosted CLI processes. An API-server-created AIAgent is
   not automatically the same running CLI agent. Do not create a second agent or
   submit a new prompt while claiming to answer an existing waiting question.
4. Put a narrow adapter behind Nodus owner authorization. Gateway credentials stay
   in protected server config, never in browser storage or source. No generic
   HTTP/socket proxy, arbitrary provider URL, terminal scraping or admin routes.
5. Read question metadata only for the mapped run; display scope/expiry/choices.
   Reply to exact current request+generation, reauthorize after I/O and fail closed
   on expiry, rebind, conflicting answers or unsupported capability. Do not expose
   permanent/session-wide approvals when the owner chose single-request review.
6. Treat images as private attachments: bounded MIME/signature/size/dimensions,
   no arbitrary URL fetching or filesystem reads, scoped expiring identifiers,
   limited retention and explicit destination before sending. Remote image URLs
   accepted by an upstream API do not justify unrestricted Nodus server fetching.
7. Durable scheduled review notifications require a bounded server queue and
   existing authenticated alert transport. Capture a review intent, not automatic
   inference authorization. Usage-based reminders require a trusted reset signal;
   otherwise ask for a time or display Unknown. Retain cancellation/idempotency,
   account revocation and host restart semantics in tests.
8. Only after isolated implementation/review and a concrete candidate should any
   dedicated production identity, gateway installation or live provider smoke
   be requested. No real inference has been authorized by this investigation.

Do not reintroduce the dropped ChatGPT streaming plan, change provider credentials,
enable broad approvals, or certify the full conversation feature from fixtures.
