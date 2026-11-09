import { useState } from 'react';
import { View } from 'react-native';
import { useDeviceConfiguration } from '@/data/configuration-context';
import { useControllerProfiles } from '@/data/controller-profiles';
import { activePairing, notificationSettings, testNotification, saveNtfyDestination, type NtfyDestination, type NotificationSettings as Settings } from '@/data/controller-api';
import { NtfySetup } from './ntfy-setup';
import { alertPermission, announceNotice, deliverNormalAlert, presentNotice } from '@/data/notifications';
import { SummaryRow } from '@/components/devices/summary-row';
import { ConfirmationDialog } from '@/components/devices/confirmation-dialog';
import { Action, Choices, Copy } from '@/components/devices/settings-ui';
import { tokens as t } from '@/theme/tokens';

export function NotificationSettings() {
  const { config } = useDeviceConfiguration();
  const { selectedId } = useControllerProfiles();
  const [open, setOpen] = useState(false), [busy, setBusy] = useState(false);
  const [settings, setSettings] = useState<Settings | null>(null);
  const [permission, setPermission] = useState('default');
  const [error, setError] = useState(''), [message, setMessage] = useState('');
  const [editingDestination, setEditingDestination] = useState(false);
  async function run(action: 'load' | 'mode' | 'permission' | 'test' | 'destination', mode?: Settings['mode'], destination?: NtfyDestination | null): Promise<boolean> {
    if (busy) return false;
    setBusy(true); setError(''); setMessage('');
    try {
      if (action === 'permission') {
        const result = await alertPermission(true); setPermission(result);
        setMessage(result === 'granted' ? 'Normal alerts are enabled on this device.' : result === 'unsupported' ? 'System alerts are unavailable here. Open the installed iPhone app for Normal alerts, or use ntfy for background delivery.' : 'Notifications are blocked. Open iPhone Settings → Notifications → Nodus and allow alerts. If it is missing there, reopen the installed app and retry.');
        return true;
      }
      const url = config?.connections.find(c => c.controllerId === selectedId)?.baseUrl;
      const pairing = selectedId && url ? await activePairing(selectedId, url) : null;
      if (!pairing) throw new Error('Select and pair a controller before setting up alerts.');
      const next = action === 'destination' ? await saveNtfyDestination(pairing, destination ?? null) : action === 'test' ? await testNotification(pairing) : await notificationSettings(pairing, mode);
      setSettings(next);
      if (action === 'load') setPermission(await alertPermission());
      if (action === 'mode') setMessage('Notification delivery saved for this app on this controller.');
      if (action === 'destination') { setEditingDestination(false); setMessage(destination ? 'Your ntfy destination is saved and selected for this pairing. Send a test to check delivery.' : 'Own ntfy setup removed. The current delivery choice is shown above.'); }
      if (action === 'test') {
        const last = next.events.at(-1); const notice = last ? presentNotice(last) : null;
        if (!notice || last?.kind !== 'test') throw new Error('The controller did not return a test alert. Retry in a minute.');
        announceNotice(notice);
        if (next.mode === 'normal') {
          const delivery = await deliverNormalAlert(notice);
          setMessage(delivery === 'sent' ? 'iPhone or browser accepted the test. If no banner appears, check Focus mode and notification settings.' : delivery === 'blocked' ? 'No system alert was sent. Enable Normal alerts, then retry in a minute.' : 'No system alert was sent. This browser does not support this type of alert. Use the installed iPhone app or ntfy.');
        } else setMessage('Test queued for your selected ntfy topic. This does not confirm delivery to your phone. Check the ntfy app, then reopen these settings for any publisher error.');
      }
      return true;
    } catch (cause) { setError(cause instanceof Error ? cause.message : 'Could not update notifications. Check the controller connection and retry.'); return false; }
    finally { setBusy(false); }
  }
  return <><SummaryRow icon="info" label="Notifications" onPress={() => { setSettings(null); setEditingDestination(false); setOpen(true); void run('load'); }} />
    <ConfirmationDialog visible={open} title={editingDestination ? 'ntfy setup' : 'Notifications'} busy={busy} onClose={() => { if (editingDestination) setEditingDestination(false); else setOpen(false); }} footer={<Action label={editingDestination ? 'Back to alerts' : 'Done'} disabled={busy} onPress={() => { if (editingDestination) { setEditingDestination(false); setError(''); } else setOpen(false); }} />}>
      <View style={{ gap: t.space.lg }}>
        {busy ? <Copy status>Updating notifications…</Copy> : null}
        {settings ? editingDestination ? <NtfySetup key={selectedId} settings={settings} busy={busy} onSave={destination => run('destination', undefined, destination)} /> : <><Choices label="Delivery" value={settings.mode} options={[{ value: 'normal', label: 'Normal' }, { value: 'ntfy', label: 'ntfy' }, { value: 'off', label: 'Off' }]} disabled={busy} onChange={mode => { if (mode === 'ntfy' && !settings.ntfyAvailable) { setError(''); setMessage(''); setEditingDestination(true); } else void run('mode', mode); }} />
          <Copy>{settings.mode === 'normal' ? 'Alerts appear on this device while Nodus is running. For delivery after the app closes, choose ntfy.' : settings.mode === 'ntfy' ? `Background alerts use ${settings.ntfy ? 'your saved ntfy server and topic' : 'the controller’s ntfy topic'}. Subscribe to that topic in the ntfy app.` : 'Alerts are off for this app on this controller.'}</Copy>
          {settings.mode === 'ntfy' ? <Action label={settings.ntfy ? 'Edit ntfy destination' : 'Set up my ntfy destination'} disabled={busy} onPress={() => { setError(''); setMessage(''); setEditingDestination(true); }} /> : null}
          {settings.mode === 'normal' ? <View style={{ gap: t.space.md, paddingTop: t.space.sm }}><Copy>Device permission · {permission === 'granted' ? 'Allowed' : permission === 'denied' ? 'Blocked' : permission === 'unsupported' ? 'Unavailable' : 'Not requested'}</Copy><Action label={permission === 'granted' ? 'Check device permission' : 'Enable Normal alerts'} disabled={busy} onPress={() => { void run('permission'); }} /></View> : null}
          {settings.mode === 'ntfy' && !settings.ntfyAvailable ? <Copy error>The ntfy publisher is not configured on this controller. Normal alerts remain available.</Copy> : null}
          {settings.deliveryError && settings.mode === 'ntfy' ? <Copy error>{settings.deliveryError}</Copy> : null}
          {settings.mode !== 'off' ? <View style={{ gap: t.space.sm, paddingTop: t.space.md }}><Action label="Send test alert" disabled={busy} onPress={() => { void run('test'); }} /><Copy>Tests are limited to one per minute.</Copy></View> : null}
        </> : !busy ? <Action label="Retry connection" onPress={() => { void run('load'); }} /> : null}
        {error ? <Copy error>{error}</Copy> : null}{message ? <Copy status>{message}</Copy> : null}
      </View>
    </ConfirmationDialog>
  </>;
}
