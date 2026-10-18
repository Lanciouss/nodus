import { Text } from '@/components/premium/text';
import { tokens as designTokens } from '@/theme/tokens';
import { useCallback, useEffect, useRef, useState } from 'react';
import { transitionScene } from '@/components/power/use-motion-router';
import { Platform, ScrollView, View } from 'react-native';
import { Action, Copy, Heading } from '@/components/devices/settings-ui';
import { UiIcon } from '@/components/power/ui-icon';
import { usePowerTheme } from '@/theme/theme-context';
import TerminalView from '@/components/terminal/terminal-view';
import { useDeviceConfiguration } from '@/data/configuration-context';
import { activePairing, controllerFor, reportTerminalClosed } from '@/data/controller-api';
import type { StoredPairing } from '@/data/credential-store';
import { controllerErrorMessage } from '@/data/controller-error';

type Session = { pairing: StoredPairing; target: string; destination: string };
export default function TerminalSessionPanel({ deviceId: id, active, onLiveChange }: { deviceId: string; active: boolean; onLiveChange: (live: boolean) => void }) {
  const { theme } = usePowerTheme();
  const { config } = useDeviceConfiguration();
  const device = config?.devices.find(item => item.id === id);
  const [review, setReview] = useState<Session | null>(null);
  const [session, setSession] = useState<Session | null>(null);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState('');
  const version = useRef(0);
  const pendingRead = useRef<AbortController | null>(null);
  const cancelPending = useCallback(() => { version.current++; pendingRead.current?.abort(); pendingRead.current = null; }, []);
  useEffect(() => cancelPending, [id, cancelPending]);
  useEffect(() => { onLiveChange(!!session); }, [session, onLiveChange]);
  const closed = useCallback((value: string) => {
    setSession(null); setMessage(value);
    if (session) void reportTerminalClosed(session.pairing, session.target).catch(() => {});
  }, [session]);
  async function prepare() {
    if (!config || !device || busy) return;
    const attempt = ++version.current;
    setBusy(true); setMessage(''); setReview(null);
    const abort = new AbortController(); const timeout = setTimeout(() => abort.abort(), 10000);
    pendingRead.current = abort;
    try {
      const connection = controllerFor(config, device);
      if (!connection) throw new Error('Choose a controller target in Edit device first.');
      const pairing = await activePairing(connection.controller.id, connection.baseUrl);
      if (attempt !== version.current) return;
      if (!pairing) throw new Error('Pair the controller before opening a terminal.');
      if (Platform.OS === 'web' && new URL(pairing.baseUrl).origin !== window.location.origin) throw new Error('Open the app from its controller address before using Terminal.');
      const response = await fetch(`${pairing.baseUrl}/terminal/${encodeURIComponent(connection.remoteId)}/info`, {
        headers: { Authorization: `Bearer ${pairing.token}` }, signal: abort.signal, cache: 'no-store',
      });
      if (!response.ok) throw new Error(response.status === 401 ? 'Pair the controller again before using Terminal.' : response.status === 404 ? 'Terminal is not enabled for this device. Configure its SSH target on the controller first.' : 'Terminal service is unavailable. Check the controller and try again.');
      const info = await response.json();
      if (typeof info.destination !== 'string') throw new Error('The controller returned an invalid terminal configuration.');
      transitionScene(() => { if (attempt === version.current) setReview({ pairing, target: connection.remoteId, destination: info.destination }); });
    } catch (cause) { if (attempt !== version.current) return; setMessage(cause instanceof TypeError || (cause instanceof Error && cause.name === 'AbortError')
      ? controllerErrorMessage(cause, 'The controller did not answer. Check Tailscale and try again.')
      : cause instanceof Error && cause.name !== 'SyntaxError' ? cause.message : 'The controller returned an unreadable terminal response. Check its terminal service and try again.'); }
    finally { clearTimeout(timeout); if (attempt === version.current) { pendingRead.current = null; setBusy(false); } }
  }
  return <View style={{ flex: 1, minHeight: 0, gap: designTokens.space.md }}>
      <View style={{ flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', gap: designTokens.space.sm, minHeight: 44 }}>
        <View style={{ flexDirection: 'row', alignItems: 'center', gap: designTokens.space.sm, flex: 1, minWidth: 0 }}>
          <UiIcon name="terminal" color={theme.accent} />
          <Text style={{ color: theme.text, fontSize: designTokens.type.body.fontSize, lineHeight: designTokens.type.body.lineHeight, fontWeight: '600', flex: 1, minWidth: 0 }}>{session?.destination ?? device?.name ?? 'Terminal'}</Text>
        </View>
        {session ? <Action label="Disconnect" danger onPress={() => { setSession(null); setMessage('Disconnected. Commands already sent are not undone.'); }} /> : null}
      </View>
      <View style={{ flex: 1, minHeight: 0, borderRadius: designTokens.radius.card, overflow: 'hidden' }}>
        {session ? <TerminalView pairing={session.pairing} target={session.target} active={active} onClosed={closed} /> :
          <ScrollView contentContainerStyle={{ paddingTop: designTokens.space.sm }} keyboardShouldPersistTaps="handled">
            <View style={{ width: '100%', maxWidth: 540, alignSelf: 'center', padding: designTokens.space.xl, gap: designTokens.space.lg, borderRadius: designTokens.radius.card, backgroundColor: theme.surface }}>
              <UiIcon name="terminal" color={theme.accent} size={36} />
              <Heading align="left">{review ? 'Open a shell' : 'Terminal'}</Heading>
              {!device ? <Copy error>This device is no longer in your settings.</Copy> : null}
              {message ? <Copy status>{message}</Copy> : null}
              {review ? <>
                <Heading small>{review.destination}</Heading>
                <Copy>Commands run on {device?.name} with this account’s permissions. They bypass power-action confirmations.</Copy>
                <Copy>Sessions close after 5 minutes without input or 30 minutes total. Detached jobs may continue after disconnecting.</Copy>
                <Action label="Connect terminal" primary onPress={() => transitionScene(() => { setSession(review); setReview(null); })} />
                <Action label="Cancel" onPress={() => transitionScene(() => setReview(null), true)} />
              </> : device ? <>
                <Copy>Open a private SSH session on {device.name}. Review the account and destination before connecting.</Copy>
                <Action label={busy ? 'Checking terminal…' : 'Review connection'} primary disabled={busy || Platform.OS !== 'web'} onPress={() => { void prepare(); }} />
                {Platform.OS !== 'web' ? <Copy>Use the Safari Home Screen app for terminal access.</Copy> : null}
              </> : null}
            </View>
          </ScrollView>}
      </View>
    </View>;
}
