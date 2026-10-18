import { Platform } from 'react-native';
import type { Notice } from './controller-api';

export type AppNotice = { id: string; title: string; body: string };
const titles: Record<string, string> = {
  'command-accepted': 'Command accepted', 'command-rejected': 'Command rejected',
  'command-unconfirmed': 'Command result unconfirmed', 'schedule-saved': 'Schedule saved',
  'shutdown-pending': 'Shutdown pending', 'shutdown-cleared': 'Shutdown no longer pending',
  'device-unavailable': 'Device unavailable', 'device-reachable': 'Device reachable again',
  'scheduled-boot': 'Auto boot is coming up', 'scheduled-shutdown': 'Auto shutdown is coming up',
  'terminal-disconnected': 'Terminal disconnected', test: 'Notification test',
};
const listeners = new Set<(notice: AppNotice) => void>();
const announced = new Set<string>();
export function subscribeNotices(listener: (notice: AppNotice) => void) {
  listeners.add(listener); return () => { listeners.delete(listener); };
}
export function announceNotice(notice: AppNotice) {
  if (announced.has(notice.id)) return;
  announced.add(notice.id);
  if (announced.size > 200) announced.delete(announced.values().next().value!);
  listeners.forEach(listener => listener(notice));
}
export function presentNotice(event: Notice): AppNotice | null {
  const title = titles[event.kind];
  if (!title || !/^[\w-]{1,100}$/.test(event.id)) return null;
  return { id: event.id, title, body: event.kind === 'test' ? 'Notification delivery is working.' : `${event.device.slice(0, 64)}: ${title.toLowerCase()}. Open its controls to check the current status.` };
}
export function freshNotices(events: Notice[], seen: Set<string>, since: number): AppNotice[] {
  const results: AppNotice[] = [];
  for (const event of events) {
    if (seen.has(event.id)) continue;
    seen.add(event.id);
    if (!Number.isFinite(Date.parse(event.at)) || Date.parse(event.at) < since) continue;
    const notice = presentNotice(event); if (notice) results.push(notice);
  }
  if (seen.size > 200) { const keep = [...seen].slice(-100); seen.clear(); keep.forEach(id => seen.add(id)); }
  return results;
}
type Bridge = { postMessage: (body: object) => Promise<unknown> };
function bridge(): Bridge | undefined {
  return Platform.OS === 'web' && typeof window !== 'undefined'
    ? (window as unknown as { webkit?: { messageHandlers?: { nodusAlerts?: Bridge } } }).webkit?.messageHandlers?.nodusAlerts : undefined;
}
export function nativeControllerPickerAvailable() { return !!bridge(); }
export async function openNativeControllers() {
  const native = bridge();
  if (!native) throw new Error('Controller addresses are managed by the browser on this device.');
  await native.postMessage({ action: 'controllers' });
}
export async function alertPermission(request = false): Promise<string> {
  const native = bridge();
  if (native) return String(await native.postMessage({ action: request ? 'permission' : 'status' }));
  if (typeof Notification === 'undefined') return 'unsupported';
  return request ? Notification.requestPermission() : Notification.permission;
}
export async function deliverNormalAlert(notice: AppNotice): Promise<'sent' | 'blocked' | 'unsupported'> {
  const native = bridge();
  if (native) return await native.postMessage({ action: 'show', ...notice }) === true ? 'sent' : 'blocked';
  if (typeof Notification === 'undefined') return 'unsupported';
  if (Notification.permission !== 'granted') return 'blocked';
  try { new Notification(notice.title, { body: notice.body, tag: notice.id }); return 'sent'; }
  catch { return 'unsupported'; }
}
