import { parseOwnerSession, type OwnerSession } from './owner-session';
const key = 'nodus.owner-session.v1';
export async function readOwnerSession(): Promise<OwnerSession | null> {
  if (typeof localStorage === 'undefined') return null;
  const raw = localStorage.getItem(key);
  return raw ? parseOwnerSession(JSON.parse(raw)) : null;
}
export async function writeOwnerSession(session: OwnerSession | null) {
  if (session) localStorage.setItem(key, JSON.stringify(parseOwnerSession(session)));
  else localStorage.removeItem(key);
}
