import { useState } from 'react';
import { Linking, Platform, ScrollView, View } from 'react-native';
import { EditorSheet } from '@/components/devices/editor-sheet';
import { Action, Choices, Copy, Field, settingsStyles as s } from '@/components/devices/settings-ui';
import { useDeviceConfiguration } from '@/data/configuration-context';
import { useControllerProfiles } from '@/data/controller-profiles';
import { newDevice, normalizeBaseUrl } from '@/domain/devices';
import { activePairing, listRemoteDevices, pairController, type RemoteDevice } from '@/data/controller-api';
import { controllerErrorMessage } from '@/data/controller-error';
import { useRouter } from '@/components/power/use-motion-router';
import { useOwnerAccount } from '@/data/owner-context';

export default function ConnectControllerScreen() {
  const { config, save } = useDeviceConfiguration();
  const { select } = useControllerProfiles();
  const router = useRouter();
  const owner = useOwnerAccount();
  const [id] = useState(() => `controller-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 8)}`);
  const [name, setName] = useState('');
  const [address, setAddress] = useState(owner.session?.baseUrl ?? '');
  const [code, setCode] = useState('');
  const [targets, setTargets] = useState<RemoteDevice[] | null>(null);
  const [target, setTarget] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  let url = ''; try { url = normalizeBaseUrl(address); } catch { /* Validated on submission. */ }
  const mismatch = Platform.OS === 'web' && !!url && new URL(url).origin !== window.location.origin;
  const ownsConnection = owner.session?.baseUrl === url;
  async function connect() {
    if (!config || busy) return;
    setBusy(true); setError('');
    try {
      const baseUrl = normalizeBaseUrl(address);
      if (!name.trim() || name.trim().length > 64) throw new Error('Enter a profile name of 1 to 64 characters.');
      if (!baseUrl.startsWith('https://')) throw new Error('Use the controller’s private HTTPS app address.');
      if (mismatch) throw new Error('Open this controller’s app address before pairing. Your code has not been sent.');
      const duplicate = config.connections.find(connection => connection.baseUrl === baseUrl && connection.controllerId !== id);
      if (duplicate) throw new Error('This controller is already saved. Choose it from Controller profiles, then pair it there.');
      const existing = config.devices.find(device => device.id === id);
      await save({ ...(existing ?? { ...newDevice(id), controllerId: id, controller: { availability: 'unknown', sendsWakePackets: false, wakeInstructions: '' } }), name: name.trim() }, baseUrl);
      const pairing = await activePairing(id, baseUrl) ?? await pairController(id, baseUrl, code);
      setCode('');
      const machines = (await listRemoteDevices(pairing)).filter(machine => machine.kind === 'controller');
      if (!machines.length) throw new Error('The controller has no controller target configured. Check its setup, then retry.');
      setTargets(machines);
    } catch (cause) { setError(controllerErrorMessage(cause, cause instanceof Error && cause.name !== 'SyntaxError' ? cause.message : 'Could not connect. Check Tailscale, the address, and a fresh pairing code.')); }
    finally { setBusy(false); }
  }
  async function finish() {
    const device = config?.devices.find(item => item.id === id);
    if (!device || !target || busy) return;
    setBusy(true); setError('');
    try { await save({ ...device, remoteId: target }, url); await select(id); router.replace('/'); }
    catch (cause) { setError(cause instanceof Error ? cause.message : 'Could not save this profile. Retry.'); }
    finally { setBusy(false); }
  }
  return <EditorSheet title="Connect a controller" busy={busy}><ScrollView contentContainerStyle={s.editorBody} keyboardShouldPersistTaps="handled">
    {targets ? <><Copy>Paired successfully. Choose which target represents the controller itself.</Copy><Choices label="Controller target" value={target} options={targets.map(machine => ({ value: machine.id, label: machine.hostname || machine.id }))} onChange={setTarget} disabled={busy} /></> : <>
      <Copy>Use the private HTTPS app address and an eight-digit code generated on your controller. This authorizes this browser to control its devices.</Copy>
      <Field label="Profile name" required value={name} editable={!busy} onChangeText={setName} placeholder="Home server" maxLength={64} />
      <Field label="Controller app address" required value={address} editable={!busy} onChangeText={setAddress} placeholder="https://controller.example.ts.net:8444" keyboardType="url" />
      {mismatch ? <><Copy>This controller uses another app address. Open it there to keep pairing and terminal access on the same private origin.</Copy><Action label="Open controller app" onPress={() => { void Linking.openURL(`${url}/connect`); }} /></> : null}
      {!ownsConnection ? <Field label="Pairing code" required value={code} editable={!busy} onChangeText={setCode} keyboardType="number-pad" maxLength={8} hint="Codes expire after two minutes. Existing pairing can be reused when retrying." /> : <Copy>Your owner sign-in authorizes this controller. No additional pairing code is needed.</Copy>}
    </>}
    {error ? <Copy error>{error}</Copy> : null}
    <Action label="Choose a saved profile" disabled={busy} onPress={() => router.replace('/profiles')} />
  </ScrollView><View style={s.footer}><View style={{ flex: 1 }}><Action label={busy ? 'Connecting…' : targets ? 'Open workspace' : ownsConnection ? 'Choose controller target' : 'Pair controller'} primary disabled={busy || !config || (targets ? !target : !name.trim() || !url || mismatch || (!ownsConnection && !config.devices.some(device => device.id === id) && !/^\d{8}$/.test(code)))} onPress={() => { void (targets ? finish() : connect()); }} /></View></View></EditorSheet>;
}
