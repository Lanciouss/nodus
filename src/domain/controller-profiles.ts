import type { Configuration } from './devices';

export function profileConfiguration(config: Configuration, id: string | null): Configuration {
  if (!id || !config.devices.some(device => device.id === id && device.controller)) return { ...config, devices: [], connections: [] };
  return { ...config, devices: config.devices.filter(device => device.id === id || device.controllerId === id), connections: config.connections.filter(connection => connection.controllerId === id) };
}
