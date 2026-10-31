import { deletePairing, readPairing, StoredPairing, writePairing } from './credential-store';
import { readOwnerSession } from './owner-credentials';
import { Configuration, Device, normalizeBaseUrl } from '@/domain/devices';

export type RemoteDevice = { id: string; hostname: string | null; kind: 'controller' | 'managed' };
export type ScheduleRule = {
  version: number; enabled: boolean; mode: 'once' | 'daily' | 'weekdays' | 'custom';
  time: string; timezone: 'Asia/Manila'; start_date: string; end_date: string | null;
  days: number[]; skip_occurrence: string | null; updated_at: string;
};
export type RemoteSchedule = { kind: 'boot' | 'shutdown'; rule: ScheduleRule; revision: string; next: string | null; nextKey: string | null; owner: 'controller' | 'device' };
export type RemoteStatus = {
  id: string; observedAt: string; lastKnownAt?: string; reachability: 'reachable' | 'unavailable'; statusError?: string;
  hostname: string | null; os: { id: string; idLike: string[]; name: string } | null;
  capabilities: Record<'wakeNow' | 'autoBoot' | 'autoShutdown' | 'shutdownNow' | 'cancelShutdown' | 'keepOnToday', boolean | null>;
  pending: { key: string; source?: string; deadline?: number; started?: boolean } | null;
  uptimeSeconds: number | null; rtcAlarm: { state: 'armed' | 'clear' | 'unavailable'; at: string | null } | null;
  wakeConfiguration?: { mac: string; broadcast: string; port: number };
  schedulerReady?: boolean; schedules: { boot: RemoteSchedule | null; shutdown: RemoteSchedule | null };
  events: { id: string; at: string; text: string }[];
};
export type OperationAction = 'wake' | 'shutdown' | 'cancel' | 'keep' | 'skip' | 'applySchedule';
export type PreparedOperation = { confirmationId: string; summary: string; expiresAt: string; previewNext?: string | null };
export type OperationResult = { state: 'acknowledged' | 'rejected' | 'unconfirmed'; result: Record<string, unknown> | null };

export class ControllerError extends Error {
  constructor(message: string, readonly code: string, readonly status: number) { super(message); }
}

async function request<T>(baseUrl: string, path: string, token?: string, body?: object, timeout = 8000): Promise<T> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeout);
  try {
    const response = await fetch(`${baseUrl}${path}`, {
      method: body ? 'POST' : 'GET',
      headers: { ...(body ? { 'Content-Type': 'application/json' } : {}), ...(token ? { Authorization: `Bearer ${token}` } : {}) },
      body: body ? JSON.stringify(body) : undefined,
      signal: controller.signal,
    });
    const data = await response.json() as T & { error?: { code: string; message: string } };
    if (!response.ok) throw new ControllerError(data.error?.message ?? 'Controller request failed.', data.error?.code ?? 'http_error', response.status);
    return data;
  } finally { clearTimeout(timer); }
}

export function controllerFor(config: Configuration, device: Device): { controller: Device; baseUrl: string; remoteId: string } | null {
  const controller = config.devices.find((item) => item.id === device.controllerId && item.controller);
  const baseUrl = config.connections.find((item) => item.controllerId === controller?.id)?.baseUrl;
  const remoteId = device.remoteId ?? '';
  return controller && baseUrl && remoteId ? { controller, baseUrl, remoteId } : null;
}

export async function activePairing(controllerId: string, baseUrl: string): Promise<StoredPairing | null> {
  const owner = await readOwnerSession();
  if (owner?.baseUrl === baseUrl) return { baseUrl, controllerId: owner.controllerId, tokenId: owner.tokenId, token: owner.token };
  const pairing = await readPairing(controllerId);
  return pairing?.baseUrl === baseUrl ? pairing : null;
}

export async function pairController(deviceId: string, url: string, code: string): Promise<StoredPairing> {
  const baseUrl = normalizeBaseUrl(url);
  if (!baseUrl.startsWith('https://')) throw new Error('Pairing requires a private HTTPS controller address.');
  const result = await request<Partial<StoredPairing> | null>(baseUrl, '/v1/pair', undefined, { code }, 10000);
  const identifier = /^[a-zA-Z0-9_-]{1,80}$/;
  if (!result || typeof result.controllerId !== 'string' || !identifier.test(result.controllerId) ||
      typeof result.tokenId !== 'string' || !identifier.test(result.tokenId) ||
      typeof result.token !== 'string' || !/^[a-zA-Z0-9_-]{32,256}$/.test(result.token)) {
    throw new Error('The controller returned an invalid pairing response. Check its address and try a fresh code.');
  }
  const pairing = { baseUrl, controllerId: result.controllerId, tokenId: result.tokenId, token: result.token };
  await writePairing(deviceId, pairing);
  return pairing;
}

export async function listRemoteDevices(pairing: StoredPairing): Promise<RemoteDevice[]> {
  const result = await request<{ controllerId: string; devices: RemoteDevice[] }>(pairing.baseUrl, '/v1/devices', pairing.token);
  if (result.controllerId !== pairing.controllerId) throw new Error('This address now points to a different controller. Verify it before pairing again.');
  return result.devices;
}

export async function unpairController(deviceId: string, pairing: StoredPairing): Promise<void> {
  await request<{ unpaired: boolean }>(pairing.baseUrl, '/v1/unpair', pairing.token, {});
  await deletePairing(deviceId);
}

export async function readRemoteStatus(pairing: StoredPairing, remoteId: string): Promise<RemoteStatus> {
  return request<RemoteStatus>(pairing.baseUrl, `/v1/devices/${encodeURIComponent(remoteId)}`, pairing.token);
}

export async function prepareOperation(pairing: StoredPairing, remoteId: string, action: OperationAction, params: Record<string, unknown> = {}): Promise<PreparedOperation> {
  return request<PreparedOperation>(pairing.baseUrl, '/v1/operations/prepare', pairing.token, { deviceId: remoteId, action, params });
}

export async function executeOperation(pairing: StoredPairing, confirmationId: string, requestId: string): Promise<OperationResult> {
  return request<OperationResult>(pairing.baseUrl, '/v1/operations/execute', pairing.token, { confirmationId, requestId }, 20000);
}

export async function readOperation(pairing: StoredPairing, requestId: string): Promise<OperationResult> {
  return request<OperationResult>(pairing.baseUrl, `/v1/operations/${encodeURIComponent(requestId)}`, pairing.token);
}

export type Notice = { id: string; kind: string; device: string; at: string };
export type NtfyDestination = { server: string; topic: string; token?: string };
export type NotificationSettings = { mode: 'off' | 'normal' | 'ntfy'; ntfyAvailable: boolean; serverPublisherAvailable?: boolean; ntfy?: { server: string; topic: string; hasToken: boolean } | null; deliveryError: string | null; events: Notice[] };
export async function notificationSettings(pairing: StoredPairing, mode?: NotificationSettings['mode']): Promise<NotificationSettings> {
  return request(pairing.baseUrl, '/v1/notifications', pairing.token, mode ? { mode } : undefined);
}
export async function testNotification(pairing: StoredPairing): Promise<NotificationSettings> {
  return request(pairing.baseUrl, '/v1/notifications/test', pairing.token, {});
}
export async function saveNtfyDestination(pairing: StoredPairing, ntfy: NtfyDestination | null): Promise<NotificationSettings> {
  return request(pairing.baseUrl, '/v1/notifications', pairing.token, { ntfy });
}
export async function reportTerminalClosed(pairing: StoredPairing, remoteId: string): Promise<void> {
  await request(pairing.baseUrl, '/v1/notifications/terminal', pairing.token, { deviceId: remoteId });
}
