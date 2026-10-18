export type Availability = 'always-on' | 'independent-wake' | 'scheduled' | 'unknown';
export type Capability = 'unknown' | 'supported' | 'unsupported';
export type DeviceObservation = {
  observedAt: string;
  hostname: string;
  os: { id: string; idLike: string[]; name: string };
  capabilities: Record<'shutdown' | 'cancelShutdown' | 'rtc' | 'sendWakePacket' | 'localSchedule', Capability>;
};
export type WakeConfiguration =
  | { method: 'none' | 'rtc' }
  | { method: 'wol'; senderId: string; mac: string; broadcast: string; port: number };
export type Device = {
  id: string;
  revision: number;
  name: string;
  host: string;
  remoteId?: string;
  controllerId: string | null;
  controller: { availability: Availability; wakeInstructions: string; sendsWakePackets: boolean } | null;
  wake: WakeConfiguration;
  timezone: 'Asia/Manila';
};
export type ConnectionProfile = { controllerId: string; baseUrl: string };
export type Configuration = { schemaVersion: 1; devices: Device[]; connections: ConnectionProfile[] };
export const emptyConfiguration = (): Configuration => ({ schemaVersion: 1, devices: [], connections: [] });
export const availabilityLabels: Record<Availability, string> = {
  'always-on': 'Always on', 'independent-wake': 'Can be woken separately', scheduled: 'On a schedule', unknown: 'Not sure yet',
};
export function newDevice(id: string): Device {
  return { id, revision: 0, name: '', host: '', remoteId: '', controllerId: null, controller: null, wake: { method: 'none' }, timezone: 'Asia/Manila' };
}
export function validHost(value: string) {
  if (!value || value.length > 253 || /[\s/@?#]/.test(value)) return false;
  if (value.includes(':')) {
    try { return new URL(`http://[${value}]/`).hostname.length > 0; } catch { return false; }
  }
  if (/^[\d.]+$/.test(value)) return validIPv4(value);
  return value.split('.').every((part) => /^[a-z\d](?:[a-z\d-]{0,61}[a-z\d])?$/i.test(part));
}
function validIPv4(value: string) {
  return /^(?:\d{1,3}\.){3}\d{1,3}$/.test(value) && value.split('.').every((part) => Number(part) <= 255);
}
function validMac(value: string) {
  return /^(?:[a-f\d]{2}:){5}[a-f\d]{2}$/i.test(value) && value !== '00:00:00:00:00:00' && !(parseInt(value.slice(0, 2), 16) & 1);
}
export function normalizeBaseUrl(value: string): string {
  if (!value.trim()) return '';
  let url: URL;
  try { url = new URL(value.trim()); } catch { throw new Error('Enter an API address beginning with http:// or https://.'); }
  if (!['http:', 'https:'].includes(url.protocol) || url.username || url.password || url.search || url.hash) {
    throw new Error('Use an HTTP or HTTPS API address without passwords, query parameters, or fragments.');
  }
  return url.toString().replace(/\/+$/, '');
}
export function validateConfiguration(config: Configuration): void {
  const ids = new Set<string>();
  for (const device of config.devices) {
    if (!/^[a-z\d_-]{1,100}$/i.test(device.id) || ids.has(device.id)) throw new Error('Device identifiers must be unique.');
    ids.add(device.id);
    if (!Number.isSafeInteger(device.revision) || device.revision < 0) throw new Error('Invalid device revision.');
    if (!device.name.trim() || device.name.trim().length > 64) throw new Error('Enter a device name of 1 to 64 characters.');
    if (device.host && !validHost(device.host)) throw new Error('Enter a hostname, Tailscale name, or IP address without a port or path.');
    if (device.remoteId !== undefined && device.remoteId !== '' && !/^[a-z\d_-]{1,80}$/i.test(device.remoteId)) throw new Error('Choose a valid controller target.');
    if (device.timezone !== 'Asia/Manila') throw new Error('Schedules currently use Asia/Manila.');
    if (device.controller) {
      if (!Object.hasOwn(availabilityLabels, device.controller.availability) || typeof device.controller.sendsWakePackets !== 'boolean') throw new Error('Choose a controller availability.');
      if (typeof device.controller.wakeInstructions !== 'string' || device.controller.wakeInstructions.length > 300) throw new Error('Keep wake instructions under 300 characters.');
      if (device.controller.availability === 'independent-wake' && !device.controller.wakeInstructions.trim()) throw new Error('Describe how this controller can be woken separately.');
      if (device.controllerId !== device.id) throw new Error('A controller manages its own connection.');
    } else if (device.controllerId === device.id) throw new Error('Select another device as controller.');
  }
  for (const device of config.devices) {
    const controller = config.devices.find((item) => item.id === device.controllerId);
    if (device.controllerId !== null && !controller?.controller) throw new Error(`${device.name} needs an existing controller. Reassign it first.`);
    if (!['none', 'rtc', 'wol'].includes(device.wake.method)) throw new Error('Choose a supported wake method.');
    if (device.wake.method === 'wol') {
      const wake = device.wake;
      const sender = config.devices.find((item) => item.id === wake.senderId);
      if (wake.senderId === device.id) throw new Error('A device cannot send its own wake packet while it is off.');
      if (!sender?.controller?.sendsWakePackets) throw new Error(`${device.name} needs a controller configured to send wake packets.`);
      if (!validMac(wake.mac)) throw new Error('Enter the wired adapter’s MAC address, such as AA:BB:CC:DD:EE:02.');
      if (!validIPv4(wake.broadcast)) throw new Error('Enter an IPv4 broadcast address.');
      if (!Number.isInteger(wake.port) || wake.port < 1 || wake.port > 65535) throw new Error('Enter a UDP port from 1 to 65535.');
    }
    const visited = new Set<string>();
    let current: Device | undefined = device;
    while (current?.wake.method === 'wol') {
      if (visited.has(current.id)) throw new Error('These devices depend on each other to wake. Choose an independent wake sender.');
      visited.add(current.id);
      const senderId: string = current.wake.senderId;
      current = config.devices.find((item) => item.id === senderId);
    }
  }
  const profileIds = new Set<string>();
  for (const profile of config.connections) {
    if (profileIds.has(profile.controllerId) || !config.devices.find((item) => item.id === profile.controllerId)?.controller) throw new Error('Invalid controller connection.');
    profileIds.add(profile.controllerId);
    if (typeof profile.baseUrl !== 'string' || normalizeBaseUrl(profile.baseUrl) !== profile.baseUrl) throw new Error('Invalid saved API address.');
  }
}
export function saveDevice(config: Configuration, draft: Device, baseUrl: string): Configuration {
  const current = config.devices.find((item) => item.id === draft.id);
  if ((current?.revision ?? 0) !== draft.revision) throw new Error('This device changed while you were editing. Reopen it before saving.');
  if (!current && draft.revision !== 0) throw new Error('This device was removed. Return to Devices.');
  const device = { ...draft, name: draft.name.trim(), host: draft.host.trim(), revision: draft.revision + 1 };
  const next: Configuration = {
    schemaVersion: 1,
    devices: current ? config.devices.map((item) => item.id === device.id ? device : item) : [...config.devices, device],
    connections: [...config.connections.filter((item) => item.controllerId !== device.id), ...(device.controller ? [{ controllerId: device.id, baseUrl: normalizeBaseUrl(baseUrl) }] : [])],
  };
  validateConfiguration(next);
  return next;
}
export function dependentDevices(config: Configuration, id: string) {
  return config.devices.filter((item) => item.id !== id && (item.controllerId === id || (item.wake.method === 'wol' && item.wake.senderId === id)));
}
export function removeDevice(config: Configuration, id: string, revision: number): Configuration {
  const device = config.devices.find((item) => item.id === id);
  if (!device || device.revision !== revision) throw new Error('This device changed. Reopen it before removing.');
  const dependents = dependentDevices(config, id);
  if (dependents.length) throw new Error(`Reassign ${dependents.map((item) => item.name).join(', ')} before removing this device.`);
  return { ...config, devices: config.devices.filter((item) => item.id !== id), connections: config.connections.filter((item) => item.controllerId !== id) };
}
export function parseConfiguration(raw: string): Configuration {
  try {
    const value: unknown = JSON.parse(raw);
    if (!value || typeof value !== 'object' || !('schemaVersion' in value) || value.schemaVersion !== 1 || !('devices' in value) || !Array.isArray(value.devices) || !('connections' in value) || !Array.isArray(value.connections)) throw new Error();
    const config = value as Configuration;
    // Reject incomplete records before any form can turn missing fields into defaults.
    for (const device of config.devices) {
      if (!device || typeof device.id !== 'string' || typeof device.name !== 'string' || typeof device.host !== 'string' || !(device.controllerId === null || typeof device.controllerId === 'string') || !(device.controller === null || typeof device.controller === 'object') || !device.wake || typeof device.wake !== 'object') throw new Error();
    }
    validateConfiguration(config);
    return config;
  } catch { throw new Error('Saved device settings could not be read. The original data has been kept. Retry after restoring storage access.'); }
}
