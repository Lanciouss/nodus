import type { OwnerSession } from './owner-session';
import type { Device } from '../domain/devices';

export const agentHubEnabled = process.env.EXPO_PUBLIC_AGENT_HUB === '1';
export function hubOwnerMatchesDevice(owner: OwnerSession | null, device: Device | undefined, baseUrl: string | undefined) {
  // Profile IDs and managed target IDs are not the API's controller identity.
  return !!device?.controller && !!owner && owner.baseUrl === baseUrl;
}
export type HubStatus = 'idle' | 'working' | 'done' | 'blocked' | 'error' | 'unknown';
export type HubConnection = 'disabled' | 'unconfigured' | 'incompatible' | 'offline' | 'stale' | 'online';
export type HubSession = { id: string; label: 'Session'; lifecycle: 'live' | 'finished'; status: HubStatus; observedAt: number };
export type HubEvent = { cursor: number; type: 'created' | 'restarted' | 'status' | 'finished' | 'lost' | 'removed'; sessionId: string; status: HubStatus; observedAt: number };
type Envelope = { schemaVersion: 1; generation: string | null; connection: HubConnection; stale: boolean; cursor: number; floor: number; eventsTruncated: boolean };
export type HubOverview = Envelope & { publishedAt: number | null; observedAt: number | null; sessionsTruncated: boolean; sessions: HubSession[]; counts: Record<'total' | 'live' | 'finished' | HubStatus, number>; hostLabel: string; capabilities: Record<'start' | 'send' | 'stop' | 'approve', false> };
export type HubEvents = Envelope & { reset: boolean; events: HubEvent[] };
const statuses = ['idle', 'working', 'done', 'blocked', 'error', 'unknown'];
const connections = ['disabled', 'unconfigured', 'incompatible', 'offline', 'stale', 'online'];
const id = /^[a-f0-9]{64}$/, generation = /^[a-f0-9]{32}$/;
const integer = (value: unknown): value is number => Number.isSafeInteger(value) && (value as number) >= 0;
const timestamp = (value: unknown): value is number => typeof value === 'number' && Number.isFinite(value) && value >= 0;
function record(value: unknown): Record<string, any> {
  if (!value || typeof value !== 'object' || Array.isArray(value)) throw new Error('The controller returned unreadable Agent stats. Update the controller and retry.');
  return value as Record<string, any>;
}
function requireValue(valid: boolean) { if (!valid) throw new Error('The controller returned unreadable Agent stats. Update the controller and retry.'); }
function envelope(value: unknown): Envelope {
  const v = record(value);
  requireValue(v.schemaVersion === 1 && (v.generation === null || typeof v.generation === 'string' && generation.test(v.generation)) && connections.includes(v.connection) && typeof v.stale === 'boolean' && integer(v.cursor) && integer(v.floor) && v.floor <= v.cursor && typeof v.eventsTruncated === 'boolean');
  return { schemaVersion: 1, generation: v.generation, connection: v.connection, stale: v.stale, cursor: v.cursor, floor: v.floor, eventsTruncated: v.eventsTruncated };
}
export function parseHubOverview(value: unknown): HubOverview {
  const v = record(value), base = envelope(v);
  requireValue((v.publishedAt === null || timestamp(v.publishedAt)) && (v.observedAt === null || timestamp(v.observedAt)) && typeof v.sessionsTruncated === 'boolean' && Array.isArray(v.sessions) && v.sessions.length <= 64 && typeof v.hostLabel === 'string' && /^[\x20-\x7e]{1,64}$/.test(v.hostLabel));
  const sessions: HubSession[] = v.sessions.map((raw: unknown) => {
    const s = record(raw);
    requireValue(typeof s.id === 'string' && id.test(s.id) && s.label === 'Session' && ['live', 'finished'].includes(s.lifecycle) && statuses.includes(s.status) && timestamp(s.observedAt));
    return { id: s.id, label: 'Session', lifecycle: s.lifecycle, status: s.status, observedAt: s.observedAt };
  });
  requireValue(new Set(sessions.map(s => s.id)).size === sessions.length);
  const c = record(v.counts), counts = {} as HubOverview['counts'];
  for (const key of ['total', 'live', 'finished', ...statuses] as (keyof typeof counts)[]) { requireValue(integer(c[key]) && c[key] <= 64); counts[key] = c[key]; }
  requireValue(counts.total === sessions.length && counts.live === sessions.filter(s => s.lifecycle === 'live').length && counts.finished === counts.total - counts.live);
  for (const key of statuses as HubStatus[]) requireValue(counts[key] === sessions.filter(s => s.status === key).length);
  const capabilities = record(v.capabilities);
  requireValue(['start', 'send', 'stop', 'approve'].every(key => capabilities[key] === false));
  return { ...base, sessions, counts, publishedAt: v.publishedAt, observedAt: v.observedAt, sessionsTruncated: v.sessionsTruncated, hostLabel: v.hostLabel, capabilities: { start: false, send: false, stop: false, approve: false } };
}
export function parseHubEvents(value: unknown): HubEvents {
  const v = record(value), base = envelope(v);
  requireValue(typeof v.reset === 'boolean' && Array.isArray(v.events) && v.events.length <= 32);
  let previous = -1;
  const events: HubEvent[] = v.events.map((raw: unknown) => {
    const e = record(raw);
    requireValue(integer(e.cursor) && e.cursor > previous && e.cursor <= base.cursor && typeof e.sessionId === 'string' && id.test(e.sessionId) && statuses.includes(e.status) && timestamp(e.observedAt) && ['created', 'restarted', 'status', 'finished', 'lost', 'removed'].includes(e.type));
    previous = e.cursor;
    return { cursor: e.cursor, type: e.type, sessionId: e.sessionId, status: e.status, observedAt: e.observedAt };
  });
  return { ...base, reset: v.reset, events };
}
export function mergeHubEvents(previous: HubEvents | null, next: HubEvents): HubEvents {
  if (next.reset || !previous || previous.generation !== next.generation) return next;
  const events = [...new Map([...previous.events, ...next.events].map(e => [e.cursor, e])).values()].sort((a, b) => a.cursor - b.cursor).slice(-32);
  return { ...next, events };
}
export class HubRequestError extends Error { constructor(message: string, readonly status: number) { super(message); } }
export async function requestHub<T>(owner: OwnerSession, path: '' | '/events', signal: AbortSignal, parse: (value: unknown) => T, cursor?: HubEvents | null): Promise<T> {
  if (typeof location === 'undefined' || owner.baseUrl !== location.origin) throw new HubRequestError('Open this controller’s own app to view its Agent stats.', 403);
  const query = path === '/events' && cursor?.generation ? `?generation=${cursor.generation}&cursor=${cursor.cursor}` : '';
  const response = await fetch(`${owner.baseUrl}/v1/agent-hub${path}${query}`, { cache: 'no-store', redirect: 'error', signal, headers: { Authorization: `Bearer ${owner.token}` } });
  if (!response.ok) throw new HubRequestError(response.status === 401 || response.status === 403 ? 'Sign in to this controller’s owner account to view Agent stats.' : response.status === 503 ? 'Agent stats are unavailable on this controller. Its device controls still work.' : 'Agent stats could not load. Retry when the controller is reachable.', response.status);
  const reader = response.body?.getReader();
  if (!reader) throw new Error('This client cannot read Agent stats. Open the controller in a current browser.');
  const decoder = new TextDecoder(); let text = '', bytes = 0;
  try {
    while (true) { const chunk = await reader.read(); if (chunk.done) break; bytes += chunk.value.byteLength; if (bytes > 65536) throw new Error('Agent stats exceeded the safe response size. Update the controller.'); text += decoder.decode(chunk.value, { stream: true }); }
    text += decoder.decode();
  } finally { await reader.cancel().catch(() => {}); reader.releaseLock(); }
  try { return parse(JSON.parse(text)); }
  catch { throw new Error('The controller returned unreadable Agent stats. Update the controller and retry.'); }
}
