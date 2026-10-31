import * as SecureStore from 'expo-secure-store';
import { parseOwnerSession, type OwnerSession } from './owner-session';
const key = 'nodus.owner-session.v1';
export async function readOwnerSession(): Promise<OwnerSession | null> {
  const raw = await SecureStore.getItemAsync(key);
  return raw ? parseOwnerSession(JSON.parse(raw)) : null;
}
export async function writeOwnerSession(session: OwnerSession | null) {
  if (session) await SecureStore.setItemAsync(key, JSON.stringify(parseOwnerSession(session)));
  else await SecureStore.deleteItemAsync(key);
}
