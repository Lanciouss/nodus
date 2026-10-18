import { Text } from '@/components/premium/text';
import { tokens as designTokens } from '@/theme/tokens';
import { useRouter } from '@/components/power/use-motion-router';
import { useState } from 'react';
import { Pressable, ScrollView, StyleSheet, View } from 'react-native';
import { Action, ConfigurationGate, Copy, Heading, settingsStyles as styles } from '@/components/devices/settings-ui';
import { UiIcon } from '@/components/power/ui-icon';
import { DeviceIdentity } from '@/components/power/device-identity';
import { ScreenShell } from '@/components/power/screen-shell';
import { useDeviceConfiguration } from '@/data/configuration-context';
import { useRemoteDevice } from '@/data/use-remote-device';
import { Configuration, Device } from '@/domain/devices';
import { usePowerTheme } from '@/theme/theme-context';
import { DeviceWorkspace } from '@/components/workspace/device-workspace';
import { profileConfiguration, useControllerProfiles } from '@/data/controller-profiles';

export default function DevicesScreen() {
  const router = useRouter();
  const { config } = useDeviceConfiguration();
  const { selectedId } = useControllerProfiles();
  const { theme } = usePowerTheme();
  return <ScreenShell><ConfigurationGate>{config ? <DeviceWorkspace key={selectedId} config={profileConfiguration(config, selectedId)} /> : null}</ConfigurationGate></ScreenShell>;
}

function LegacyDevicesList() {
  const router = useRouter();
  const { config } = useDeviceConfiguration();
  const { theme } = usePowerTheme();
  return <ScreenShell><ConfigurationGate>
    <ScrollView contentContainerStyle={styles.page} showsVerticalScrollIndicator={false}>
      <View style={styles.row}>
        <Heading display>Devices</Heading>
        {config?.devices.length ? <Action label="Add device" onPress={() => router.push('/devices/add')} /> : null}
      </View>
      {!config?.devices.length ? <View style={[localStyles.empty, { borderColor: theme.border, backgroundColor: theme.surfaceLow }]}>
        <Heading small>No devices yet</Heading>
        <Copy>Add a controller first. It will handle requests for the other devices you add.</Copy>
        <Action label="Add device" primary onPress={() => router.push('/devices/add')} />
      </View> : <>
        <View style={localStyles.deviceList}>
          {config.devices.map((device) => {
            const controller = config.devices.find((item) => item.id === device.controllerId);
            const relation = device.controller ? 'Controller' : controller ? `Via ${controller.name}` : 'Controller not selected';
            return <DeviceRow key={device.id} config={config} device={device} relation={relation} />;
          })}
        </View>
        <Copy>Select a device for its live status, power controls, and schedules.</Copy>
      </>}
    </ScrollView>
  </ConfigurationGate></ScreenShell>;
}

function DeviceRow({ config, device, relation }: { config: Configuration; device: Device; relation: string }) {
  const router = useRouter();
  const { theme } = usePowerTheme();
  const [focused, setFocused] = useState(false);
  const remote = useRemoteDevice(config, device);
  const state = remote.error ? 'Status unconfirmed' : remote.status?.reachability === 'reachable' ? 'Reachable' : remote.status?.reachability === 'unavailable' ? 'Unavailable' : remote.connection ? 'Checking' : 'Not connected';
  return <Pressable accessibilityRole="button" accessibilityLabel={`Open ${device.name}`}
    onPress={() => router.push({ pathname: '/devices/detail', params: { id: device.id } })}
    onFocus={() => setFocused(true)} onBlur={() => setFocused(false)}
    style={({ pressed }) => [localStyles.device, { borderColor: focused ? theme.text : theme.border, backgroundColor: pressed ? theme.surfaceHigh : theme.surface }]}>
    <View style={localStyles.deviceText}>
      <DeviceIdentity name={device.name} osId={remote.status?.os?.id} osName={remote.status?.os?.name} />
      <Text style={[localStyles.deviceMeta, { color: theme.textSecondary }]}>{relation} · {state}</Text>
    </View>
    <UiIcon name="next" color={theme.textSecondary} />
  </Pressable>;
}

const localStyles = StyleSheet.create({
  empty: { marginTop: designTokens.space.lg, borderWidth: StyleSheet.hairlineWidth, borderRadius: designTokens.radius.input, padding: designTokens.space.xl, gap: designTokens.space.lg },
  deviceList: { gap: designTokens.space.md },
  device: { cursor: 'pointer', minHeight: 96, borderWidth: 1, borderRadius: designTokens.radius.input, paddingHorizontal: designTokens.space.lg, paddingVertical: designTokens.space.lg, flexDirection: 'row', alignItems: 'center', gap: designTokens.space.md },
  deviceText: { flex: 1, minWidth: 0, gap: designTokens.space.xs },
  deviceMeta: { marginLeft: designTokens.space.xxxl, fontSize: designTokens.type.callout.fontSize, lineHeight: designTokens.type.callout.lineHeight },
  chevron: { fontSize: designTokens.type.title1.fontSize, lineHeight: designTokens.type.title1.lineHeight },
});
