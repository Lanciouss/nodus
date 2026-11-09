import { useState } from 'react';
import { View } from 'react-native';
import { Text } from '@/components/premium/text';
import { Action, Choices, Copy, Heading } from '@/components/devices/settings-ui';
import { ConfirmationDialog } from '@/components/devices/confirmation-dialog';
import { Surface } from '@/components/premium/primitives';
import { usePowerTheme } from '@/theme/theme-context';
import { tokens as t } from '@/theme/tokens';
import { useAgentHub } from '@/data/use-agent-hub';
import { useRouter } from '@/components/power/use-motion-router';
import { useContentEntry } from '@/components/power/content-entry';
import { PromptReminders } from './prompt-reminders';

type Hub = ReturnType<typeof useAgentHub>;
const labels = { disabled: 'Not enabled', unconfigured: 'Setup needed', incompatible: 'Version mismatch', offline: 'Offline', stale: 'Last known', online: 'Connected' };
const statusLabels = { working: 'Working', idle: 'Idle', blocked: 'Blocked', error: 'Error reported', done: 'Done reported', unknown: 'Unknown' };
export function observationAge(at: number | null) {
  if (at === null) return 'No observation';
  const age = Math.max(0, Math.floor(Date.now() / 1000 - at));
  return age < 60 ? `${age}s ago` : age < 3600 ? `${Math.floor(age / 60)}m ago` : `${Math.floor(age / 3600)}h ago`;
}
export function HubSummary({ hub }: { hub: Hub }) {
  const { theme } = usePowerTheme();
  const data = hub.overview;
  if (!hub.controller || !hub.eligible || hub.error || !data) return <Text numberOfLines={2} accessibilityLiveRegion="polite" style={[t.type.caption, { color: theme.textSecondary }]}>{!hub.controller ? 'No Agent host linked to this device' : !hub.signedIn ? 'Owner sign-in required' : !hub.eligible ? 'Open this controller’s own app' : hub.loading ? 'Checking Agent stats…' : hub.error || 'No observation yet'}</Text>;
  if (data.connection !== 'online' || data.stale) return <Text style={[t.type.caption, { color: theme.textSecondary }]}>{labels[data.connection]} · {observationAge(data.observedAt)}</Text>;
  return <View style={{ flexDirection: 'row', gap: t.space.lg }}>
    {[['Working', data.counts.working], ['Attention', data.counts.blocked + data.counts.error], ['Unknown', data.counts.unknown]].map(([label, count]) => <View key={label} style={{ gap: 2 }}><Text style={[t.type.callout, { color: theme.text, fontVariant: ['tabular-nums'] }]}>{count}</Text><Text style={[t.type.caption, { color: theme.textSecondary }]}>{label}</Text></View>)}
  </View>;
}
export function AgentHubPanel({ hub, deviceId, deviceName, visible, onClose }: { hub: Hub; deviceId: string; deviceName: string; visible: boolean; onClose: () => void }) {
  const { theme } = usePowerTheme(), router = useRouter();
  const [tab, setTab] = useState<'stats' | 'questions' | 'prompts'>('stats');
  const [filter, setFilter] = useState<'all' | 'attention' | 'unknown'>('all');
  const [help, setHelp] = useState(false);
  const [sessionLimit, setSessionLimit] = useState(8), [eventLimit, setEventLimit] = useState(8);
  const entry = useContentEntry(tab, visible, { animateOnActivation: false });
  const data = hub.overview;
  const sessions = data?.sessions.filter(s => filter === 'all' || filter === 'attention' && ['blocked', 'error'].includes(s.status) || filter === 'unknown' && s.status === 'unknown') ?? [];
  return <ConfirmationDialog visible={visible} title={help ? 'Continue in Herdr' : 'AI stats'} subtitle={deviceName} onClose={() => help ? setHelp(false) : onClose()} footer={<Action label={help ? 'Back to stats' : 'Done'} onPress={() => help ? setHelp(false) : onClose()} />}>
    <View ref={entry} style={{ gap: t.space.xl }}>{help ? <><Copy>Open your independently configured Herdr client and connect to this Agent host. Use it for conversations, images, prompts and session control.</Copy><Copy>Nodus does not expose the Herdr socket or send commands from this monitoring panel.</Copy></> : <>
      <Choices label="Agent Hub view" value={tab} options={[{ value: 'stats', label: 'Statistics' }, { value: 'questions', label: 'Questions' }, { value: 'prompts', label: 'Prompts' }]} onChange={setTab} />
      {!hub.controller ? <><Heading small align="left">No Agent host linked</Heading><Copy>This device has no verified Herdr connection. Its controller’s sessions are not this device’s statistics.</Copy></> : !hub.signedIn || hub.denied ? <><Heading small align="left">Owner sign-in required</Heading><Copy>Device pairing keeps your power controls available. Agent metadata requires this controller’s owner account.</Copy><Action label="Open Account" onPress={() => { onClose(); router.push('/account'); }} /></> : !hub.eligible ? <Copy>Open this controller’s own app and select its profile to view its Agent host.</Copy> : tab === 'stats' ? <>
        {hub.loading ? <Copy status>Loading Agent stats…</Copy> : null}
        {hub.error ? <><Copy error>{hub.error} Previously loaded data, if shown, is last known.</Copy><Action label="Retry Agent stats" onPress={hub.refresh} /></> : null}
        {data ? <>
          <View style={{ flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', gap: t.space.md }}><View style={{ flex: 1, gap: t.space.xs }}><Heading small align="left">{data.hostLabel}</Heading><Copy>{labels[data.connection]}{data.stale && data.generation ? ' · Last known' : ''} · {observationAge(data.observedAt)}</Copy></View><Action label="Refresh" onPress={hub.refresh} /></View>
          {data.connection === 'disabled' ? <Copy>The optional Agent collector is not enabled. Device controls and terminals remain available.</Copy> : data.connection === 'unconfigured' ? <Copy>The collector configuration or snapshot could not be trusted. Ask the controller administrator to check Agent Hub setup.</Copy> : data.connection === 'incompatible' ? <Copy>The installed Herdr version is unsupported by this adapter. Use the reviewed version before reconnecting.</Copy> : data.connection === 'offline' || data.stale ? <Copy>The Agent host is not reporting fresh metadata. These observations do not confirm its current state.</Copy> : null}
          {data.generation ? <><Surface><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: t.space.xl }}>
            {(['total', 'live', 'finished', 'working', 'idle', 'blocked', 'error', 'done', 'unknown'] as const).map(key => <View key={key} style={{ minWidth: 100, flexGrow: 1, flexBasis: '25%', gap: t.space.xs }}><Text style={[t.type.title2, { color: theme.text, fontVariant: ['tabular-nums'] }]}>{data.counts[key]}</Text><Copy>{key === 'total' ? 'Retained' : key === 'live' ? 'Live processes' : key === 'finished' ? 'Finished processes' : statusLabels[key]}</Copy></View>)}
          </View></Surface>
          {data.sessionsTruncated ? <Copy>Showing the latest retained inventory, up to 64 sessions. Counts do not cover every session on the host.</Copy> : null}
          <Copy>“Done reported” is the program’s own status. A finished process does not prove the task succeeded. Agent identity, project, CPU, memory, token usage, cost and usage-reset time are not reported.</Copy>
          <Heading small align="left">Sessions</Heading>
          <Choices label="Show sessions" value={filter} options={[{ value: 'all', label: 'All' }, { value: 'attention', label: 'Attention' }, { value: 'unknown', label: 'Unknown' }]} onChange={value => { setFilter(value); setSessionLimit(8); }} />
          {!sessions.length ? <Copy>{data.sessions.length ? 'No sessions match this filter.' : 'No sessions have been observed. Start work in Herdr, then refresh.'}</Copy> : sessions.slice(0, sessionLimit).map(s => <View key={s.id} style={{ paddingVertical: t.space.md, gap: t.space.xs, borderBottomWidth: 1, borderColor: theme.border }}><Text style={[t.type.callout, { color: theme.text }]}>Session {data.sessions.findIndex(item => item.id === s.id) + 1} · {statusLabels[s.status]}</Text><Copy>{s.lifecycle === 'live' ? 'Live process' : 'Finished process'} · {observationAge(s.observedAt)} · Identity not reported</Copy></View>)}
          {sessions.length > sessionLimit ? <Action label={`Show more sessions · ${sessionLimit} of ${sessions.length}`} onPress={() => setSessionLimit(limit => limit + 8)} /> : null}
          <Heading small align="left">Recent activity</Heading>
          {!hub.activity?.events.length ? <Copy>No retained activity yet.</Copy> : hub.activity.events.slice(-eventLimit).reverse().map(e => <View key={`${hub.activity?.generation}:${e.cursor}`} style={{ gap: t.space.xs, paddingVertical: t.space.sm }}><Text style={[t.type.callout, { color: theme.text }]}>Session {e.type === 'status' ? `reported ${statusLabels[e.status].toLowerCase()}` : e.type}</Text><Copy>{observationAge(e.observedAt)}</Copy></View>)}
          {(hub.activity?.events.length ?? 0) > eventLimit ? <Action label="Show older activity" onPress={() => setEventLimit(limit => limit + 8)} /> : null}
          {hub.activity?.eventsTruncated ? <Copy>Activity is limited to the most recent 32 retained events.</Copy> : null}
          </> : <Copy>No observation available. Once the collector is configured and reporting, its statistics will appear here.</Copy>}
        </> : null}
      </> : tab === 'questions' ? <>
        <Heading small align="left">Questions and requests</Heading><Copy>No structured question feed is available from this adapter. “Blocked” is a status, not a question or permission request.</Copy>
        <Surface><Text style={[t.type.callout, { color: theme.text }]}>Auto-confirm · Off</Text><Copy>No low-risk request types are allowlisted yet. Shell commands, file changes and external actions always require your approval. No requests are approved here.</Copy></Surface>
        <Copy>Text replies and image exchange need a supported agent conversation connector. Continue in Herdr for now; Nodus does not read terminal text to recreate a chat.</Copy>
      </> : <PromptReminders deviceId={deviceId} />}
      <Action label="Continue in Herdr" onPress={() => setHelp(true)} />
    </>}</View>
  </ConfirmationDialog>;
}
