import { useState, type ReactNode } from 'react';
import { Platform, Pressable, ScrollView, StyleSheet, View } from 'react-native';
import { useLocalSearchParams } from 'expo-router';
import { Text } from '@/components/premium/text';
import { Surface } from '@/components/premium/primitives';
import { Action, Choices, ConfigurationGate, Copy, Heading } from '@/components/devices/settings-ui';
import { ConfirmationDialog } from '@/components/devices/confirmation-dialog';
import { ScreenShell } from '@/components/power/screen-shell';
import { UiIcon } from '@/components/power/ui-icon';
import { keyboardFocusVisible } from '@/components/power/focus-visible';
import { useContentEntry } from '@/components/power/content-entry';
import { useRouter } from '@/components/power/use-motion-router';
import { useDeviceConfiguration } from '@/data/configuration-context';
import { profileConfiguration, useControllerProfiles } from '@/data/controller-profiles';
import { agentHubEnabled } from '@/data/agent-hub';
import { useAgentHub } from '@/data/use-agent-hub';
import { usePowerTheme } from '@/theme/theme-context';
import { tokens as t } from '@/theme/tokens';
import type { Device } from '@/domain/devices';
import { AgentHubPanel, observationAge } from './agent-hub-panel';
import { PromptReminders } from './prompt-reminders';

type Tab = 'conversations' | 'attention' | 'tools';
const tools = ['Herdr', 'Hermes', 'Claude', 'Codex', 'Terminals'] as const;
type Tool = Exclude<typeof tools[number], 'Herdr' | 'Terminals'>;
const states = { idle: 'Idle', working: 'Working', blocked: 'Blocked', error: 'Error reported', done: 'Done reported', unknown: 'Unknown' };
const connections = { disabled: 'Not enabled', unconfigured: 'Setup needed', incompatible: 'Version mismatch', offline: 'Offline', stale: 'Last known', online: 'Connected' };

export function AiWorkspace() {
  return <ScreenShell><ConfigurationGate>{agentHubEnabled ? <DeviceWorkspace /> : <View style={styles.page}>
    <Heading small align="left">AI workspace is not enabled</Heading><Copy>This build keeps AI integrations off. Your device controls and terminals are still available from navigation.</Copy>
  </View>}</ConfigurationGate></ScreenShell>;
}

function DeviceWorkspace() {
  const { config } = useDeviceConfiguration(), { selectedId } = useControllerProfiles();
  const { device: requested } = useLocalSearchParams<{ device?: string }>();
  const router = useRouter();
  const [choosing, setChoosing] = useState(false);
  const devices = config ? profileConfiguration(config, selectedId).devices : [];
  const device = devices.find(item => item.id === (requested ?? selectedId));
  return <View style={{ flex: 1 }}>
    <ScrollView contentContainerStyle={styles.page} showsVerticalScrollIndicator={false}>
      <WorkspaceRow label={device?.name ?? 'Choose a device'} detail="Selected device" icon="devices" onPress={() => setChoosing(true)} />
      {!devices.length ? <Surface><Heading small align="left">No devices in this profile</Heading><Copy>Add a device to choose where to view AI activity.</Copy><Action label="Add device" onPress={() => router.push('/devices/add')} /></Surface>
        : device ? <DeviceAi key={device.id} device={device} /> : <Surface><Heading small align="left">Choose an available device</Heading><Copy>This device is no longer part of the selected controller profile.</Copy><Action label="Choose device" onPress={() => setChoosing(true)} /></Surface>}
    </ScrollView>
    <ConfirmationDialog visible={choosing} title="Choose device" onClose={() => setChoosing(false)}>
      <View style={{ gap: t.space.sm }}>{devices.map(item => <WorkspaceRow key={item.id} label={item.name} selected={item.id === device?.id} icon={item.controller ? 'server' : 'devices'} onPress={() => { setChoosing(false); router.setParams({ device: item.id }); }} />)}</View>
    </ConfirmationDialog>
  </View>;
}

function DeviceAi({ device }: { device: Device }) {
  const hub = useAgentHub(device.id, true), router = useRouter();
  const [tab, setTab] = useState<Tab>('conversations');
  const [stats, setStats] = useState(false), [reminders, setReminders] = useState(false), [tool, setTool] = useState<Tool | null>(null);
  const entry = useContentEntry(tab, true, { animateOnActivation: false });
  const data = hub.overview;
  const status = hub.loading ? 'Checking connection…' : hub.error ? 'Connection unavailable' : data ? connections[data.connection] : 'Not connected';
  const attention = data?.sessions.filter(session => ['blocked', 'error'].includes(session.status)) ?? [];
  const accessible = hub.signedIn && hub.eligible && !hub.denied;
  return <>
    <Choices label="AI view" value={tab} options={[{ value: 'conversations', label: 'Conversations' }, { value: 'attention', label: 'Attention' }, { value: 'tools', label: 'Tools' }]} onChange={setTab} />
    <View ref={entry} style={{ gap: t.space.lg }}>
      {!hub.controller ? <Surface><Heading small align="left">No AI connection for this device</Heading><Copy>SSH access and reachability do not connect its AI tools. This device needs its own connector; another machine’s activity will not appear here.</Copy><Action label="Open device settings" onPress={() => router.push({ pathname: '/devices/edit', params: { id: device.id } })} /></Surface>
        : !hub.signedIn || hub.denied ? <Surface><Heading small align="left">Sign in to view AI activity</Heading><Copy>Pairing keeps device controls available. This controller’s owner account is required for private AI activity.</Copy><Action label="Open Account" onPress={() => router.push('/account')} /></Surface>
          : !hub.eligible ? <Surface><Heading small align="left">Open this controller’s app</Heading><Copy>The selected profile does not match the signed-in controller. Switch to its app address before viewing AI activity.</Copy><Action label="Controller profiles" onPress={() => router.push('/profiles')} /></Surface> : null}
      {accessible && (hub.error || hub.loading || data?.stale || data && data.connection !== 'online') ? <Surface>
        <Copy error={!!hub.error} status={hub.loading}>{hub.error || (hub.loading ? 'Loading Herdr activity…' : `${status} · ${observationAge(data?.observedAt ?? null)}`)}</Copy>
        {!hub.loading ? <><Copy>{data?.generation ? 'Any activity below is last known, not a current observation.' : 'No current observation is available. Check the optional collector on this controller.'}</Copy><Action label="Retry connection" onPress={hub.refresh} /></> : null}
      </Surface> : null}
      {tab === 'conversations' ? <>
        <Surface><Heading small align="left">Conversation history isn’t connected</Heading><Copy>Connect each tool on this device before its chats can appear here. Detecting an app never enables message or image recording.</Copy><Action label="View tool connections" onPress={() => setTab('tools')} /></Surface>
        {accessible && data?.generation ? <View style={{ gap: t.space.sm }}>
          <Section title="Herdr session activity" action={<Action label="Details" onPress={() => setStats(true)} />} />
          <Copy>{connections[data.connection]} · {observationAge(data.observedAt)}. Session metadata only; tool identity and conversations are not reported.</Copy>
          {!data.sessions.length ? <Copy>No sessions observed. Start a session in Herdr, then refresh.</Copy> : data.sessions.slice(0, 8).map((session, index) => <WorkspaceRow key={session.id} label={`Session ${index + 1}`} detail={`${states[session.status]} · ${session.lifecycle === 'live' ? 'Live process' : 'Finished process'}`} icon="terminal" onPress={() => setStats(true)} />)}
          {data.sessions.length > 8 ? <Action label={`View all ${data.sessions.length} retained sessions`} onPress={() => setStats(true)} /> : null}
        </View> : null}
      </> : tab === 'attention' ? <>
        <Surface><Heading small align="left">Questions aren’t connected yet</Heading><Copy>A supported tool connector must supply the question and its current request identity before you can reply or attach an image here. A blocked status alone is not a question.</Copy><Action label="View tool connections" onPress={() => setTab('tools')} /></Surface>
        {accessible && data?.generation ? <View style={{ gap: t.space.sm }}>
          <Heading small align="left">Reported blocked or error</Heading>
          {!attention.length ? <Copy>No blocked or error status in this observation. This does not confirm there are no pending questions.</Copy> : attention.slice(0, 8).map(session => <WorkspaceRow key={session.id} label={`Session ${data.sessions.findIndex(s => s.id === session.id) + 1}`} detail={`${states[session.status]} · ${observationAge(session.observedAt)}`} icon="info" onPress={() => setStats(true)} />)}
          {attention.length > 8 ? <Action label="View all session statuses" onPress={() => setStats(true)} /> : null}
        </View> : null}
        <View style={{ gap: t.space.sm }}><Heading small align="left">Auto-confirm is off</Heading><Copy>No low-risk request types are connected or allowlisted. Commands, file changes and external actions always need your review.</Copy></View>
        {accessible && Platform.OS === 'web' ? <WorkspaceRow label="Prompt review reminders" detail="Local to this browser · Never auto-send" icon="schedule" onPress={() => setReminders(true)} /> : null}
      </> : <>
        <Copy>Connections belong to {device.name}. Recording requires separate permission for each tool on this device.</Copy>
        <Surface style={{ paddingVertical: t.space.sm, gap: 0 }}>{tools.map(name => <WorkspaceRow key={name} flat label={name} detail={name === 'Herdr' ? accessible ? `${status} · Metadata only` : 'Connection not verified' : name === 'Terminals' ? 'SSH workspace' : 'Connector not connected'} icon={name === 'Terminals' ? 'terminal' : name === 'Herdr' ? 'server' : 'chat'} onPress={() => name === 'Terminals' ? router.push({ pathname: '/devices/terminal', params: { id: device.id } }) : name === 'Herdr' ? setStats(true) : setTool(name)} />)}</Surface>
        <Copy>Herdr is one source alongside the other tools. Nodus will not create duplicate runs or collect conversations from an app just because it is detected.</Copy>
      </>}
    </View>
    <AgentHubPanel hub={hub} deviceId={device.id} deviceName={device.name} visible={stats} onClose={() => setStats(false)} />
    <ConfirmationDialog visible={reminders} title="Review reminders" subtitle={device.name} onClose={() => setReminders(false)}>{reminders && accessible ? <PromptReminders deviceId={device.id} /> : null}</ConfirmationDialog>
    <ConfirmationDialog visible={tool !== null} title={tool ?? 'Tool connection'} subtitle={device.name} onClose={() => setTool(null)} footer={<Action label="Done" onPress={() => setTool(null)} />}>
      <View style={{ gap: t.space.lg }}>
        <Heading small align="left">Connector not connected</Heading>
        <Copy>Nodus has no active {tool} detector or conversation connector for this device yet. Existing chats have not been scanned or imported.</Copy>
        <Heading small align="left">Recording stays off</Heading><Copy>When a supported connector is available, Nodus must ask before storing this tool’s messages or images. Discovery alone does not grant access.</Copy>
      </View>
    </ConfirmationDialog>
  </>;
}

function Section({ title, action }: { title: string; action: ReactNode }) {
  return <View style={{ flexDirection: 'row', alignItems: 'center', gap: t.space.md }}><View style={{ flex: 1, minWidth: 0 }}><Heading small align="left">{title}</Heading></View>{action}</View>;
}

function WorkspaceRow({ label, detail, icon, onPress, selected, flat = false }: { label: string; detail?: string; icon: Parameters<typeof UiIcon>[0]['name']; onPress: () => void; selected?: boolean; flat?: boolean }) {
  const { theme } = usePowerTheme();
  const [focused, setFocused] = useState(false);
  return <Pressable accessibilityRole="button" accessibilityLabel={detail ? `${label}: ${detail}` : label} aria-pressed={selected} onPress={onPress}
    onFocus={() => setFocused(keyboardFocusVisible())} onBlur={() => setFocused(false)}
    style={({ pressed }) => [styles.row, { backgroundColor: flat ? 'transparent' : theme.surfaceLow, borderColor: focused ? theme.text : 'transparent', opacity: pressed ? .75 : 1 }]}>
    <UiIcon name={icon} color={theme.accent} size={20} />
    <View style={{ flex: 1, minWidth: 0, gap: t.space.xs }}><Text style={[t.type.callout, { color: theme.text }]}>{label}</Text>{detail ? <Copy>{detail}</Copy> : null}</View>
    <UiIcon name={selected ? 'check' : 'next'} color={selected ? theme.accent : theme.textSecondary} size={18} />
  </Pressable>;
}
const styles = StyleSheet.create({
  page: { width: '100%', maxWidth: 760, alignSelf: 'center', paddingHorizontal: t.space.lg, paddingTop: t.space.md, paddingBottom: t.space.lg, gap: t.space.lg },
  row: { minHeight: 64, borderRadius: t.radius.input, borderWidth: 1, padding: t.space.md, flexDirection: 'row', alignItems: 'center', gap: t.space.md, cursor: 'pointer' },
});
