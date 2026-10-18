import * as SecureStore from 'expo-secure-store';

export type StoredPairing = { baseUrl: string; controllerId: string; tokenId: string; token: string };
const key = (deviceId: string) => `power-control.pairing.${deviceId}`;

export async function readPairing(deviceId: string): Promise<StoredPairing | null> {
  const raw = await SecureStore.getItemAsync(key(deviceId));
  if (!raw) return null;
  try {
    const value: unknown = JSON.parse(raw);
    if (value && typeof value === 'object' && 'baseUrl' in value && 'controllerId' in value && 'tokenId' in value && 'token' in value &&
      typeof value.baseUrl === 'string' && typeof value.controllerId === 'string' && typeof value.tokenId === 'string' && typeof value.token === 'string') return value as StoredPairing;
  } catch { /* Treat unreadable credentials as unpaired. */ }
  return null;
}

export async function writePairing(deviceId: string, value: StoredPairing): Promise<void> {
  await SecureStore.setItemAsync(key(deviceId), JSON.stringify(value));
}

export async function deletePairing(deviceId: string): Promise<void> {
  await SecureStore.deleteItemAsync(key(deviceId));
}
