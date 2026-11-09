import type { OwnerSession } from './owner-session';
import type { Configuration, Device } from '../domain/devices';

export type AiConnection = {
  id: string; installationId: string; controllerId: string; deviceId: string; tool: 'hermes';
  connection: 'unchecked' | 'available' | 'unsupported' | 'offline' | 'incompatible' | 'stale';
  capabilities: { messages: boolean; images: false; reply: false; approve: false };
  consent: { revision: number; messages: boolean; images: boolean; scope: 'future-only' };
  captureActive: false;
};
export type Connections = { schemaVersion: 1; controllerId: string; enabled: boolean; connections: AiConnection[] };
export type ConsentChange = { expectedRevision: number; installationId: string; messages: boolean; images: boolean; scope: 'future-only' };
export type ReviewCreate = { id: string; deviceId: string; deviceRevision: number; workspaceRevision: number; dueAt: number; prompt: string };
export type ReviewRecord = Omit<ReviewCreate, 'prompt'> & { prompt?: string; state: 'scheduled' | 'due' | 'invalidated' | 'canceled' | 'acknowledged' };
export type Reviews = { schemaVersion: 1; controllerId: string; records: ReviewRecord[] };
const identifier = /^[A-Za-z0-9_-]{1,100}$/;
const integer = (v: unknown, min = 0): v is number => Number.isSafeInteger(v) && (v as number) >= min;
const id = (v: unknown): v is string => typeof v === 'string' && identifier.test(v);
function valid(condition: unknown): asserts condition { if (!condition) throw new Error('The controller returned unreadable AI data. Update it and retry.'); }
function object(value: unknown): Record<string, unknown> { valid(value && typeof value === 'object' && !Array.isArray(value)); return value as Record<string, unknown>; }
function envelope(value: unknown, controllerId: string) {
  const row = object(value); valid(row.schemaVersion === 1 && row.controllerId === controllerId); return row;
}
export function parseConnections(value: unknown, controllerId: string): Connections {
  const row = envelope(value, controllerId);
  valid(typeof row.enabled === 'boolean' && Array.isArray(row.connections) && row.connections.length <= 16 && (row.enabled || !row.connections.length));
  const connections = row.connections.map(raw => {
    const c = object(raw), caps = object(c.capabilities), consent = object(c.consent);
    valid(id(c.id) && id(c.installationId) && c.controllerId === controllerId && id(c.deviceId) && c.tool === 'hermes'
      && ['unchecked', 'available', 'unsupported', 'offline', 'incompatible', 'stale'].includes(c.connection as string)
      && typeof caps.messages === 'boolean' && caps.images === false && caps.reply === false && caps.approve === false
      && integer(consent.revision) && typeof consent.messages === 'boolean' && typeof consent.images === 'boolean'
      && (!consent.images || consent.messages) && consent.scope === 'future-only' && c.captureActive === false);
    return { id: c.id, installationId: c.installationId, controllerId, deviceId: c.deviceId, tool: 'hermes', connection: c.connection,
      capabilities: { messages: caps.messages, images: false, reply: false, approve: false },
      consent: { revision: consent.revision, messages: consent.messages, images: consent.images, scope: 'future-only' }, captureActive: false } as AiConnection;
  });
  valid(new Set(connections.map(c => c.id)).size === connections.length);
  return { schemaVersion: 1, controllerId, enabled: row.enabled, connections };
}
export function parseReview(value: unknown): ReviewRecord {
  const r = object(value);
  valid(id(r.id) && id(r.deviceId) && integer(r.deviceRevision) && integer(r.workspaceRevision, 1) && integer(r.dueAt, 1)
    && ['scheduled', 'due', 'invalidated', 'canceled', 'acknowledged'].includes(r.state as string)
    && (r.prompt === undefined || typeof r.prompt === 'string' && [...r.prompt].length >= 1 && [...r.prompt].length <= 4000)
    && (r.state !== 'invalidated' || r.prompt === undefined)
    && (!['scheduled', 'due'].includes(r.state as string) || typeof r.prompt === 'string'));
  return { id: r.id, deviceId: r.deviceId, deviceRevision: r.deviceRevision, workspaceRevision: r.workspaceRevision,
    dueAt: r.dueAt, state: r.state, ...(r.prompt === undefined ? {} : { prompt: r.prompt }) } as ReviewRecord;
}
export function parseReviews(value: unknown, controllerId: string): Reviews {
  const row = envelope(value, controllerId); valid(Array.isArray(row.records) && row.records.length <= 128);
  const records = row.records.map(parseReview); valid(new Set(records.map(r => r.id)).size === records.length);
  return { schemaVersion: 1, controllerId, records };
}
export function parseReviewResult(value: unknown, controllerId: string) { return parseReview(envelope(value, controllerId).record); }
export function aiDeviceEligible(owner: OwnerSession | null, config: Configuration | null, device: Device | undefined) {
  return !!owner && !!device && config?.connections.find(c => c.controllerId === device.controllerId)?.baseUrl === owner.baseUrl;
}
export function selectedConnection(data: Connections | null, deviceId: string, connectionId: string) {
  return data?.connections.find(c => c.id === connectionId && c.deviceId === deviceId && c.controllerId === data.controllerId);
}
export function reviewDraftError(draft: ReviewCreate, device: Device, workspaceRevision: number, now = Date.now()) {
  if (draft.deviceId !== device.id || draft.deviceRevision !== device.revision || draft.workspaceRevision !== workspaceRevision) return 'Workspace changed. Start a new review after checking the selected device. Your draft has been kept.';
  if (!draft.prompt.trim() || [...draft.prompt].length > 4000) return 'Enter a prompt of 1–4,000 characters.';
  if (!integer(draft.dueAt, 1) || draft.dueAt > now + 90 * 86400000) return 'Choose a valid review time within the next 90 days.';
  return '';
}
export class AiRequestError extends Error { constructor(readonly status: number, readonly code: string, message: string) { super(message); } }
const errorMessage = (status: number, code: string) => status === 401 || status === 403 ? 'Sign in to this controller’s owner account to continue.'
  : code === 'review_limit' ? 'Review storage is full, including closed items. No prompt was saved. Contact the controller administrator.'
    : status === 409 ? 'This item or workspace changed. Refresh and review it again; your choice has not been reapplied.'
      : status === 429 ? 'A connection check is already running. Wait a moment and retry.'
        : status === 404 ? 'This AI feature is unavailable. Check the controller version and connection setup.'
          : status === 503 ? 'The controller could not load or save this data. Your draft is kept. Retry when it is available.'
            : 'The AI request failed. Check the connection and retry.';

export type AiRoute = '/v1/ai-connections' | `/v1/ai-connections/${string}/check` | `/v1/ai-connections/${string}/consent`
  | '/v1/ai-review-queue' | `/v1/ai-review-queue/${string}/cancel` | `/v1/ai-review-queue/${string}/acknowledge`;
export async function requestAi<T>(owner: OwnerSession, route: AiRoute, signal: AbortSignal, parse: (v: unknown) => T, body?: object): Promise<T> {
  if (typeof location === 'undefined' || location.origin !== owner.baseUrl) throw new AiRequestError(403, 'origin_required', errorMessage(403, ''));
  valid(/^\/v1\/(?:ai-connections(?:\/[A-Za-z0-9_-]{1,100}\/(?:check|consent))?|ai-review-queue(?:\/[A-Za-z0-9_-]{1,100}\/(?:cancel|acknowledge))?)$/.test(route));
  const response = await fetch(`${owner.baseUrl}${route}`, { method: body === undefined ? 'GET' : 'POST', signal, cache: 'no-store', redirect: 'error',
    headers: { Authorization: `Bearer ${owner.token}`, ...(body === undefined ? {} : { 'Content-Type': 'application/json' }) },
    ...(body === undefined ? {} : { body: JSON.stringify(body) }) });
  if (response.status === 401 || response.status === 403) {
    await response.body?.cancel().catch(() => {});
    throw new AiRequestError(response.status, 'owner_required', errorMessage(response.status, ''));
  }
  const reader = response.body?.getReader(); valid(reader);
  let text = '', bytes = 0; const decoder = new TextDecoder();
  // Python's ensure_ascii encodes each non-BMP code point as 12 bytes.
  const bound = response.ok ? route === '/v1/ai-review-queue' && body === undefined ? 6500000 : 65536 : 8192;
  try {
    while (true) { const part = await reader.read(); if (part.done) break; bytes += part.value.byteLength; valid(bytes <= bound); text += decoder.decode(part.value, { stream: true }); }
    text += decoder.decode();
  } finally { await reader.cancel().catch(() => {}); reader.releaseLock(); }
  let result: unknown; try { result = JSON.parse(text); } catch { if (response.ok) valid(false); }
  if (!response.ok) {
    const code = (result as { error?: { code?: unknown } })?.error?.code;
    const safe = typeof code === 'string' && /^[a-z_]{1,60}$/.test(code) ? code : 'request_failed';
    throw new AiRequestError(response.status, safe, errorMessage(response.status, safe));
  }
  return parse(result);
}
