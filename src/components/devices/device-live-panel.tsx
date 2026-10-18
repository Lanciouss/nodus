import { Text } from '@/components/premium/text';
import { useEffect, useState } from 'react';
import { useRouter } from '@/components/power/use-motion-router';
import { StyleSheet, View } from 'react-native';
import { Action, Copy } from './settings-ui';
import { ScheduleSummary } from './schedule-summary';
import { ConfirmationDialog } from './confirmation-dialog';
import { KineticButton, KineticState } from '@/components/power/kinetic-button';
import { activePairing, executeOperation, OperationAction, prepareOperation, PreparedOperation, readOperation, unpairController } from '@/data/controller-api';
import { useRemoteDevice } from '@/data/use-remote-device';
import { Configuration, Device } from '@/domain/devices';
import { displayClock, displayOccurrence } from '@/domain/time';
import { usePowerTheme } from '@/theme/theme-context';
import { controllerErrorMessage } from '@/data/controller-error';
import { OrbitAction, RadialControls } from '@/components/workspace/radial-controls';
import { tokens as t } from '@/theme/tokens';
import { StatusChip } from '@/components/premium/primitives';

type Pending = { action: OperationAction; confirmation: PreparedOperation };

export function DeviceLivePanel({ config, device, remote }: { config: Configuration; device: Device; remote: ReturnType<typeof useRemoteDevice> }) {
  const router = useRouter();
  const { theme } = usePowerTheme();
  const [paired, setPaired] = useState(false);
  const [pending, setPending] = useState<Pending | null>(null);
  const [busy, setBusy] = useState(false);
  const [kinetic, setKinetic] = useState<KineticState>('idle');
  const [activeAction, setActiveAction] = useState<OperationAction | null>(null);
  const [confirmDisconnect, setConfirmDisconnect] = useState(false);
  const [detailsOpen, setDetailsOpen] = useState(false);
  const [scheduleKind, setScheduleKind] = useState<'boot' | 'shutdown' | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const apiUrl = config.connections.find((item) => item.controllerId === device.id)?.baseUrl;

  useEffect(() => {
    let active = true;
    if (device.controller && apiUrl) void activePairing(device.id, apiUrl).then((value) => { if (active) setPaired(!!value); });
    else setPaired(false);
    return () => { active = false; };
  }, [device.id, device.controller, apiUrl]);

  async function refresh() {
    const checked = await remote.refresh();
    if (checked) { setKinetic('idle'); setActiveAction(null); }
  }

  async function disconnect() {
    if (!apiUrl || busy) return;
    setBusy(true); setMessage(null);
    try {
      const pairing = await activePairing(device.id, apiUrl);
      if (!pairing) throw new Error('This phone is not paired.');
      await unpairController(device.id, pairing);
      setPaired(false);
      setConfirmDisconnect(false);
      setMessage('This phone was disconnected from the controller.');
      void remote.refresh();
    } catch (cause) { setMessage(controllerErrorMessage(cause, 'Could not disconnect this phone. Check the controller and try again.')); }
    finally { setBusy(false); }
  }

  async function prepare(action: OperationAction, params: Record<string, unknown> = {}) {
    if (!remote.connection || busy || kinetic === 'unconfirmed') return;
    setBusy(true); setMessage(null);
    setActiveAction(action);
    try {
      const pairing = await activePairing(remote.connection.controller.id, remote.connection.baseUrl);
      if (!pairing) throw new Error('Pair the controller first.');
      const confirmation = await prepareOperation(pairing, remote.connection.remoteId, action, params);
      setPending({ action, confirmation });
      setScheduleKind(null); setDetailsOpen(false);
    } catch (cause) { setActiveAction(null); setMessage(controllerErrorMessage(cause, 'Could not review this action. Check the controller and try again.')); }
    finally { setBusy(false); }
  }

  async function execute() {
    if (!remote.connection || !pending || busy) return;
    setBusy(true); setMessage(null);
    setKinetic(pending.action === 'cancel' ? 'cancelling' : 'pending');
    const requestId = `action-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 12)}`;
    try {
      const pairing = await activePairing(remote.connection.controller.id, remote.connection.baseUrl);
      if (!pairing) throw new Error('Pair the controller first.');
      let result;
      try { result = await executeOperation(pairing, pending.confirmation.confirmationId, requestId); }
      catch {
        try { result = await readOperation(pairing, requestId); }
        catch { result = { state: 'unconfirmed' as const, result: null }; }
      }
      if (result.state === 'acknowledged') {
        setKinetic('success');
        setMessage(typeof result.result?.message === 'string' ? result.result.message : outcomeText(result.result?.outcome));
        void refresh();
      } else if (result.state === 'rejected') {
        setKinetic('failure');
        setMessage(typeof result.result?.message === 'string' ? result.result.message : 'The controller rejected this action. Refresh its status before trying again.');
      } else {
        setKinetic('unconfirmed');
        setMessage('The controller did not confirm the result. Refresh this device before sending another power command.');
      }
    } catch (cause) {
      setKinetic('unconfirmed');
      setMessage('The controller did not confirm the result. Refresh this device before sending another power command.');
    } finally { setPending(null); setBusy(false); }
  }

  const status = remote.status;
  const wakeMatches = status?.wakeConfiguration && device.wake.method === 'wol'
    && device.wake.mac.toUpperCase() === status.wakeConfiguration.mac.toUpperCase()
    && device.wake.broadcast === status.wakeConfiguration.broadcast
    && device.wake.port === status.wakeConfiguration.port
    && device.wake.senderId === device.controllerId;
  const selectedSchedule = scheduleKind ? status?.schedules[scheduleKind] : null;
  const selectedScheduleStale = !!remote.error || status?.reachability === 'unavailable' && selectedSchedule?.owner === 'device';
  const closePanel = () => { setDetailsOpen(false); setScheduleKind(null); setConfirmDisconnect(false); setPending(null); if (kinetic === 'idle') setActiveAction(null); };
  return <View style={localStyles.panel}>
    {device.controller && apiUrl && !paired ? <Action label="Pair controller" onPress={() => router.push({ pathname: '/devices/pair', params: { id: device.id } })} /> : null}
    <View style={[localStyles.notice, { backgroundColor: theme.surfaceLow, borderColor: theme.border }, status && !remote.error && status.reachability === 'reachable' && { backgroundColor: t.paint.ctransparent, borderColor: t.paint.ctransparent, paddingHorizontal: t.space.none, paddingVertical: t.space.none }]}>
      <View style={{ flexDirection: 'row', alignItems: 'center', gap: t.space.md }}>
        <View style={{ flex: 1, minWidth: 0 }}>
          <StatusChip state={remote.error ? 'unknown' : status?.reachability === 'reachable' ? 'reachable' : status?.reachability === 'unavailable' ? 'unavailable' : 'unknown'} label={remote.error ? 'Status unconfirmed' : remote.loading && !status ? 'Checking controller' : status?.reachability === 'reachable' ? 'Reachable' : status?.reachability === 'unavailable' ? 'Device unavailable' : 'Connection needed'} />
        </View>
        {remote.connection ? <Action label={remote.loading ? 'Refreshing…' : 'Refresh'} disabled={remote.loading} onPress={() => { void refresh(); }} /> : null}
      </View>
      {!status ? <Copy error={!!remote.error}>{remote.error ?? (remote.connection ? 'Checking the controller…' : 'Pair the controller and choose a target in Edit device.')}</Copy> : null}
      {remote.error && status ? <Copy error>{remote.error} Displayed data is last-known.</Copy> : null}
      {status?.reachability === 'unavailable' ? <Copy>Unavailable does not prove it is off.</Copy> : null}
      {status?.statusError ? <Copy error>{status.statusError}</Copy> : null}
      {status?.schedulerReady === false ? <Copy error>The device responded, but its shutdown scheduler is unavailable. Check its power-agent service, then refresh.</Copy> : null}
    </View>
    {message ? <Copy status error={kinetic === 'failure' || kinetic === 'unconfirmed'}>{message}</Copy> : null}
    {status ? <>
      {status.capabilities.wakeNow && !wakeMatches ? <Copy>Wake settings must match the controller. Check Device settings.</Copy> : null}
      {status.pending ? <Copy>Shutdown request active. Cancel applies only to this request.</Copy> : null}
      <RadialControls controller={!!device.controller} osId={status.os?.id} idLike={status.os?.idLike}>
        {status.capabilities.wakeNow && wakeMatches ? <OrbitAction icon="wake" label={busy && !pending && activeAction === 'wake' ? 'Preparing…' : 'Wake now'} state={activeAction === 'wake' ? kinetic : 'idle'} disabled={busy || !!remote.error || kinetic === 'unconfirmed'} onPress={() => { void prepare('wake'); }} /> : null}
        {status.reachability === 'reachable' && status.capabilities.keepOnToday ? <OrbitAction icon="schedule" label={busy && !pending && activeAction === 'keep' ? 'Preparing…' : 'Keep on today'} state={activeAction === 'keep' ? kinetic : 'idle'} disabled={busy || !!remote.error || kinetic === 'unconfirmed'} onPress={() => { void prepare('keep'); }} /> : null}
        {status.reachability === 'reachable' && status.capabilities.shutdownNow ? <OrbitAction icon="power" label={busy && !pending && activeAction === 'shutdown' ? 'Preparing…' : 'Shut down'} tone="danger" state={activeAction === 'shutdown' ? kinetic : 'idle'} disabled={busy || !!remote.error || kinetic === 'unconfirmed'} onPress={() => { void prepare('shutdown'); }} /> : null}
        {status.pending && status.capabilities.cancelShutdown ? <OrbitAction icon="close" label={busy && !pending && activeAction === 'cancel' ? 'Preparing…' : 'Cancel shutdown'} tone="warning" state={activeAction === 'cancel' ? kinetic : 'idle'} disabled={busy || !!remote.error || kinetic === 'unconfirmed'} onPress={() => { void prepare('cancel', { key: status.pending!.key }); }} /> : null}
        <OrbitAction icon="terminal" label="Terminal" onPress={() => router.push({ pathname: '/devices/terminal', params: { id: device.id } })} />
      </RadialControls>
      {(['boot', 'shutdown'] as const).map(kind => {
        const schedule = status.schedules[kind];
        return <ScheduleSummary key={kind} id={device.id} kind={kind} schedule={schedule}
          stale={!!remote.error || status.reachability === 'unavailable' && schedule?.owner === 'device'}
          onPress={() => { setScheduleKind(kind); setMessage(null); }} />;
      })}
      <Action label="Status & events" onPress={() => setDetailsOpen(true)} />
    </> : null}
    <ConfirmationDialog visible={detailsOpen || !!scheduleKind || confirmDisconnect || !!pending} busy={busy} onClose={closePanel}
      title={pending ? confirmationTitle(pending.action, device.name) : confirmDisconnect ? `Disconnect from ${device.name}?` : scheduleKind ? scheduleKind === 'boot' ? 'Auto boot' : 'Auto shutdown' : 'Status & events'}
      subtitle={pending || confirmDisconnect ? undefined : device.name}
      footer={pending ? <>
        <Action label={busy ? 'Sending…' : confirmationButton(pending.action)} disabled={busy} primary={pending.action !== 'shutdown'} danger={pending.action === 'shutdown'} onPress={() => { void execute(); }} />
        <Action label="Go back" disabled={busy} onPress={closePanel} />
      </> : confirmDisconnect ? <>
        <Action label={busy ? 'Disconnecting…' : 'Disconnect this phone'} danger disabled={busy} onPress={() => { void disconnect(); }} />
        <Action label="Keep connected" disabled={busy} onPress={closePanel} />
      </> : scheduleKind ? <>
        {selectedSchedule ? <View style={{ flexDirection: 'row', gap: t.space.sm }}>
          <View style={{ flex: 1 }}><Action label={`Edit auto ${scheduleKind}`} primary disabled={busy || selectedScheduleStale} onPress={() => { setScheduleKind(null); router.push({ pathname: '/schedules/edit', params: { id: device.id, kind: scheduleKind } }); }} /></View>
          {selectedSchedule.next ? <View style={{ flex: 1 }}><Action label={busy ? 'Preparing…' : 'Skip next event'} disabled={busy || selectedScheduleStale || kinetic === 'unconfirmed'} onPress={() => { void prepare('skip', { kind: scheduleKind, expectedRevision: selectedSchedule.revision }); }} /></View> : null}
        </View> : null}
        <Action label="Done" disabled={busy} onPress={closePanel} />
      </> : <Action label="Done" onPress={closePanel} />}>
      {pending ? <>
        <Copy>{confirmationDetail(pending.action, device.name)}</Copy><Copy>{pending.confirmation.summary}</Copy>
        {pending.action === 'shutdown' && device.controller ? <Copy>Controls and wake requests through this controller will be unavailable while it is off. If it hosts this app, you may also be unable to reopen the app until it boots again.</Copy> : null}
        <Copy>This confirmation expires in two minutes.</Copy>
      </> : confirmDisconnect ? <>
        <Copy>This removes this phone’s access. Other phones and schedules are unaffected. You will need a new pairing code to reconnect.</Copy>
        {message ? <Copy error>{message}</Copy> : null}
      </> : scheduleKind ? <>
        {selectedSchedule ? <>
          <Copy>{selectedSchedule.rule.enabled ? 'On' : 'Off'} · {displayClock(selectedSchedule.rule.time)} · Asia/Manila</Copy>
          <Copy>Next: {displayOccurrence(selectedSchedule.next)}</Copy>
          {selectedScheduleStale ? <Copy error>These settings are last-known. Close this panel and refresh the device before making changes.</Copy> : null}
          {message ? <Copy error>{message}</Copy> : null}
        </> : <Copy>Refresh this device to check the schedule.</Copy>}
      </> : <>
        {status?.os?.name ? <Copy>Operating system: {status.os.name}</Copy> : null}
        {status?.uptimeSeconds != null ? <Copy>Uptime: {Math.floor(status.uptimeSeconds / 3600)}h {Math.floor(status.uptimeSeconds % 3600 / 60)}m</Copy> : null}
        {status?.rtcAlarm ? <Copy>Hardware alarm: {status.rtcAlarm.state === 'armed' ? displayOccurrence(status.rtcAlarm.at) : status.rtcAlarm.state === 'clear' ? 'Not armed' : 'Unable to read'}</Copy> : null}
        {status?.events.length ? status.events.slice(-5).reverse().map(event => <Copy key={event.id}>{displayOccurrence(event.at)} · {event.text}</Copy>) : <Copy>No recent events reported.</Copy>}
        {device.controller && apiUrl && paired ? <Action label="Disconnect this phone" danger onPress={() => { setDetailsOpen(false); setConfirmDisconnect(true); }} /> : null}
      </>}
    </ConfirmationDialog>
  </View>;
}

function confirmationTitle(action: OperationAction, name: string): string {
  switch (action) {
    case 'wake': return `Wake ${name}?`;
    case 'shutdown': return `Shut down ${name}?`;
    case 'cancel': return `Cancel ${name}’s shutdown?`;
    case 'keep': return `Keep ${name} on today?`;
    case 'skip': return `Skip ${name}’s next schedule?`;
    default: return `Apply changes to ${name}?`;
  }
}

function confirmationDetail(action: OperationAction, name: string): string {
  switch (action) {
    case 'wake': return `The controller will send a wake packet to ${name}. A sent packet does not confirm that it turned on.`;
    case 'shutdown': return `${name} will receive a shutdown request. Save open work on that machine; you can cancel during the controller’s cancellation window.`;
    case 'cancel': return `This cancels only the current shutdown request for ${name}. Future schedules stay in place.`;
    case 'keep': return `This skips today’s automatic shutdown for ${name}. Future days are unchanged.`;
    case 'skip': return `Only the next scheduled event for ${name} will be skipped. Later events remain scheduled.`;
    default: return `The controller will save these changes for ${name}.`;
  }
}

function confirmationButton(action: OperationAction): string {
  switch (action) {
    case 'wake': return 'Send wake packet';
    case 'shutdown': return 'Request shutdown';
    case 'cancel': return 'Cancel shutdown request';
    case 'keep': return 'Keep on today';
    case 'skip': return 'Skip next event';
    default: return 'Apply changes';
  }
}

function outcomeText(value: unknown): string {
  switch (value) {
    case 'packet_sent': return 'Wake packet sent. Refresh to check reachability.';
    case 'cancelled': return 'Shutdown cancelled.';
    case 'not_active': return 'That shutdown request is no longer active.';
    case 'kept_on_today': return 'Today’s automatic shutdown has been skipped.';
    case 'no_occurrence': return 'No shutdown is scheduled for today.';
    case 'saved': return 'Schedule saved.';
    default: return 'Request acknowledged. Refresh to check current state.';
  }
}

const localStyles = StyleSheet.create({
  panel: { gap: t.space.md, flexShrink: 0 },
  notice: { borderWidth: StyleSheet.hairlineWidth, borderRadius: t.radius.button, padding: t.space.md, gap: t.space.sm },
  section: { gap: t.space.md, flexShrink: 0 },
  commands: { flexDirection: 'row', flexWrap: 'wrap', gap: t.space.md },
  command: { flexBasis: '44%', flexGrow: 1, flexShrink: 0, minWidth: 130 },
});
