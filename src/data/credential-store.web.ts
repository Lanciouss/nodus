export type StoredPairing = { baseUrl: string; controllerId: string; tokenId: string; token: string };
const key = (deviceId: string) => `power-control.pairing.${deviceId}`;

export async function readPairing(deviceId: string): Promise<StoredPairing | null> {
  try {
    const raw = localStorage.getItem(key(deviceId));
    if (!raw) return null;
    const value: unknown = JSON.parse(raw);
    if (value && typeof value === 'object' && 'baseUrl' in value && 'controllerId' in value && 'tokenId' in value && 'token' in value &&
      typeof value.baseUrl === 'string' && typeof value.controllerId === 'string' && typeof value.tokenId === 'string' && typeof value.token === 'string') return value as StoredPairing;
    return null;
  } catch { return null; }
}

export async function writePairing(deviceId: string, value: StoredPairing): Promise<void> {
  localStorage.setItem(key(deviceId), JSON.stringify(value));
}

export async function deletePairing(deviceId: string): Promise<void> {
  localStorage.removeItem(key(deviceId));
}
