import { Text } from '@/components/premium/text';
import { useCallback, useEffect, useId, useRef, useState, useSyncExternalStore, type KeyboardEvent } from 'react';
import { useFocusEffect } from 'expo-router';
import { Platform, Pressable, ScrollView, StyleSheet, View } from 'react-native';
import Svg, { Defs, G, Mask, Rect } from 'react-native-svg';
import { cancelAnimation, Easing, useSharedValue, withRepeat, withTiming } from 'react-native-reanimated';
import { useRouter, transitionScene } from '@/components/power/use-motion-router';
import { UiIcon } from '@/components/power/ui-icon';
import { DeviceIdentity } from '@/components/power/device-identity';
import { useReducedMotionPreference } from '@/components/power/use-reduced-motion';
import { Action, Copy, Heading } from '@/components/devices/settings-ui';
import { useRemoteDevice } from '@/data/use-remote-device';
import type { RemoteStatus } from '@/data/controller-api';
import type { Configuration, Device } from '@/domain/devices';
import { usePowerTheme } from '@/theme/theme-context';
import { typography } from '@/theme/typography';
import { DeviceLens } from './device-lens';
import { material } from './material';
import { tokens as t } from '@/theme/tokens';
import { mapLayout } from '@/components/premium/map-layout';
import { ConnectionLine } from '@/components/premium/connection-line';
import { haptics } from '@/components/premium/haptics';
import { HubOrbit } from '@/components/premium/hub-orbit';
import { clientOperatingSystem } from '@/domain/operating-system';
import { keyboardFocusVisible } from '@/components/power/focus-visible';
import { DeviceOverviewCard } from './device-overview-card';
import { rememberWorkspaceSelection, restoredWorkspaceSelection, workspaceSelectionKey } from './workspace-selection';

type Observation = { status: RemoteStatus | null; error: string | null; loading: boolean; connected: boolean };
const subscribeClientOs = () => () => {};
const serverClientOs = () => undefined;
const readClientOs = () => Platform.OS === 'web'
  ? clientOperatingSystem(navigator.userAgent, navigator.platform, navigator.maxTouchPoints) : Platform.OS;
function stateLabel(observation?: Observation) {
  return observation?.error ? 'Unconfirmed' : observation?.loading ? 'Checking' : observation?.status?.reachability === 'reachable'
    ? 'Reachable' : observation?.status ? 'Unavailable' : 'Not connected';
}
function StatusSource({ config, device, report }: { config: Configuration; device: Device; report: (id: string, value: Observation) => void }) {
  const { status, error, loading, connection } = useRemoteDevice(config, device);
  const connected = !!connection;
  useEffect(() => { report(device.id, { status, error, loading, connected }); }, [report, device.id, status, error, loading, connected]);
  return null;
}

export function DeviceWorkspace({ config }: { config: Configuration }) {
  const { theme } = usePowerTheme();
  const router = useRouter();
  const [mode, setMode] = useState<'map' | 'list'>('map');
  const [observations, setObservations] = useState<Record<string, Observation>>({});
  const [mapWidth, setMapWidth] = useState(320);
  const [mapHeight, setMapHeight] = useState(340);
  const [selectedId, setSelectedId] = useState(() => restoredWorkspaceSelection(config));
  const selectionKey = workspaceSelectionKey(config);
  const cards = useRef<ScrollView>(null);
  const scrollSettled = useRef<ReturnType<typeof setTimeout> | null>(null);
  const active = useRef(false);
  useFocusEffect(useCallback(() => {
    active.current = true;
    return () => { active.current = false; if (scrollSettled.current) clearTimeout(scrollSettled.current); };
  }, []));
  const reduced = useReducedMotionPreference();
  const selectedIndex = Math.max(0, config.devices.findIndex(device => device.id === selectedId));
  const selectedDevice = config.devices[selectedIndex];
  const cardWidth = Math.max(240, mapWidth - (config.devices.length > 1 ? 20 : 0));
  const cardStep = cardWidth + t.space.md;
  const [focused, setFocused] = useState<string | null>(null);
  const report = useCallback((id: string, value: Observation) => setObservations(old => ({ ...old, [id]: value })), []);
  const open = (device: Device) => {
    if (scrollSettled.current) clearTimeout(scrollSettled.current);
    setSelectedId(device.id);
    rememberWorkspaceSelection(selectionKey, device.id);
    router.push({ pathname: '/devices/detail', params: { id: device.id } });
  };
  const select = (device: Device) => {
    if (scrollSettled.current) clearTimeout(scrollSettled.current);
    setSelectedId(device.id);
    cards.current?.scrollTo({ x: config.devices.indexOf(device) * cardStep, animated: !reduced });
  };
  useEffect(() => () => { if (scrollSettled.current) clearTimeout(scrollSettled.current); }, []);
  useEffect(() => { if (active.current) rememberWorkspaceSelection(selectionKey, selectedId); }, [selectionKey, selectedId]);
  return <View style={s.page}>
    {config.devices.map(device => <StatusSource key={device.id} device={device} config={config} report={report} />)}
    <View role="group" accessibilityLabel="Device view" style={[s.segment, material(theme, 'row')]}>
      {(['map', 'list'] as const).map(value => <Pressable key={value} accessibilityRole="button" aria-pressed={mode === value} accessibilityState={Platform.OS === 'web' ? undefined : { selected: mode === value }}
        onPress={() => transitionScene(() => setMode(value))} onFocus={() => setFocused(keyboardFocusVisible() ? value : null)} onBlur={() => setFocused(null)}
        style={({ pressed }) => [s.segmentItem, mode === value && material(theme), { backgroundColor: mode === value ? theme.surfaceHigh : t.paint.ctransparent, borderColor: focused === value ? theme.text : theme.border, transform: [{ scale: pressed ? .99 : 1 }] }]}>
        <Text style={{ fontFamily: typography.emphasis, color: mode === value ? theme.text : theme.textSecondary, fontSize: t.type.callout.fontSize, letterSpacing: .1 }}>{value === 'map' ? 'Map' : 'List'}</Text>
      </Pressable>)}
    </View>
    {!config.devices.length ? <ScrollView contentContainerStyle={s.empty}>
      <View style={[s.emptyIcon, { borderColor: theme.borderStrong, backgroundColor: `${theme.accent}09` }]}><UiIcon name="devices" color={theme.accent} size={36} /></View>
      <Heading small>Add your first controller</Heading><Copy>It connects this app to your devices and handles power requests.</Copy>
      <Action label="Add device" primary onPress={() => router.push('/devices/add')} />
    </ScrollView> : mode === 'map' ? <>
      <View style={{ flex: 1, minHeight: 0 }} onLayout={event => { setMapWidth(event.nativeEvent.layout.width); setMapHeight(event.nativeEvent.layout.height); }}>
        <ScrollView testID="device-map-viewport" showsVerticalScrollIndicator={false} style={{ flex: 1 }}>
          <DeviceMap devices={config.devices} observations={observations} width={mapWidth} availableHeight={mapHeight} selectedId={selectedDevice?.id} onSelect={select} />
        </ScrollView>
      </View>
      <View style={{ gap: t.space.xs, flexShrink: 0 }}>
        <ScrollView ref={cards} horizontal testID="device-card-carousel" accessibilityLabel="Device cards" accessibilityHint="Swipe left for the next device or right for the previous device. You can also choose a device on the map." showsHorizontalScrollIndicator={false}
          tabIndex={Platform.OS === 'web' ? 0 : undefined}
          {...(Platform.OS === 'web' ? { onKeyDown: (event: KeyboardEvent) => {
            if (event.target !== event.currentTarget || !['ArrowLeft', 'ArrowRight', 'Home', 'End'].includes(event.key)) return;
            event.preventDefault();
            const index = event.key === 'Home' ? 0 : event.key === 'End' ? config.devices.length - 1 : selectedIndex + (event.key === 'ArrowRight' ? 1 : -1);
            select(config.devices[Math.max(0, Math.min(config.devices.length - 1, index))]);
          } } : {})}
          snapToInterval={cardStep} pagingEnabled={Platform.OS === 'web'} decelerationRate="fast" disableIntervalMomentum scrollEventThrottle={32}
          onContentSizeChange={() => cards.current?.scrollTo({ x: selectedIndex * cardStep, animated: false })}
          onScroll={event => {
            if (!active.current) return;
            const index = Math.max(0, Math.min(config.devices.length - 1, Math.round(event.nativeEvent.contentOffset.x / cardStep)));
            const id = config.devices[index]?.id;
            if (scrollSettled.current) clearTimeout(scrollSettled.current);
            scrollSettled.current = setTimeout(() => { if (id) setSelectedId(id); }, 120);
          }}
          style={{ flexGrow: 0 }} contentContainerStyle={{ gap: t.space.md, paddingRight: mapWidth - cardWidth }}>
          {config.devices.map(device => <View key={device.id} style={{ width: cardWidth }}>
            <DeviceOverviewCard device={device} status={observations[device.id]?.status} label={stateLabel(observations[device.id])} selected={selectedDevice?.id === device.id}
              onControls={() => open(device)} onTerminal={() => router.push({ pathname: '/devices/terminal', params: { id: device.id } })} />
          </View>)}
        </ScrollView>
      </View>
    </> : <ScrollView showsVerticalScrollIndicator={false} contentContainerStyle={{ gap: t.space.sm }}>
      {config.devices.map(device => <Pressable key={device.id} accessibilityRole="button" accessibilityLabel={`Open ${device.name}, ${stateLabel(observations[device.id])}`} onPress={() => open(device)}
        onFocus={() => setFocused(keyboardFocusVisible() ? device.id : null)} onBlur={() => setFocused(null)}
        style={({ pressed }) => [s.listRow, material(theme), { minHeight: t.size.deviceRow, backgroundColor: pressed ? theme.surfaceHigh : theme.surface, borderColor: focused === device.id ? theme.text : theme.border }]}>
        <View style={{ flex: 1, gap: t.space.xs }}><DeviceIdentity name={device.name} osId={observations[device.id]?.status?.os?.id} osName={observations[device.id]?.status?.os?.name} />
          <Text style={[t.type.subhead, { color: theme.textSecondary }]}>{device.controller ? 'Hub · ' : ''}{stateLabel(observations[device.id])}</Text></View>
        <UiIcon name="next" color={theme.accent} />
      </Pressable>)}
    </ScrollView>}
  </View>;
}

function DeviceMap({ devices, observations, width, availableHeight, selectedId, onSelect }: { devices: Device[]; observations: Record<string, Observation>; width: number; availableHeight: number; selectedId?: string; onSelect: (device: Device) => void }) {
  const { theme } = usePowerTheme();
  const labelMask = `map-labels-${useId().replace(/:/g, '')}`;
  const reduced = useReducedMotionPreference();
  const [active, setActive] = useState(true);
  const clientOs = useSyncExternalStore(subscribeClientOs, readClientOs, serverClientOs);
  useFocusEffect(useCallback(() => { setActive(true); return () => setActive(false); }, []));
  const flow = useSharedValue(0);
  const orbitClock = useSharedValue(0);
  useEffect(() => {
    if (active && !reduced) {
      flow.value = withRepeat(withTiming(1, { duration: t.motion.duration.flow, easing: Easing.linear }), -1, false);
      orbitClock.value = withRepeat(withTiming(1, { duration: t.motion.duration.orbit, easing: Easing.linear }), -1, false);
    } else { cancelAnimation(flow); cancelAnimation(orbitClock); }
    return () => { cancelAnimation(flow); cancelAnimation(orbitClock); };
  }, [active, reduced, flow, orbitClock]);
  const { nodes, height } = mapLayout(devices, width, availableHeight, true);
  const [focused, setFocused] = useState<string | null>(null);
  const [hovered, setHovered] = useState<string | null>(null);
  return <View style={{ height, position: 'relative' }}>
    <Svg width={width} height={height} aria-hidden accessible={Platform.OS === 'web' ? undefined : false} style={StyleSheet.absoluteFill}>
      <Defs><Mask id={labelMask} maskUnits="userSpaceOnUse" x={0} y={0} width={width} height={height}>
        <Rect width={width} height={height} fill="white" />
        <Rect x={width / 2 - t.size.labelWidth / 2} y={46} width={t.size.labelWidth} height={24} fill="black" />
        {nodes.map(node => <Rect key={node.device.id} x={node.x - t.size.labelWidth / 2} y={node.y + (node.device.controller ? 30 : 24) + 8}
          width={t.size.labelWidth} height={66} fill="black" />)}
      </Mask></Defs>
      <G mask={`url(#${labelMask})`}>
      {nodes.filter(node => node.device.controller).map(node => <HubOrbit key={node.device.id} x={node.x} y={node.y} color={theme.accent} clock={orbitClock} reduced={reduced || !active} />)}
      {nodes.map(node => {
        const parent = nodes.find(item => item.device.id === node.parentId);
        if (!parent && !node.device.controller) return null;
        const x = parent?.x ?? width / 2, y = parent?.y ?? 24;
        const live = stateLabel(observations[node.device.id]) === 'Reachable';
        return <ConnectionLine key={node.device.id} start={{ x, y }} end={node} color={theme.accent} reachable={live} reduced={reduced || !active} flow={flow} />;
      })}
      </G>
    </Svg>
    <View style={{ position: 'absolute', top: 6, left: width / 2 - t.size.labelWidth / 2, width: t.size.labelWidth, alignItems: 'center', gap: t.space.xs }}>
      <DeviceLens size={36} icon="phone" osId={clientOs} />
      <Text style={[t.type.subhead, { color: theme.textSecondary, paddingHorizontal: t.space.xs }]}>This app</Text>
    </View>
    {nodes.map(node => {
      const observation = observations[node.device.id]; const label = stateLabel(observation);
      const live = label === 'Reachable';
      const size = node.device.controller ? 60 : 48;
      const selected = selectedId === node.device.id;
      const highlighted = selected || hovered === node.device.id;
      return <View key={node.device.id}>
        <Pressable testID="topology-node" accessibilityRole="button" accessibilityLabel={`Select ${node.device.name}, ${node.device.controller ? 'controller, ' : ''}${label}`} aria-pressed={selectedId === node.device.id} onPress={() => { haptics.press(); onSelect(node.device); }}
          onHoverIn={() => setHovered(node.device.id)} onHoverOut={() => setHovered(null)}
          onFocus={() => setFocused(keyboardFocusVisible() ? node.device.id : null)} onBlur={() => setFocused(null)}
          style={({ pressed }) => ({ position: 'absolute', top: node.y - size / 2 - 4.5, left: node.x - t.size.labelWidth / 2, width: t.size.labelWidth, minHeight: 104,
            alignItems: 'center', gap: t.space.xs, cursor: 'pointer', transform: [{ scale: pressed ? .985 : 1 }], borderWidth: t.size.rim, borderRadius: t.radius.input, borderColor: focused === node.device.id ? theme.text : t.paint.ctransparent })}>
          <View accessibilityRole="image" accessibilityLabel={observation?.status?.os?.name ?? 'Operating system unknown'}>
            <View style={{ borderWidth: t.size.controlBorder, borderColor: 'transparent', borderRadius: t.radius.pill, padding: 3,
              backgroundColor: highlighted ? `${theme.accent}${selected ? '30' : '18'}` : 'transparent', boxShadow: `0 6px 18px #00000060${highlighted ? `, 0 0 16px ${theme.accent}0C` : ''}` }}>
              <View testID="node-pulse" pointerEvents="none" style={[StyleSheet.absoluteFill, { borderRadius: t.radius.pill, backgroundColor: theme.accent, opacity: 0 }]} />
              <DeviceLens size={size} icon={node.device.controller ? 'server' : 'devices'} osId={observation?.status?.os?.id} idLike={observation?.status?.os?.idLike} color={theme.accent} hub={!!node.device.controller} state={live ? 'reachable' : label === 'Unavailable' ? 'unavailable' : 'unknown'} />
              {selected ? <View style={{ position: 'absolute', top: -2, right: -2, width: 18, height: 18, borderRadius: t.radius.pill, backgroundColor: theme.accent, alignItems: 'center', justifyContent: 'center' }}><UiIcon name="check" color={theme.background} size={12} /></View> : null}
            </View>
          </View>
          <View style={{ gap: t.space.xs, maxWidth: t.size.labelWidth, alignItems: 'center', paddingHorizontal: t.space.xxs }}>
            <Text numberOfLines={2} style={[t.type.callout, { color: highlighted ? theme.accent : theme.text, textAlign: 'center' }]}>{node.device.name}</Text>
            <View style={{ flexDirection: 'row', alignItems: 'center', gap: t.space.xs }}>
              <View style={{ width: 4, height: 4, borderRadius: t.radius.pill, backgroundColor: live ? theme.success : theme.textSecondary }} />
              <Text style={[t.type.caption, { color: theme.textSecondary }]}>{node.device.controller ? 'Hub · ' : ''}{label}</Text>
            </View>
          </View>
        </Pressable>
      </View>;
    })}
  </View>;
}

const s = StyleSheet.create({
  page: { flex: 1, minHeight: 0, width: '100%', maxWidth: 680, alignSelf: 'center', padding: t.space.lg, paddingTop: t.space.md, paddingBottom: t.space.xs, gap: t.space.sm },
  segment: { borderWidth: t.size.controlBorder, borderRadius: t.radius.card, padding: t.space.xxs, flexDirection: 'row', flexShrink: 0 },
  segmentItem: { cursor: 'pointer', flex: 1, minHeight: 44, alignItems: 'center', justifyContent: 'center', borderWidth: t.size.controlBorder, borderRadius: t.radius.card },
  empty: { paddingTop: t.space.huge, gap: t.space.lg, alignItems: 'stretch' },
  emptyIcon: { alignSelf: 'center', marginBottom: t.space.lg, width: 90, height: 90, borderRadius: t.radius.pill, borderWidth: 1, alignItems: 'center', justifyContent: 'center' },
  caption: { fontFamily: typography.body, fontSize: t.type.subhead.fontSize, lineHeight: t.type.callout.lineHeight, textAlign: 'center' },
  listRow: { cursor: 'pointer', padding: t.space.lg, minHeight: 88, borderRadius: t.radius.button, borderWidth: t.size.controlBorder, flexDirection: 'row', alignItems: 'center', gap: t.space.lg },
});
