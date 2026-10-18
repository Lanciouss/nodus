import { useState } from 'react';
import { View } from 'react-native';
import { Action, Copy, Field } from '@/components/devices/settings-ui';
import type { NtfyDestination, NotificationSettings } from '@/data/controller-api';
import { tokens as t } from '@/theme/tokens';

export function NtfySetup({ settings, busy, onSave }: { settings: NotificationSettings; busy: boolean; onSave: (destination: NtfyDestination | null) => Promise<boolean> }) {
  const [server, setServer] = useState(settings.ntfy?.server ?? '');
  const [topic, setTopic] = useState(settings.ntfy?.topic ?? '');
  const [token, setToken] = useState('');
  const [replaceToken, setReplaceToken] = useState(!settings.ntfy?.hasToken);
  const [reset, setReset] = useState(false);
  const sameDestination = server.trim() === settings.ntfy?.server && topic.trim() === settings.ntfy?.topic;
  return <View style={{ gap: t.space.lg }}>
    <Copy>Alerts for this pairing will use this server and topic. Subscribe to the same topic in the ntfy app. Other pairings and existing Telegram alerts keep their own setup.</Copy>
    <Field label="ntfy server" required value={server} onChangeText={setServer} editable={!busy} keyboardType="url" placeholder="https://ntfy.sh" maxLength={256} hint="Use a public HTTPS server or its Tailscale .ts.net address. No topic path." />
    <Field label="Topic" required value={topic} onChangeText={setTopic} editable={!busy} maxLength={64} hint="1–64 letters, numbers, dashes or underscores. Choose a private, hard-to-guess topic." />
    {settings.ntfy?.hasToken && !replaceToken && sameDestination ? <><Copy>An access token is saved on the controller. It is never returned to this app.</Copy><Action label="Replace or remove access token" disabled={busy} onPress={() => setReplaceToken(true)} /></> : <Field label="Access token" value={token} onChangeText={setToken} editable={!busy} secureTextEntry autoComplete="off" maxLength={512} hint="Optional. Sent over HTTPS and saved only on the controller for this pairing. Leave empty for no token. Changing the destination does not reuse its old token." />}
    <Action label={busy ? 'Saving…' : 'Save and use ntfy'} primary disabled={busy || !server.trim() || !topic.trim()} onPress={() => {
      void onSave({ server: server.trim(), topic: topic.trim(), ...(replaceToken || !sameDestination ? { token } : {}) }).then(ok => { if (ok) setToken(''); });
    }} />
    {settings.ntfy ? reset ? <><Copy>This removes this pairing’s saved destination and access token. {settings.serverPublisherAvailable ? 'Future ntfy alerts use the controller’s existing publisher.' : 'Normal alerts will be selected because this controller has no existing ntfy publisher.'} Other pairings are unchanged.</Copy><Action label="Remove own setup" disabled={busy} onPress={() => { void onSave(null); }} /><Action label="Keep own setup" disabled={busy} onPress={() => setReset(false)} /></> : <Action label="Use controller’s existing setup" disabled={busy} onPress={() => setReset(true)} /> : null}
  </View>;
}
