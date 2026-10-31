import type { Configuration } from '@/domain/devices';

const selections = new Map<string, string>();
export function workspaceSelectionKey(config: Configuration) {
  return config.connections.map(item => `${item.controllerId}:${item.baseUrl}`).sort().join('|');
}
export function restoredWorkspaceSelection(config: Configuration) {
  const saved = selections.get(workspaceSelectionKey(config));
  return config.devices.find(device => device.id === saved)?.id ?? config.devices[0]?.id;
}
export function rememberWorkspaceSelection(key: string, id?: string) {
  if (!id) return;
  selections.delete(key);
  selections.set(key, id);
  if (selections.size > 16) selections.delete(selections.keys().next().value!);
}
