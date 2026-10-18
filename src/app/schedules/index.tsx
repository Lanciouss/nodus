import { Text } from '@/components/premium/text';
import { useRouter } from '@/components/power/use-motion-router';
import { Pressable, ScrollView, View } from 'react-native';
import { Action, ConfigurationGate, Copy, Heading, settingsStyles as styles } from '@/components/devices/settings-ui';
import { ScreenShell } from '@/components/power/screen-shell';
import { useDeviceConfiguration } from '@/data/configuration-context';
import { useRemoteDevice } from '@/data/use-remote-device';
import { Configuration, Device } from '@/domain/devices';
import { ScheduleSummary } from '@/components/devices/schedule-summary';
import { Surface } from '@/components/premium/primitives';
import { OsLogo } from '@/components/power/os-logo';
import { tokens as t } from '@/theme/tokens';
import { usePowerTheme } from '@/theme/theme-context';
import { UiIcon } from '@/components/power/ui-icon';
import { profileConfiguration, useControllerProfiles } from '@/data/controller-profiles';

export default function SchedulesScreen() {
  const { config } = useDeviceConfiguration();
  const { selectedId } = useControllerProfiles();
  const router = useRouter();
  return <ScreenShell><ConfigurationGate><ScrollView contentContainerStyle={styles.page} showsVerticalScrollIndicator={false}>
    {!config?.devices.length ? <View style={styles.group}>
      <Heading small>No devices yet</Heading>
      <Copy>Add a controller before setting up schedules.</Copy>
      <Action label="Add device" primary onPress={() => router.push('/devices/add')} />
    </View> : profileConfiguration(config, selectedId).devices.map((device) => <DeviceSchedules key={device.id} config={config} device={device} />)}
  </ScrollView></ConfigurationGate></ScreenShell>;
}

function DeviceSchedules({ config, device }: { config: Configuration; device: Device }) {
  const router = useRouter();
  const { theme } = usePowerTheme();
  const { status, error, loading, refresh } = useRemoteDevice(config, device);
  return <View style={{ gap: t.space.sm, marginBottom: t.space.sm }}>
    <Pressable accessibilityRole="button" accessibilityLabel={`Open ${device.name}`} onPress={() => router.push({ pathname: '/devices/detail', params: { id: device.id } })}
      style={({ pressed }) => ({ minHeight: 48, paddingHorizontal: t.space.md, borderRadius: t.radius.input, flexDirection: 'row', gap: t.space.sm, alignItems: 'center', cursor: 'pointer', transform: [{ scale: pressed ? .99 : 1 }] })}>
      <OsLogo osId={status?.os?.id} idLike={status?.os?.idLike} size={t.size.icon} />
      <Text style={[t.type.headline, { flex: 1, minWidth: 0, color: theme.text, textAlign: 'left' }]}>{device.name}</Text><UiIcon name="next" color={theme.textSecondary} size={18} />
    </Pressable>
    <Surface style={{ padding: 0, gap: 0 }}>
    {status && error ? <View style={{ padding: t.space.md }}><Copy error>{error} Displayed settings are last-known.</Copy></View> : null}
    {status ? (['boot', 'shutdown'] as const).map(kind => <View key={kind}><ScheduleSummary inset id={device.id} kind={kind} schedule={status.schedules[kind]}
      stale={!!error || status.reachability === 'unavailable' && status.schedules[kind]?.owner === 'device'} />
      {kind === 'boot' ? <View style={{ height: 1, marginLeft: t.space.md + t.size.icon + t.space.sm, marginRight: t.space.md, backgroundColor: theme.border }} /> : null}</View>)
      : <Copy error={!!error} status={loading}>{error ?? (loading ? 'Loading saved schedules…' : 'Connect this device to read its schedules.')}</Copy>}
    {error ? <Action label={loading ? 'Refreshing…' : 'Retry refresh'} disabled={loading} onPress={() => { void refresh(); }} /> : null}
    </Surface>
  </View>;
}
