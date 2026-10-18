import { useEffect, useRef, useState } from 'react';
import { useRouter } from '@/components/power/use-motion-router';
import { KeyboardAvoidingView, Platform, ScrollView, View } from 'react-native';
import { Action, Choices, Copy, Field, Heading, settingsStyles as styles } from '@/components/devices/settings-ui';
import { useDeviceConfiguration } from '@/data/configuration-context';
import { Disclosure } from './disclosure';
import { Availability, availabilityLabels, Device, emptyConfiguration, newDevice } from '@/domain/devices';
import { activePairing, listRemoteDevices, readRemoteStatus, RemoteDevice, RemoteStatus } from '@/data/controller-api';
import { useEditorGuard } from './editor-sheet';
import { usePowerTheme } from '@/theme/theme-context';

export function DeviceForm({ device }: { device?: Device }) {
  const { theme } = usePowerTheme();
  const { config, save } = useDeviceConfiguration();
  const router = useRouter();
  const scroll = useRef<ScrollView>(null);
  const [draft, setDraft] = useState(() => {
    if (device) return device;
    const initial = newDevice(`device-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`);
    return config?.devices.length ? initial : {
      ...initial,
      controllerId: initial.id,
      controller: { availability: 'unknown' as const, wakeInstructions: '', sendsWakePackets: false },
    };
  });
  const [baseUrl, setBaseUrl] = useState(() => config?.connections.find((item) => item.controllerId === draft.id)?.baseUrl ?? '');
  const [port, setPort] = useState(String(draft.wake.method === 'wol' ? draft.wake.port : 9));
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const initial = useRef({ draft: JSON.stringify(draft), baseUrl, port });
  const [targetsLoading, setTargetsLoading] = useState(false);
  const [targetsError, setTargetsError] = useState<string | null>(null);
  const [remoteTargets, setRemoteTargets] = useState<RemoteDevice[]>([]);
  const [bridgeWake, setBridgeWake] = useState<RemoteStatus['wakeConfiguration']>();
  const activeConfig = config ?? emptyConfiguration();
  const controllers = activeConfig.devices.filter((item) => item.controller && item.id !== draft.id);
  const senders = controllers.filter((item) => item.controller?.sendsWakePackets);
  const selectedController = activeConfig.devices.find((item) => item.id === draft.controllerId);
  const pairingControllerId = draft.controller ? draft.id : selectedController?.id;
  const pairingUrl = draft.controller ? activeConfig.connections.find((item) => item.controllerId === draft.id)?.baseUrl : activeConfig.connections.find((item) => item.controllerId === selectedController?.id)?.baseUrl;
  useEffect(() => {
    let active = true;
    setRemoteTargets([]);
    setTargetsError(null);
    if (pairingControllerId && pairingUrl) {
      setTargetsLoading(true);
      void activePairing(pairingControllerId, pairingUrl).then((pairing) => pairing ? listRemoteDevices(pairing) : []).then((targets) => {
        if (active) setRemoteTargets(targets);
      }).catch(() => { if (active) { setRemoteTargets([]); setTargetsError('Could not load controller targets. Check Tailscale, then reopen this editor to retry.'); } })
        .finally(() => { if (active) setTargetsLoading(false); });
    } else setTargetsLoading(false);
    return () => { active = false; };
  }, [pairingControllerId, pairingUrl]);
  useEffect(() => {
    let active = true;
    setBridgeWake(undefined);
    if (pairingControllerId && pairingUrl && draft.remoteId) {
      void activePairing(pairingControllerId, pairingUrl)
        .then((pairing) => pairing ? readRemoteStatus(pairing, draft.remoteId!) : null)
        .then((status) => { if (active) setBridgeWake(status?.wakeConfiguration); })
        .catch(() => { if (active) setBridgeWake(undefined); });
    }
    return () => { active = false; };
  }, [pairingControllerId, pairingUrl, draft.remoteId]);
  function patch(value: Partial<Device>) { setError(null); setDraft((current) => ({ ...current, ...value })); }
  function leave() { router.replace(device ? { pathname: '/devices/detail', params: { id: device.id } } : '/'); }
  const requestLeave = useEditorGuard({ dirty: initial.current.draft !== JSON.stringify(draft) || initial.current.baseUrl !== baseUrl || initial.current.port !== port, busy: saving, leave });
  if (!config) return null;
  async function submit() {
    if (saving) return;
    setSaving(true); setError(null);
    try {
      await save({ ...draft, wake: draft.wake.method === 'wol' ? { ...draft.wake, port: /^\d+$/.test(port) ? Number(port) : NaN } : draft.wake }, baseUrl);
      router.replace({ pathname: '/devices/detail', params: { id: draft.id } });
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Could not save this device. Your draft is still here. Retry.');
      scroll.current?.scrollTo({ y: 0, animated: false });
    } finally { setSaving(false); }
  }
  return <KeyboardAvoidingView style={{ flex: 1 }} behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
    <ScrollView ref={scroll} testID="editor-body-scroll" keyboardShouldPersistTaps="handled" contentContainerStyle={styles.editorBody}>
      {error && !/device name|API address|MAC address|broadcast address|UDP port/i.test(error) ? <Copy error>{error}</Copy> : null}
      <Field editable={!saving} label="Device name" required error={error?.includes('device name') ? error : undefined} value={draft.name} maxLength={64} onChangeText={(name) => patch({ name })} />
      <Disclosure label="Reference address (optional)" initiallyOpen={!!draft.host}><Field editable={!saving} label="Hostname or IP address" hint="Optional reference label. This does not change where the controller sends power commands; choose a Controller target below." value={draft.host} onChangeText={(host) => patch({ host })} /></Disclosure>
      <View style={styles.group}>
        <Heading small align="left">Controller</Heading>
        <Copy>A controller handles requests for your other devices. One that stays on works best.</Copy>
        <Choices disabled={saving} label="This device is a controller" value={draft.controller ? 'yes' : 'no'} options={[{ value: 'no', label: 'No' }, { value: 'yes', label: 'Yes' }]}
          onChange={(value) => patch(value === 'yes' ? { controllerId: draft.id, controller: { availability: 'unknown', wakeInstructions: '', sendsWakePackets: false } } : { controllerId: null, controller: null })} />
        {draft.controller ? <>
          <Disclosure label="Controller availability" initiallyOpen={!!device}><Choices<Availability> disabled={saving} label="Availability" value={draft.controller.availability} options={(Object.keys(availabilityLabels) as Availability[]).map((value) => ({ value, label: availabilityLabels[value] }))}
            onChange={(availability) => patch({ controller: { ...draft.controller!, availability } })} />
          {draft.controller.availability === 'independent-wake' ? <Field editable={!saving} label="How do you wake it?" hint="For example, another service or a physical power switch. The app will not operate that service automatically." multiline maxLength={300} value={draft.controller.wakeInstructions} onChangeText={(wakeInstructions) => patch({ controller: { ...draft.controller!, wakeInstructions } })} /> : null}
          {draft.controller.availability === 'scheduled' ? <Copy>Remote controls work only while this controller is reachable. A saved RTC alarm can wake it at its scheduled time.</Copy> : null}
          </Disclosure>
          <Field editable={!saving} label="Controller API address" error={error?.includes('API address') ? error : undefined} hint="Private HTTPS address. For a Home Screen app, use the same address you opened it from. Save, then pair on the device page." keyboardType="url" value={baseUrl} onChangeText={value => { setBaseUrl(value); setError(null); }} />
          <Choices disabled={saving} label="Can send wake packets" value={draft.controller.sendsWakePackets ? 'yes' : 'no'} options={[{ value: 'no', label: 'No' }, { value: 'yes', label: 'Yes' }]}
            onChange={(value) => patch({ controller: { ...draft.controller!, sendsWakePackets: value === 'yes' } })} />
          <Copy>The agent must confirm wake support.</Copy>
        </> : <>
          <Choices disabled={saving} label="Controller device" value={draft.controllerId ?? ''} options={[{ value: '', label: 'Choose later' }, ...controllers.map((item) => ({ value: item.id, label: item.name }))]} onChange={(value) => patch({ controllerId: value || null })} />
          {!controllers.length ? <Copy>Add a controller device to route requests over your private network or Tailscale.</Copy> : null}
          {selectedController?.controller?.availability !== 'always-on' && selectedController ? <Copy>{selectedController.name} must be reachable to handle requests.</Copy> : null}
        </>}
      </View>
      <View style={styles.group}>
        <Heading small align="left">Controller target</Heading>
        <Copy>Choose which machine this device represents after pairing its controller. Nothing is selected automatically.</Copy>
        {targetsLoading ? <Copy status>Loading controller targets…</Copy> : targetsError ? <Copy error>{targetsError}</Copy> : null}
        <Choices disabled={saving} label="Managed machine" value={draft.remoteId ?? ''} options={[
          { value: '', label: 'Choose after pairing' },
          ...remoteTargets.filter((target) => target.kind === (draft.controller ? 'controller' : 'managed')).map((target) => ({ value: target.id, label: target.hostname ? `${target.hostname} (${target.id})` : target.id })),
          ...(draft.remoteId && !remoteTargets.some((target) => target.id === draft.remoteId) ? [{ value: draft.remoteId, label: `Saved target (${draft.remoteId})` }] : []),
        ]} onChange={(remoteId) => patch({ remoteId })} />
      </View>
      <Disclosure label="Wake settings" initiallyOpen={draft.wake.method !== 'none'}>
        <Heading small align="left">Wake method</Heading>
        <Choices disabled={saving} label="Wake this device with" value={draft.wake.method} options={[{ value: 'none', label: 'Set up later' }, { value: 'wol', label: 'Wake-on-LAN' }, { value: 'rtc', label: 'RTC alarm' }]}
          onChange={(method) => patch({ wake: method === 'wol' ? { method, senderId: senders[0]?.id ?? '', mac: '', broadcast: '255.255.255.255', port: 9 } : { method } })} />
        {draft.wake.method === 'wol' ? <>
          <Choices disabled={saving} label="Wake sender" value={draft.wake.senderId} options={[{ value: '', label: 'Select a sender' }, ...senders.map((item) => ({ value: item.id, label: item.name }))]}
            onChange={(senderId) => { if (draft.wake.method === 'wol') patch({ wake: { ...draft.wake, senderId } }); }} />
          <Copy>The sender must be online and able to reach the target’s wired network. A sent packet does not confirm that the device woke.</Copy>
          {bridgeWake ? <Copy>The current bridge uses {bridgeWake.mac}, broadcast {bridgeWake.broadcast}, port {bridgeWake.port}. Enter these same values. Changing app settings does not reconfigure the bridge.</Copy> : <Copy>The controller’s existing bridge owns the wake settings. Pair it and choose its target to see the required values.</Copy>}
          <Field editable={!saving} label="Wired MAC address" required error={error?.includes('MAC address') ? error : undefined} value={draft.wake.mac} onChangeText={(mac) => { if (draft.wake.method === 'wol') patch({ wake: { ...draft.wake, mac: mac.trim().replace(/-/g, ':').toUpperCase() } }); }} />
          <Field editable={!saving} label="Broadcast address" required error={error?.includes('broadcast address') ? error : undefined} value={draft.wake.broadcast} onChangeText={(broadcast) => { if (draft.wake.method === 'wol') patch({ wake: { ...draft.wake, broadcast } }); }} />
          <Field editable={!saving} label="UDP port" required error={error?.includes('UDP port') ? error : undefined} keyboardType="number-pad" value={port} onChangeText={value => { setPort(value); setError(null); }} />
        </> : draft.wake.method === 'rtc' ? <Copy>An RTC alarm wakes supported hardware at a scheduled time. It does not provide Wake now.</Copy> : null}
      </Disclosure>
      <Copy>Power controls appear only after this device is paired and linked to a controller target.</Copy>
    </ScrollView>
    <View style={[styles.footer, { backgroundColor: theme.surface, borderColor: theme.border }]}>
      <View style={{ flex: 1 }}><Action label="Cancel" onPress={requestLeave} disabled={saving} /></View>
      <View style={{ flex: 2 }}><Action label={saving ? 'Saving…' : 'Save device'} onPress={() => { void submit(); }} primary disabled={saving} /></View>
    </View>
  </KeyboardAvoidingView>;
}
