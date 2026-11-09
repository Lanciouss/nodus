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
import { useState } from 'react';
import { agentHubEnabled } from '@/data/agent-hub';
import { useAgentHub } from '@/data/use-agent-hub';
import { AgentHubPanel, HubSummary } from '@/components/agents/agent-hub-panel';
import { IconButton } from './icon-button';
import { useContentEntry } from '@/components/power/content-entry';

export function DeviceOverviewCard({ device, status, label, selected, onControls, onTerminal }: {
  device: Device; status?: RemoteStatus | null; label: string; selected: boolean;
  onControls: () => void; onTerminal: () => void;
}) {
  const { theme } = usePowerTheme();
  const [stats, setStats] = useState(false), [details, setDetails] = useState(false);
  const entry = useContentEntry(stats ? 'stats' : 'actions', selected, { animateOnActivation: false });
  const hub = useAgentHub(device.id, agentHubEnabled && selected && stats);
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
    <View ref={entry} style={{ minHeight: 56, flexDirection: 'row', alignItems: 'center', gap: t.space.sm }}>
      {agentHubEnabled && stats ? <>
        <IconButton label="Back to device actions" icon="back" minimal onPress={() => setStats(false)} />
        <View style={{ flex: 1, minWidth: 0 }}><HubSummary hub={hub} /></View>
        <Button label="View all" compact onPress={() => setDetails(true)} accessibilityLabel={`View all Agent stats for ${device.name}`} />
      </> : <>
        <View style={{ flex: 1, minWidth: 0 }}><MorphingPageTransition><Button compact={agentHubEnabled} label="Controls" icon={agentHubEnabled ? undefined : 'power'} onPress={onControls} accessibilityLabel={`Open controls for ${device.name}`} /></MorphingPageTransition></View>
        <View style={{ flex: 1, minWidth: 0 }}><Button compact={agentHubEnabled} label="Terminal" icon={agentHubEnabled ? undefined : 'terminal'} onPress={onTerminal} accessibilityLabel={`Open terminal for ${device.name}`} /></View>
        {agentHubEnabled ? <View style={{ flex: 1, minWidth: 0 }}><Button compact label="AI stats" onPress={() => setStats(true)} accessibilityLabel={`Show AI stats for ${device.name}`} /></View> : null}
      </>}
    </View>
    {agentHubEnabled ? <AgentHubPanel hub={hub} deviceId={device.id} deviceName={device.name} visible={details && selected} onClose={() => setDetails(false)} /> : null}
  </View>;
}
