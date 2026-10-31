import { parseConfiguration, type Configuration } from '@/domain/devices';
import { parseOwnerSession, type OwnerSession } from './owner-session';
export type Presentation = { themeName: 'obsidian' | 'midnight' | 'graphite' | 'ember' | 'aurora'; contrast: 'low' | 'high'; reduceMotion: boolean; fluidBackground: boolean };
export type OwnerWorkspace = { revision: number; configuration: Configuration; presentation: Presentation };
export type OwnerDeviceSession = { id: string; name: string; createdAt: number | null; expiresAt: number | null; current: boolean };
export type OwnerDocument = { username: string; workspace: OwnerWorkspace; sessions: OwnerDeviceSession[] };
export class AccountRequestError extends Error {
  constructor(message: string, readonly status: number) { super(message); }
}
export async function ownerRequest<T>(baseUrl: string, path: string, session?: OwnerSession | null, body?: object): Promise<T> {
  const abort = new AbortController(), timer = setTimeout(() => abort.abort(), 10000);
  try {
    const response = await fetch(`${baseUrl}/v1/account${path}`, { method: body ? 'POST' : 'GET', cache: 'no-store', signal: abort.signal,
      headers: { ...(body ? { 'Content-Type': 'application/json' } : {}), ...(session ? { Authorization: `Bearer ${session.token}` } : {}) }, body: body ? JSON.stringify(body) : undefined });
    const result = await response.json();
    if (!response.ok) throw new AccountRequestError(result.error?.message ?? 'Account request failed. Try again.', response.status);
    return result as T;
  } catch (cause) {
    if (cause instanceof AccountRequestError) throw cause;
    throw new Error('The controller did not answer. Check Tailscale and retry.');
  } finally { clearTimeout(timer); }
}
export function parseWorkspace(value: OwnerWorkspace): OwnerWorkspace {
  if (!value || !Number.isSafeInteger(value.revision) || value.revision < 1 || !value.presentation || !['obsidian', 'midnight', 'graphite', 'ember', 'aurora'].includes(value.presentation.themeName)
    || !['low', 'high'].includes(value.presentation.contrast) || typeof value.presentation.reduceMotion !== 'boolean' || typeof value.presentation.fluidBackground !== 'boolean') throw new Error('The saved workspace could not be read. Your local settings have not been overwritten.');
  return { revision: value.revision, configuration: parseConfiguration(JSON.stringify(value.configuration)), presentation: { ...value.presentation } };
}
export async function readOwnerDocument(session: OwnerSession): Promise<OwnerDocument> {
  const data = await ownerRequest<OwnerDocument>(session.baseUrl, '', session);
  if (data.username !== session.username || !Array.isArray(data.sessions) || data.sessions.length > 512 || data.sessions.some(item => !item || typeof item.id !== 'string' || !/^[a-f0-9]{16}$/.test(item.id) || typeof item.name !== 'string' || item.name.length > 64 || typeof item.current !== 'boolean')) throw new Error('The account response could not be read. Retry.');
  return { ...data, workspace: parseWorkspace(data.workspace) };
}
export async function signInOwner(baseUrl: string, fields: { username: string; password: string; deviceName: string }, setup?: { code: string; configuration: Configuration; presentation: Presentation }) {
  const data = await ownerRequest<OwnerSession>(baseUrl, setup ? '/setup' : '/login', null, { ...fields, ...setup });
  return parseOwnerSession({ ...data, baseUrl });
}
