import { View } from 'react-native';
import { Text } from '@/components/premium/text';
import { Button } from '@/components/premium/primitives';
import { DeviceLens } from './device-lens';
import { material } from './material';
import { usePowerTheme } from '@/theme/theme-context';
import { tokens as t } from '@/theme/tokens';
import type { Device } from '@/domain/devices';
import type { RemoteStatus } from '@/data/controller-api';
import { DeviceCardWave } from './device-card-wave';
import { MorphingPageTransition } from '@/components/power/morphing-page-transition';

export function DeviceOverviewCard({ device, status, label, selected, onControls, onTerminal }: {
  device: Device; status?: RemoteStatus | null; label: string; selected: boolean;
  onControls: () => void; onTerminal: () => void;
}) {
  const { theme } = usePowerTheme();
  const live = label === 'Reachable';
  const minutes = status?.uptimeSeconds == null ? null : Math.floor(status.uptimeSeconds / 60);
  const uptime = minutes === null ? null : minutes < 60 ? `${minutes}m` : `${Math.floor(minutes / 60)}h ${minutes % 60}m`;
  return <View accessibilityLabel={`${device.name} overview`} style={{ ...material(theme, 'row'),
    borderWidth: t.size.controlBorder, borderColor: theme.border,
    borderRadius: t.radius.card, padding: t.space.lg, gap: t.space.md }}>
    {selected ? <DeviceCardWave /> : null}
    <View style={{ flexDirection: 'row', alignItems: 'center', gap: t.space.md }}>
      <DeviceLens size={48} icon={device.controller ? 'server' : 'devices'} osId={status?.os?.id} idLike={status?.os?.idLike} />
      <View style={{ flex: 1, minWidth: 0, gap: t.space.xs }}>
        <Text numberOfLines={2} style={[t.type.headline, { color: theme.text }]}>{device.name}</Text>
        <View style={{ flexDirection: 'row', alignItems: 'center', gap: t.space.xs }}>
          <View style={{ width: 6, height: 6, borderRadius: t.radius.pill, backgroundColor: live ? theme.success : theme.textSecondary }} />
          <Text style={[t.type.caption, { color: theme.textSecondary }]}>{device.controller ? 'Hub · ' : ''}{label}</Text>
        </View>
      </View>
      {uptime && live ? <View style={{ alignItems: 'flex-end', gap: t.space.xs }}>
        <Text style={[t.type.callout, { color: theme.text, fontVariant: ['tabular-nums'] }]}>{uptime}</Text>
        <Text style={[t.type.caption, { color: theme.textSecondary }]}>Uptime</Text>
      </View> : null}
    </View>
    <View style={{ flexDirection: 'row', gap: t.space.sm }}>
      <View style={{ flex: 1 }}><MorphingPageTransition><Button label="Controls" icon="power" onPress={onControls} accessibilityLabel={`Open controls for ${device.name}`} /></MorphingPageTransition></View>
      <View style={{ flex: 1 }}><Button label="Terminal" icon="terminal" onPress={onTerminal} accessibilityLabel={`Open terminal for ${device.name}`} /></View>
    </View>
  </View>;
}
