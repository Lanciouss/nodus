import { useState } from 'react';
import { Text } from '@/components/premium/text';
import { Platform, ScrollView, View } from 'react-native';
import { ScreenShell } from '@/components/power/screen-shell';
import { useRouter } from '@/components/power/use-motion-router';
import { Action, Copy, Field, Heading, settingsStyles as s } from '@/components/devices/settings-ui';
import { BinarySwitch } from '@/components/devices/binary-switch';
import { ConfirmationDialog } from '@/components/devices/confirmation-dialog';
import { PowerLogo } from '@/components/power/power-logo';
import { useDeviceConfiguration } from '@/data/configuration-context';
import { useOwnerAccount } from '@/data/owner-context';
import { usePowerTheme } from '@/theme/theme-context';
import { useUIPreferences } from '@/theme/ui-preferences';
import { emptyConfiguration } from '@/domain/devices';
import { tokens as t } from '@/theme/tokens';

export default function AccountScreen() {
  const owner = useOwnerAccount(), { config } = useDeviceConfiguration(), { themeName, theme } = usePowerTheme(), { preferences } = useUIPreferences(), router = useRouter();
  const [username, setUsername] = useState(''), [password, setPassword] = useState(''), [code, setCode] = useState('');
  const [deviceName, setDeviceName] = useState(() => Platform.OS === 'web' && typeof navigator !== 'undefined' && /iPhone|iPad/i.test(navigator.userAgent) ? 'My iPhone' : 'Web browser'), [importDevices, setImportDevices] = useState(true);
  const [busy, setBusy] = useState(false), [error, setError] = useState(''), [notice, setNotice] = useState('');
  const [removing, setRemoving] = useState<{ id: string; name: string } | null>(null);
  const [panel, setPanel] = useState<'sessions' | 'help' | null>(null);
  const setup = !owner.configured;
  async function submit() {
    if (busy) return;
    setError(''); setNotice('');
    if (!/^[a-zA-Z0-9][a-zA-Z0-9_.-]{0,63}$/.test(username)) { setError('Use a username of 1–64 letters, numbers, dots, dashes or underscores.'); return; }
    if (password.length < 15 || password.length > 128) { setError('Use a password of 15–128 characters.'); return; }
    if (!deviceName.trim()) { setError('Name this sign-in, such as My iPhone.'); return; }
    if (setup && !/^\d{8}$/.test(code)) { setError('Enter a fresh eight-digit controller code.'); return; }
    setBusy(true);
    try {
      await owner.signIn({ username, password, deviceName: deviceName.trim() }, setup ? { code, configuration: importDevices && config ? config : emptyConfiguration(), presentation: { themeName, contrast: preferences.contrast, reduceMotion: preferences.reduceMotion, fluidBackground: preferences.fluidBackground } } : undefined);
      setPassword(''); setCode(''); setNotice('Signed in. Your workspace is shared with your other signed-in clients.');
    } catch (cause) { setPassword(''); setError(cause instanceof Error ? cause.message : 'Could not sign in. Retry.'); }
    finally { setBusy(false); }
  }
  async function remove() {
    if (!removing || busy) return;
    setBusy(true); setError('');
    try { await owner.revoke(removing.id); setNotice('Sign-in revoked. Any shell using it will close when the gateway checks its access.'); setRemoving(null); }
    catch (cause) { setError(cause instanceof Error ? cause.message : 'Could not revoke this sign-in. Retry.'); }
    finally { setBusy(false); }
  }
  return <ScreenShell headerTitle="Account" hideHeaderLogo showBottomNav={!!owner.session}><ScrollView keyboardShouldPersistTaps="handled" contentContainerStyle={[s.page, { maxWidth: 560, gap: t.space.lg }]}>
    <Action label="Back to settings" disabled={busy} onPress={() => { if (router.canGoBack()) router.back(); else router.replace('/settings'); }} />
    {!owner.ready ? <Copy status>Checking your account…</Copy> : !owner.supported || Platform.OS !== 'web' ? <><Heading small>Account sync is unavailable</Heading><Copy error>{owner.error ?? 'Update this controller before setting up its owner account. Existing pairings are kept.'}</Copy><Action label="Retry connection" disabled={busy} onPress={() => { void owner.refresh(); }} /></> : owner.session ? <>
      <Heading small>{owner.session.username}</Heading>
      <Copy status>{owner.syncing ? 'Saving workspace…' : owner.document ? 'Devices and appearance sync across your signed-in clients.' : 'Loading your shared workspace…'}</Copy>
      {owner.error ? <Copy error>{owner.error}</Copy> : null}
      {notice ? <Copy status>{notice}</Copy> : null}
      {error ? <Copy error>{error}</Copy> : null}
      <Action label="Open workspace" primary disabled={busy || !owner.document} onPress={() => router.replace('/profiles')} />
      <Action label="Refresh workspace" disabled={busy || owner.syncing} onPress={() => { void owner.refresh(); }} />
      <Action label={`Signed-in devices · ${owner.document?.sessions.length ?? 0}`} disabled={!owner.document || busy} onPress={() => setPanel('sessions')} />
      <Action label="Account help" onPress={() => setPanel('help')} />
    </> : <>
      <View style={{ alignSelf: 'center' }}><PowerLogo size={56} /></View>
      <Heading>{setup ? 'Your private workspace' : 'Welcome back'}</Heading>
      <Copy>{setup ? 'One owner account for this controller and its devices. Existing paired apps keep their access until revoked.' : 'Sign in to restore the same devices and controls on this client.'}</Copy>
      <Field label="Username" required value={username} onChangeText={setUsername} editable={!busy} maxLength={64} autoComplete="username" textContentType="username" />
      <Field label="Password" required value={password} onChangeText={setPassword} editable={!busy} maxLength={128} secureTextEntry autoComplete={setup ? 'new-password' : 'current-password'} textContentType={setup ? 'newPassword' : 'password'} hint="15–128 characters. Spaces are allowed." />
      <Field label="Device name" required value={deviceName} onChangeText={setDeviceName} editable={!busy} maxLength={64} placeholder="My iPhone or desktop browser" />
      {setup ? <>
        <Field label="Controller code" required value={code} onChangeText={setCode} editable={!busy} keyboardType="number-pad" maxLength={8} hint="A fresh code from your controller, valid for two minutes." />
        {config?.devices.length ? <BinarySwitch showLabel label="Import this client’s saved devices" value={importDevices} onChange={setImportDevices} disabled={busy} /> : <Copy>Your workspace starts empty. Add your controller and its configured laptop after creating the account.</Copy>}
      </> : null}
      {error || owner.error ? <Copy error>{error || owner.error}</Copy> : null}
      <Action label={busy ? setup ? 'Creating account…' : 'Signing in…' : setup ? 'Create owner account' : 'Sign in'} primary disabled={busy} onPress={() => { void submit(); }} />
      <Action label="Help with sign-in" disabled={busy} onPress={() => setPanel('help')} />
    </>}
  </ScrollView><ConfirmationDialog visible={!!panel} title={removing ? removing.id === owner.session?.tokenId ? 'Sign out of this client?' : 'Revoke this sign-in?' : panel === 'sessions' ? 'Signed-in devices' : 'Account help'} busy={busy} onClose={() => { if (!busy) { if (removing) setRemoving(null); else setPanel(null); } }} footer={removing ? <><Action label="Keep access" disabled={busy} onPress={() => setRemoving(null)} /><Action label={busy ? 'Revoking…' : 'Revoke access'} danger disabled={busy} onPress={() => { void remove(); }} /></> : <Action label="Done" onPress={() => setPanel(null)} />}>
    {removing ? <Copy>{removing.name} will lose account access. Its shells close after the gateway’s next access check. Commands already sent and detached jobs are not undone.</Copy> : panel === 'sessions' ? <View style={{ gap: t.space.md }}>
      <Copy>Revoke a lost device here. Apps paired before accounts remain authorized until you revoke them too.</Copy>
      {owner.document?.sessions.map(item => <View key={item.id} style={[s.panel, { gap: t.space.sm, borderColor: theme.border, backgroundColor: theme.surfaceLow }]}>
        <Heading small align="left">{item.name}{item.current ? ' · This client' : ''}</Heading>
        <Copy>{item.createdAt ? `Signed in ${new Date(item.createdAt * 1000).toLocaleDateString()}` : 'Legacy pairing'}{item.expiresAt ? ` · Expires ${new Date(item.expiresAt * 1000).toLocaleDateString()}` : ''}</Copy>
        <Action label={item.current ? 'Sign out' : 'Revoke access'} danger disabled={busy} onPress={() => setRemoving({ id: item.id, name: item.name })} />
      </View>)}
    </View> : <View style={{ gap: t.space.lg }}>
      <Heading small align="left">Create the first owner</Heading>
      <Copy>Generate a fresh code on the controller, then enter it with your chosen username and password.</Copy>
      <Text selectable style={[t.type.mono, { color: theme.text }]}>sudo python3 /usr/local/lib/power-control-api/api.py pair</Text>
      <Heading small align="left">Recover your password</Heading>
      <Copy>Run this locally on the controller. It prompts for a new password and signs out account sessions. Existing legacy pairings stay authorized until revoked separately.</Copy>
      <Text selectable style={[t.type.mono, { color: theme.text }]}>sudo python3 /usr/local/lib/power-control-api/api.py reset-owner-password</Text>
      <Copy>Sign-ins last up to 30 days. Each controller owns its account; other controller addresses need their own sign-in. SSH keys and account passwords never sync to other clients.</Copy>
    </View>}
  </ConfirmationDialog></ScreenShell>;
}
