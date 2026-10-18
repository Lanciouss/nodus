import { Text } from '@/components/premium/text';
import { tokens as designTokens } from '@/theme/tokens';
import { useState } from 'react';
import { useLocalSearchParams } from 'expo-router';
import { useRouter } from '@/components/power/use-motion-router';
import { ScrollView, StyleSheet, View } from 'react-native';
import { Action, ConfigurationGate, Copy, settingsStyles as styles } from '@/components/devices/settings-ui';
import { ConfirmationDialog } from '@/components/devices/confirmation-dialog';
import { DeviceLivePanel } from '@/components/devices/device-live-panel';
import { ScreenShell } from '@/components/power/screen-shell';
import { useDeviceConfiguration } from '@/data/configuration-context';
import { availabilityLabels, dependentDevices } from '@/domain/devices';
import { usePowerTheme } from '@/theme/theme-context';
import { useRemoteDevice } from '@/data/use-remote-device';
import { activePairing } from '@/data/controller-api';
import { IconButton } from '@/components/workspace/icon-button';

export default function DeviceDetailScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const { config, remove } = useDeviceConfiguration();
  const router = useRouter();
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [confirming, setConfirming] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const device = config?.devices.find((item) => item.id === id);
  const dependencies = config && device ? dependentDevices(config, device.id) : [];
  const controller = config?.devices.find((item) => item.id === device?.controllerId);
  const sender = device?.wake.method === 'wol' ? config?.devices.find((item) => device.wake.method === 'wol' && item.id === device.wake.senderId) : null;
  const remote = useRemoteDevice(config ?? null, device);
  async function confirmRemove() {
    if (!device || busy) return;
    setBusy(true); setError(null);
    try {
      const apiUrl = config?.connections.find((item) => item.controllerId === device.id)?.baseUrl;
      if (device.controller && apiUrl && await activePairing(device.id, apiUrl)) {
        throw new Error('Disconnect this phone from the controller before removing it.');
      }
      await remove(device); router.replace('/');
    }
    catch (cause) { setError(cause instanceof Error ? cause.message : 'Could not remove this device. Retry.'); }
    finally { setBusy(false); }
  }
  return <ScreenShell headerTitle={device?.name ?? 'Device'} hideHeaderLogo headerAction={device ? <IconButton label="Device settings" icon="settings" onPress={() => { setConfirming(false); setSettingsOpen(true); }} /> : undefined}><ConfigurationGate><ScrollView contentContainerStyle={[styles.page, { gap: designTokens.space.lg, paddingTop: designTokens.space.sm, paddingBottom: designTokens.space.xxl }]} showsVerticalScrollIndicator={false}>
    {device ? <>
      {config ? <DeviceLivePanel config={config} device={device} remote={remote} /> : null}
      {!remote.status ? <Action label="Terminal" onPress={() => router.push({ pathname: '/devices/terminal', params: { id: device.id } })} /> : null}
      <ConfirmationDialog visible={settingsOpen} busy={busy} title={confirming ? `Remove ${device.name}?` : 'Device settings'} subtitle={confirming ? undefined : device.name} onClose={() => setSettingsOpen(false)} footer={confirming ? <>
        <Action label={busy ? 'Removing…' : 'Remove from app'} danger disabled={busy} onPress={() => { void confirmRemove(); }} />
        <Action label="Keep device" disabled={busy} onPress={() => setConfirming(false)} />
      </> : <Action label="Done" onPress={() => setSettingsOpen(false)} />}>
        {confirming ? <>
          <Copy>This removes the device from this app. It does not shut down the machine or change saved schedules.</Copy>
          {error ? <Copy error>{error}</Copy> : null}
        </> : <>
        <View style={{ gap: designTokens.space.md }}>
        <InfoLine label="Reference address" value={device.host || 'Not set'} />
        <InfoLine label="Controller" value={controller?.name ?? 'Not selected'} />
        <InfoLine label="Controller target" value={device.remoteId || 'Not selected'} />
        {device.controller ? <InfoLine label="Availability" value={availabilityLabels[device.controller.availability]} /> : null}
        {device.controller?.availability === 'independent-wake' ? <InfoLine label="Wake separately" value={device.controller.wakeInstructions} /> : null}
        {device.controller ? <InfoLine label="API" value={config?.connections.find((item) => item.controllerId === device.id)?.baseUrl || 'Not set'} /> : null}
        <InfoLine label="Wake method" value={device.wake.method === 'wol' ? `Wake-on-LAN via ${sender?.name ?? 'unknown sender'}` : device.wake.method === 'rtc' ? 'Scheduled RTC alarm' : 'Not set'} />
        </View>
        {device.wake.method === 'wol' ? <Copy>Wake schedules run on {sender?.name}. Shutdown schedules run on this device.</Copy> : null}
          <View style={{ flexDirection: 'row', gap: designTokens.space.sm }}>
            <View style={{ flex: 1 }}><Action label="Edit device" onPress={() => { setSettingsOpen(false); router.push({ pathname: '/devices/edit', params: { id: device.id } }); }} /></View>
            {device.controller ? <View style={{ flex: 1 }}><Action label="Pair this phone" onPress={() => { setSettingsOpen(false); router.push({ pathname: '/devices/pair', params: { id: device.id } }); }} /></View> : null}
          </View>
          {dependencies.length ? <Copy>Used by {dependencies.map(item => item.name).join(', ')}. Reassign those devices before removal.</Copy> : null}
          <Action label="Remove device" danger disabled={dependencies.length > 0} onPress={() => { setError(null); setConfirming(true); }} />
        </>}
      </ConfirmationDialog>
    </> : <Copy>This device is no longer in your settings.</Copy>}
  </ScrollView></ConfigurationGate></ScreenShell>;
}

function InfoLine({ label, value }: { label: string; value: string }) {
  const { theme } = usePowerTheme();
  return <View style={localStyles.infoLine}>
    <Text style={[localStyles.infoLabel, { color: theme.textSecondary }]}>{label}</Text>
    <Text selectable style={[localStyles.infoValue, { color: theme.text }]}>{value}</Text>
  </View>;
}

const localStyles = StyleSheet.create({
  notice: { borderWidth: StyleSheet.hairlineWidth, borderRadius: designTokens.radius.input, padding: designTokens.space.lg, gap: designTokens.space.sm },
  section: { gap: designTokens.space.md, paddingTop: designTokens.space.xs },
  infoLine: { flexDirection: 'row', alignItems: 'flex-start', gap: designTokens.space.md, paddingVertical: designTokens.space.xs },
  infoLabel: { ...designTokens.type.subhead, flex: 1, minWidth: 0 },
  infoValue: { ...designTokens.type.callout, flex: 1.3, minWidth: 0, textAlign: 'right' },
});
