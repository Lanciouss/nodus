import { useState } from 'react';
import { ScrollView, StyleSheet, View } from 'react-native';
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

type ViewName = 'activity' | 'connections' | 'reviews';
export function AiControlsWorkspace() {
  return <ScreenShell><ConfigurationGate>{agentHubEnabled ? <Workspace /> : <View style={styles.page}><Heading small align="left">AI workspace is not enabled</Heading><Copy>This build keeps AI integrations off. Device controls and terminals remain available.</Copy></View>}</ConfigurationGate></ScreenShell>;
}
function Workspace() {
  const { config } = useDeviceConfiguration(), owner = useOwnerAccount(), { selectedId, ready } = useControllerProfiles();
  const { device: requested } = useLocalSearchParams<{ device?: string }>(), router = useRouter();
  const [choosing, setChoosing] = useState(false);
  const devices = config ? profileConfiguration(config, selectedId).devices : [];
  const device = devices.find(d => d.id === (requested ?? selectedId)) ?? (!requested ? devices[0] : undefined);
  const [search, setSearch] = useState('');
  return <View style={{ flex: 1 }}>
    {!ready ? <View style={styles.page}><Copy status>Restoring device selection…</Copy></View> : config && device ? <DeviceControls key={`${owner.session?.tokenId ?? 'paired'}:${owner.session?.controllerId}:${device.id}`} config={config} device={device} choose={() => { setSearch(''); setChoosing(true); }} />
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
function DeviceControls({ config, device, choose }: { config: Configuration; device: Device; choose: () => void }) {
  const control = useAiControl(device.id), hub = useAgentHub(device.id, true), router = useRouter(), { theme } = usePowerTheme();
  const { status } = useRemoteDevice(config, device);
  const [view, setView] = useState<ViewName>('activity'), [stats, setStats] = useState(false), [permission, setPermission] = useState<AiConnection | null>(null);
  const [permissionVisible, setPermissionVisible] = useState(false);
  const [info, setInfo] = useState<string | null>(null);
  const entry = useContentEntry(view, true, { animateOnActivation: false });
  const connections = control.connections?.connections.filter(c => c.deviceId === device.id) ?? [];
  const accessible = control.eligible && !control.denied;
  return <>
    <View style={styles.top}>
      <AiRow title={device.name} leading={<OsLogo osId={status?.os?.id} idLike={status?.os?.idLike} />} trailing={<UiIcon name="down" size={18} color={theme.textSecondary} />} onPress={choose} disabled={control.busy} />
      <AiTabs value={view} disabled={control.busy} onChange={setView} options={[{ value: 'activity', label: 'Activity' }, { value: 'connections', label: 'Connections' }, { value: 'reviews', label: 'Reviews' }]} />
    </View>
    <ScrollView showsVerticalScrollIndicator={false} keyboardShouldPersistTaps="handled" contentContainerStyle={styles.page}>
      <View ref={entry} style={{ gap: t.space.xl }}>
      {!control.ready ? <Copy status>Restoring owner access…</Copy> : !control.signedIn || control.denied ? <>
        <Heading small align="left">Owner sign-in required</Heading><Copy>Pairing allows device control. Private AI connections and saved reviews require this controller’s owner account.</Copy><Action label="Open Account" onPress={() => router.push('/account')} />
      </> : !control.eligible ? <><Heading small align="left">Open the matching controller</Heading><Copy>This device is not part of the signed-in controller’s workspace. Its AI data has not been loaded.</Copy><Action label="Controller profiles" onPress={() => router.push('/profiles')} /></> : <>
        {control.notice ? <Copy status>{control.notice}</Copy> : null}
        {control.error ? <View style={{ gap: t.space.sm }}><Copy error>{control.error}</Copy><Action label="Refresh AI data" disabled={control.busy} onPress={control.refresh} /></View> : null}
        {control.loading && !control.connections && !control.reviews ? <Copy status>Loading AI data…</Copy> : null}
        {view === 'activity' ? <>
          <View style={{ gap: t.space.sm }}><Heading small align="left">Activity on this device</Heading><Copy>Live conversations are not connected yet. Connection checks and saved permissions do not collect chats.</Copy></View>
          {device.controller && hub.eligible && hub.overview?.generation ? <AiRow title="Herdr activity" leading={<ToolLogo tool="Herdr" />} detail={`${hub.overview.counts.live} live · ${observationAge(hub.overview.observedAt)}${hub.overview.stale ? ' · Last known' : ''}`} onPress={() => setStats(true)} />
            : <AiRow title="Herdr activity" leading={<ToolLogo tool="Herdr" />} detail={device.controller ? 'Metadata only · No current observation' : 'No collector linked to this device'} onPress={() => setStats(true)} />}
          <AiRow title="Open terminal" leading={<UiIcon name="terminal" color={theme.accent} />} detail="Existing SSH workspace" onPress={() => router.push({ pathname: '/devices/terminal', params: { id: device.id } })} />
          <Action label="Manage tool connections" onPress={() => setView('connections')} />
        </> : view === 'connections' ? <>
          <View style={{ gap: t.space.sm }}><Heading small align="left">Tool connections</Heading><Copy>Permissions belong to each tool on {device.name}. Recording is currently inactive.</Copy></View>
          <View style={{ gap: t.space.sm }}>
            {connections.map(c => <AiRow key={c.id} title="Hermes" leading={<ToolLogo tool="Hermes" />} detail={`${connectionLabels[c.connection]} · Future messages ${c.consent.messages ? 'allowed' : 'off'}`} onPress={() => { setPermission(c); setPermissionVisible(true); }} disabled={control.busy} />)}
            {!connections.length ? <AiRow title="Hermes" leading={<ToolLogo tool="Hermes" />} detail={control.connections ? 'Not configured' : 'Connection not verified'} onPress={() => setInfo('Hermes')} /> : null}
            {(['Claude', 'Codex'] as const).map(tool => <AiRow key={tool} title={tool} leading={<ToolLogo tool={tool} />} detail="Connector unavailable · Recording off" onPress={() => setInfo(tool)} />)}
          </View>
          {control.connections && !control.connections.enabled ? <Copy>No AI connections are configured on this controller. Its administrator must provision a supported connector first; no gateway addresses or credentials are entered here.</Copy> : null}
          <Copy>App detection, chat history, images, replies and automatic approvals are not available in this version.</Copy>
        </> : <ControllerReviews control={control} />}
      </>}
      </View>
    </ScrollView>
    {permission && accessible ? <ConnectionPermissions connection={permission} control={control} visible={permissionVisible} onClose={() => setPermissionVisible(false)} onClosed={() => setPermission(null)} /> : null}
    <AgentHubPanel hub={hub} deviceId={device.id} deviceName={device.name} visible={stats && accessible} onClose={() => setStats(false)} />
    <ConfirmationDialog visible={info !== null && accessible} title={`${info ?? 'Tool'} connection`} subtitle={device.name} onClose={() => setInfo(null)} footer={<Action label="Done" onPress={() => setInfo(null)} />}>
      <Heading small align="left">{info === 'Hermes' ? 'Setup on the controller is needed' : 'Connector unavailable'}</Heading>
      <Copy>{info === 'Hermes' ? 'A controller administrator must configure a supported, isolated Hermes gateway before it can be checked here. This app cannot provision it or scan a private profile.' : `This version cannot discover or read ${info} conversations. Existing chats have not been scanned or imported.`}</Copy>
      <Copy>Recording stays off. Future message or image collection requires separate permission for this tool on this device.</Copy>
    </ConfirmationDialog>
  </>;
}
function SearchField({ value, onChange }: { value: string; onChange: (value: string) => void }) { return <Field label="Find a device" value={value} onChangeText={onChange} />; }
const styles = StyleSheet.create({
  top: { width: '100%', maxWidth: 760, alignSelf: 'center', paddingHorizontal: t.space.lg, paddingTop: t.space.sm, paddingBottom: t.space.lg, gap: t.space.md },
  page: { width: '100%', maxWidth: 760, alignSelf: 'center', paddingHorizontal: t.space.lg, paddingTop: t.space.xs, paddingBottom: t.space.xl },
});
