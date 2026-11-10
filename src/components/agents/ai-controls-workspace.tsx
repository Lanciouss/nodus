import { useEffect, useLayoutEffect, useRef, useState } from 'react';
import { Platform, ScrollView, StyleSheet, View } from 'react-native';
import { useLocalSearchParams } from 'expo-router';
import { Action, ConfigurationGate, Copy, Field, Heading } from '@/components/devices/settings-ui';
import { ConfirmationDialog } from '@/components/devices/confirmation-dialog';
import { ScreenShell } from '@/components/power/screen-shell';
import { OsLogo } from '@/components/power/os-logo';
import { UiIcon } from '@/components/power/ui-icon';
import { useRouter } from '@/components/power/use-motion-router';
import { useContentEntry } from '@/components/power/content-entry';
import { usePowerTheme } from '@/theme/theme-context';
import { useDeviceConfiguration } from '@/data/configuration-context';
import { useControllerProfiles, profileConfiguration } from '@/data/controller-profiles';
import { useOwnerAccount } from '@/data/owner-context';
import { useRemoteDevice } from '@/data/use-remote-device';
import { useAiControl } from '@/data/use-ai-control';
import { useAgentHub } from '@/data/use-agent-hub';
import { agentHubEnabled } from '@/data/agent-hub';
import type { Configuration, Device } from '@/domain/devices';
import type { AiConnection } from '@/data/ai-control';
import { tokens as t } from '@/theme/tokens';
import { AiRow, AiTabs, ToolLogo } from './ai-controls-ui';
import { ConnectionPermissions, connectionLabels } from './connection-permissions';
import { ControllerReviews } from './controller-reviews';
import { AgentHubPanel, observationAge } from './agent-hub-panel';
import { AiHelp } from './ai-help';
import { AiAddMenu } from './ai-add-menu';
import { ConversationPreview } from './conversation-preview';
import type { PreviewTool } from '@/domain/ai-preview';

type ViewName = 'activity' | 'connections' | 'reviews';
export function AiControlsWorkspace() {
  const [chatOpen, setChatOpen] = useState(false);
  return <ScreenShell showHeader={!chatOpen}><ConfigurationGate>{agentHubEnabled ? <Workspace onConversationChange={setChatOpen} /> : <View style={styles.page}><Heading small align="left">AI workspace is not enabled</Heading><Copy>This build keeps AI integrations off. Device controls and terminals remain available.</Copy></View>}</ConfigurationGate></ScreenShell>;
}
function Workspace({ onConversationChange }: { onConversationChange: (open: boolean) => void }) {
  const { config } = useDeviceConfiguration(), owner = useOwnerAccount(), { selectedId, ready } = useControllerProfiles();
  const { device: requested } = useLocalSearchParams<{ device?: string }>(), router = useRouter();
  const [choosing, setChoosing] = useState(false);
  const devices = config ? profileConfiguration(config, selectedId).devices : [];
  const device = devices.find(d => d.id === (requested ?? selectedId)) ?? (!requested ? devices[0] : undefined);
  const [search, setSearch] = useState('');
  return <View style={{ flex: 1 }}>
    {!ready ? <View style={styles.page}><Copy status>Restoring device selection…</Copy></View> : config && device ? <DeviceControls key={`${owner.session?.tokenId ?? 'paired'}:${owner.session?.controllerId}:${device.id}`} config={config} device={device} onConversationChange={onConversationChange} choose={() => { setSearch(''); setChoosing(true); }} />
      : <View style={styles.page}><Heading small align="left">{devices.length ? 'Choose a device' : 'No devices yet'}</Heading><Copy>{devices.length ? 'The requested device is no longer in this profile.' : 'Add a controller or device before viewing its AI connections.'}</Copy><Action label={devices.length ? 'Choose device' : 'Add device'} onPress={() => devices.length ? setChoosing(true) : router.push('/devices/add')} /></View>}
    <ConfirmationDialog visible={choosing} title="Choose device" onClose={() => setChoosing(false)}>
      {devices.length > 4 ? <SearchField value={search} onChange={setSearch} /> : null}
      <View style={{ gap: t.space.sm }}>{devices.filter(d => d.name.toLocaleLowerCase().includes(search.toLocaleLowerCase())).map(d => <DevicePickerRow key={d.id} config={config!} device={d} selected={d.id === device?.id} onPress={() => { setChoosing(false); router.setParams({ device: d.id }); }} />)}
        {!devices.some(d => d.name.toLocaleLowerCase().includes(search.toLocaleLowerCase())) ? <Copy>No matching devices. Try another name.</Copy> : null}</View>
    </ConfirmationDialog>
  </View>;
}
function DevicePickerRow({ config, device, selected, onPress }: { config: Configuration; device: Device; selected?: boolean; onPress: () => void }) {
  const { status } = useRemoteDevice(config, device);
  return <AiRow title={device.name} detail={status?.os?.name} leading={<OsLogo osId={status?.os?.id} idLike={status?.os?.idLike} />} selected={selected} onPress={onPress} />;
}
function DeviceControls({ config, device, choose, onConversationChange }: { config: Configuration; device: Device; choose: () => void; onConversationChange: (open: boolean) => void }) {
  const control = useAiControl(device.id), router = useRouter(), { theme } = usePowerTheme();
  const { status } = useRemoteDevice(config, device);
  const [view, setView] = useState<ViewName>('activity'), [stats, setStats] = useState(false), [permission, setPermission] = useState<AiConnection | null>(null);
  const [permissionVisible, setPermissionVisible] = useState(false);
  const [info, setInfo] = useState<string | null>(null);
  const [preview, setPreview] = useState<PreviewTool | null>(null);
  const pendingPreview = useRef<PreviewTool | null>(null);
  const alive = useRef(false), frame = useRef<number | null>(null);
  useEffect(() => { alive.current = true; return () => { alive.current = false; if (frame.current !== null && Platform.OS === 'web') cancelAnimationFrame(frame.current); }; }, []);
  const hub = useAgentHub(device.id, view === 'activity' && preview === null || stats);
  const entry = useContentEntry(view, true, { animateOnActivation: false });
  const connections = control.connections?.connections.filter(c => c.deviceId === device.id) ?? [];
  const accessible = control.eligible && !control.denied;
  useLayoutEffect(() => { onConversationChange(!!preview && accessible); return () => onConversationChange(false); }, [preview, accessible, onConversationChange]);
  if (preview && accessible) return <ConversationPreview tool={preview} deviceName={device.name} onBack={() => setPreview(null)} />;
  return <>
    <View style={styles.top}>
      <View style={{ flexDirection: 'row', alignItems: 'center', gap: t.space.xs }}><View style={{ flex: 1, minWidth: 0 }}><AiRow title={device.name} leading={<OsLogo osId={status?.os?.id} idLike={status?.os?.idLike} />} trailing={<UiIcon name="down" size={18} color={theme.textSecondary} />} onPress={choose} disabled={control.busy} /></View>
        <AiHelp title="AI workspace"><Copy>Live chat, discovery and images need supported tool connectors. Recording stays off. Herdr reports session activity only.</Copy><Copy>Reviews are saved on this controller and never sent automatically. Workspace changes can invalidate reviews and permissions.</Copy></AiHelp>
      </View>
      <AiTabs value={view} disabled={control.busy} onChange={setView} options={[{ value: 'activity', label: 'Chats' }, { value: 'connections', label: 'Providers' }, { value: 'reviews', label: 'Reviews' }]} />
    </View>
    <ScrollView showsVerticalScrollIndicator={false} keyboardShouldPersistTaps="handled" contentContainerStyle={styles.page}>
      <View ref={entry} style={{ gap: t.space.xl }}>
      {!control.ready ? <Copy status>Restoring owner access…</Copy> : !control.signedIn || control.denied ? <>
        <Heading small align="left">Sign in to continue</Heading><Action label="Open Account" onPress={() => router.push('/account')} />
      </> : !control.eligible ? <><Heading small align="left">Choose this device’s controller</Heading><Action label="Controller profiles" onPress={() => router.push('/profiles')} /></> : <>
        {control.notice ? <Copy status>{control.notice}</Copy> : null}
        {control.error ? <View style={{ gap: t.space.sm }}><Copy error>{control.error}</Copy><Action label="Refresh AI data" disabled={control.busy} onPress={control.refresh} /></View> : null}
        {control.loading && !control.connections && !control.reviews ? <Copy status>Loading AI data…</Copy> : null}
        {view === 'activity' ? <>
          <View style={{ gap: t.space.md }}><Heading small align="left">No conversations yet</Heading><Action label="Preview a conversation" onPress={() => setPreview('Claude')} /></View>
          {device.controller && hub.eligible && hub.overview?.generation ? <AiRow title="Herdr activity" leading={<ToolLogo tool="Herdr" />} detail={`${hub.overview.counts.live} live · ${observationAge(hub.overview.observedAt)}${hub.overview.stale ? ' · Last known' : ''}`} onPress={() => setStats(true)} />
            : <AiRow title="Herdr" leading={<ToolLogo tool="Herdr" />} detail="No activity linked" onPress={() => setStats(true)} />}
          <AiRow title="Terminal" leading={<UiIcon name="terminal" color={theme.accent} />} onPress={() => router.push({ pathname: '/devices/terminal', params: { id: device.id } })} />
        </> : view === 'connections' ? <>
          <View style={{ gap: t.space.sm }}>
            {connections.map(c => <AiRow key={c.id} title="Hermes" leading={<ToolLogo tool="Hermes" />} detail={`${connectionLabels[c.connection]} · Future messages ${c.consent.messages ? 'allowed' : 'off'}`} onPress={() => { setPermission(c); setPermissionVisible(true); }} disabled={control.busy} />)}
            {!connections.length ? <AiRow title="Hermes" leading={<ToolLogo tool="Hermes" />} detail={control.connections ? 'Not configured' : 'Connection not verified'} onPress={() => setInfo('Hermes')} /> : null}
            {(['Claude', 'Codex'] as const).map(tool => <AiRow key={tool} title={tool} leading={<ToolLogo tool={tool} />} detail="Not connected" onPress={() => setInfo(tool)} />)}
          </View>
        </> : <ControllerReviews control={control} />}
      </>}
      </View>
    </ScrollView>
    {accessible && control.signedIn && control.ready ? <AiAddMenu control={control} onPreview={setPreview} onConnection={c => { setPermission(c); setPermissionVisible(true); }} onTerminal={() => router.push({ pathname: '/devices/terminal', params: { id: device.id } })} onHerdr={() => setStats(true)} /> : null}
    {permission && accessible ? <ConnectionPermissions connection={permission} control={control} visible={permissionVisible} onClose={() => setPermissionVisible(false)} onClosed={() => setPermission(null)} /> : null}
    <AgentHubPanel hub={hub} deviceId={device.id} deviceName={device.name} visible={stats && accessible} onClose={() => setStats(false)} />
    <ConfirmationDialog visible={info !== null && accessible} title={`${info ?? 'Tool'} connection`} subtitle={device.name} onClose={() => setInfo(null)} onClosed={() => { const next = pendingPreview.current; pendingPreview.current = null; if (next && alive.current) { if (Platform.OS === 'web') frame.current = requestAnimationFrame(() => { if (alive.current) setPreview(next); }); else setPreview(next); } }} footer={<Action label="Done" onPress={() => setInfo(null)} />}>
      <Copy>Controller connector required · Recording off.</Copy>
      <Action label="Preview conversation" onPress={() => { pendingPreview.current = info === 'Hermes' ? 'Hermes' : info === 'Codex' ? 'Codex' : 'Claude'; setInfo(null); }} />
    </ConfirmationDialog>
  </>;
}
function SearchField({ value, onChange }: { value: string; onChange: (value: string) => void }) { return <Field label="Find a device" value={value} onChangeText={onChange} />; }
const styles = StyleSheet.create({
  top: { width: '100%', maxWidth: 760, alignSelf: 'center', paddingHorizontal: t.space.lg, paddingTop: t.space.sm, paddingBottom: t.space.lg, gap: t.space.md },
  page: { width: '100%', maxWidth: 760, alignSelf: 'center', paddingHorizontal: t.space.lg, paddingTop: t.space.xs, paddingBottom: 96 },
});
