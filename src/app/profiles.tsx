import { useState } from 'react';
import { Linking, Platform, ScrollView, View } from 'react-native';
import { ScreenShell } from '@/components/power/screen-shell';
import { Action, Copy, Heading, settingsStyles as s } from '@/components/devices/settings-ui';
import { useDeviceConfiguration } from '@/data/configuration-context';
import { useControllerProfiles } from '@/data/controller-profiles';
import { useRouter } from '@/components/power/use-motion-router';
import { Surface } from '@/components/premium/primitives';
import { useOwnerAccount } from '@/data/owner-context';

export default function ProfilesScreen() {
  const { config } = useDeviceConfiguration();
  const owner = useOwnerAccount();
  const { selectedId, select, error: restoreError } = useControllerProfiles();
  const router = useRouter();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  async function choose(id: string | null) {
    setBusy(true); setError('');
    try { await select(id); router.replace(id ? '/' : '/welcome'); }
    catch (cause) { setError(cause instanceof Error ? cause.message : 'Could not switch profiles. Try again.'); }
    finally { setBusy(false); }
  }
  return <ScreenShell showBottomNav={!!selectedId}><ScrollView contentContainerStyle={s.page}>
    <Copy>Choose the controller whose devices you want to manage. Each controller address needs its own authorization.</Copy>
    {config?.devices.filter(device => device.controller).map(device => {
      const url = config.connections.find(connection => connection.controllerId === device.id)?.baseUrl;
      const otherOrigin = Platform.OS === 'web' && !!url && new URL(url).origin !== window.location.origin;
      const accountAccess = !!owner.session && !!url && new URL(url).origin === owner.session.baseUrl;
      return <Surface key={device.id}>
      <Heading small align="left">{device.name}</Heading>
      <Copy>{config.connections.find(connection => connection.controllerId === device.id)?.baseUrl || 'No API address saved'}</Copy>
      {otherOrigin ? <Copy>Open this controller’s private address and sign in or pair there.</Copy> : null}
      <View style={s.row}><View style={{ flex: 1 }}><Action label={otherOrigin ? 'Open controller app' : selectedId === device.id ? 'Current profile' : 'Use profile'} primary={selectedId !== device.id} disabled={busy} onPress={() => { if (otherOrigin && url) void Linking.openURL(url); else void choose(device.id); }} /></View>
      {!accountAccess ? <View style={{ flex: 1 }}><Action label="Pair controller" disabled={busy} onPress={() => router.push({ pathname: '/devices/pair', params: { id: device.id } })} /></View> : null}</View>
    </Surface>; })}
    {error || restoreError ? <Copy error>{error || restoreError}</Copy> : null}
    <Action label="Connect another controller" primary disabled={busy} onPress={() => router.push('/connect')} />
    {selectedId ? <Action label="Return to welcome" disabled={busy} onPress={() => { void choose(null); }} /> : null}
  </ScrollView></ScreenShell>;
}
