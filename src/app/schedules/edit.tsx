import { Text } from '@/components/premium/text';
import { tokens as designTokens } from '@/theme/tokens';
import { useEffect, useRef, useState } from 'react';
import { useLocalSearchParams } from 'expo-router';
import { useRouter } from '@/components/power/use-motion-router';
import { KeyboardAvoidingView, Platform, Pressable, ScrollView, View } from 'react-native';
import { Action, Choices, ConfigurationGate, Copy, Field, Heading, settingsStyles as styles } from '@/components/devices/settings-ui';
import { EditorSheet, useEditorGuard } from '@/components/devices/editor-sheet';
import { useDeviceConfiguration } from '@/data/configuration-context';
import { activePairing, executeOperation, prepareOperation, PreparedOperation, readOperation, ScheduleRule } from '@/data/controller-api';
import { controllerErrorMessage } from '@/data/controller-error';
import { useRemoteDevice } from '@/data/use-remote-device';
import { displayClock, displayOccurrence, parseClock } from '@/domain/time';
import { usePowerTheme } from '@/theme/theme-context';
import { keyboardFocusVisible } from '@/components/power/focus-visible';

const weekdays = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];
const datePattern = /^\d{4}-\d{2}-\d{2}$/;
function validDate(value: string): boolean {
  if (!datePattern.test(value)) return false;
  const [year, month, day] = value.split('-').map(Number);
  const date = new Date(Date.UTC(year, month - 1, day));
  return date.getUTCFullYear() === year && date.getUTCMonth() + 1 === month && date.getUTCDate() === day;
}

export default function EditScheduleScreen() {
  const { id, kind } = useLocalSearchParams<{ id: string; kind: string }>();
  const { config } = useDeviceConfiguration();
  const name = config?.devices.find(device => device.id === id)?.name;
  return <EditorSheet title={kind === 'boot' ? 'Auto boot' : 'Auto shutdown'} subtitle={name ? `${name} · Asia/Manila` : undefined}><ScheduleEditor /></EditorSheet>;
}
function ScheduleEditor() {
  const { id, kind } = useLocalSearchParams<{ id: string; kind: string }>();
  const { config } = useDeviceConfiguration();
  const router = useRouter();
  const { theme } = usePowerTheme();
  const device = config?.devices.find((item) => item.id === id);
  const remote = useRemoteDevice(config ?? null, device);
  const schedule = kind === 'boot' || kind === 'shutdown' ? remote.status?.schedules[kind] : null;
  const [draft, setDraft] = useState<ScheduleRule | null>(null);
  const [clock, setClock] = useState('');
  const [expectedRevision, setExpectedRevision] = useState<string | null>(null);
  const [prepared, setPrepared] = useState<PreparedOperation | null>(null);
  const [busy, setBusy] = useState(false);
  const [uncertain, setUncertain] = useState(false);
  const [saved, setSaved] = useState(false);
  const [savedNext, setSavedNext] = useState<string | null>(null);
  const scroll = useRef<ScrollView>(null);
  const [focusedDay, setFocusedDay] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (schedule && expectedRevision === null) {
      setDraft({ ...schedule.rule });
      setClock(displayClock(schedule.rule.time));
      setExpectedRevision(schedule.revision);
    }
  }, [schedule, expectedRevision]);

  useEffect(() => { if (error || saved || prepared) scroll.current?.scrollTo({ y: 0, animated: false }); }, [error, saved, prepared]);
  const leave = () => router.replace({ pathname: '/devices/detail', params: { id } });
  const requestLeave = useEditorGuard({ busy, dirty: !saved && !!draft && !!schedule && (JSON.stringify(draft) !== JSON.stringify(schedule.rule) || clock !== displayClock(schedule.rule.time)), leave });

  function patch(value: Partial<ScheduleRule>) {
    setError(null);
    setDraft((current) => current ? { ...current, ...value } : current);
    setPrepared(null);
  }

  async function review() {
    if (!draft || !remote.connection || !expectedRevision || busy) return;
    setError(null);
    const time = parseClock(clock);
    if (!time) { setError('Enter a time such as 8:50 AM.'); return; }
    if (!validDate(draft.start_date)) {
      setError('Enter a valid start date as YYYY-MM-DD.'); return;
    }
    if (draft.mode !== 'once' && draft.end_date && (!validDate(draft.end_date))) {
      setError('Enter a valid end date as YYYY-MM-DD, or leave it blank.'); return;
    }
    if (draft.mode !== 'once' && draft.end_date && draft.end_date < draft.start_date) { setError('End date must be on or after the start date.'); return; }
    if (draft.mode === 'custom' && !draft.days.length) { setError('Choose at least one day.'); return; }
    const proposed: ScheduleRule = { ...draft, time, end_date: draft.mode === 'once' ? draft.start_date : draft.end_date || null };
    setBusy(true);
    try {
      const pairing = await activePairing(remote.connection.controller.id, remote.connection.baseUrl);
      if (!pairing) throw new Error('Pair the controller first.');
      setPrepared(await prepareOperation(pairing, remote.connection.remoteId, 'applySchedule', { kind, expectedRevision, schedule: proposed }));
      setDraft(proposed);
    } catch (cause) { setError(controllerErrorMessage(cause, 'Could not review this schedule. Check the controller and try again.')); }
    finally { setBusy(false); }
  }

  async function apply() {
    if (!prepared || !remote.connection || busy || uncertain) return;
    setBusy(true); setError(null);
    const requestId = `schedule-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 12)}`;
    try {
      const pairing = await activePairing(remote.connection.controller.id, remote.connection.baseUrl);
      if (!pairing) throw new Error('Pair the controller first.');
      let result;
      try { result = await executeOperation(pairing, prepared.confirmationId, requestId); }
      catch {
        try { result = await readOperation(pairing, requestId); }
        catch { result = { state: 'unconfirmed' as const, result: null }; }
      }
      if (result.state === 'acknowledged') {
        setSavedNext(prepared.previewNext ?? null);
        setPrepared(null);
        setSaved(true);
      } else if (result.state === 'rejected') {
        setPrepared(null);
        setError(typeof result.result?.message === 'string' ? result.result.message : 'The controller rejected this schedule. Reopen it before retrying.');
      } else {
        setUncertain(true);
        setPrepared(null);
        setError('Outcome unconfirmed. Return to the device and refresh before editing again.');
      }
    } catch (cause) {
      setUncertain(true);
      setError('The controller did not confirm whether the schedule was saved. Return to the device and refresh before editing again.');
    } finally { setBusy(false); }
  }

  return <ConfigurationGate><KeyboardAvoidingView style={{ flex: 1 }} behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
    <ScrollView ref={scroll} testID="editor-body-scroll" contentContainerStyle={styles.editorBody} keyboardShouldPersistTaps="handled">
      {!device ? <Copy>This device is no longer in your settings.</Copy> : null}
      {remote.error ? <Copy error>{remote.error}</Copy> : null}
      {error && !/time such as|start date|end date/i.test(error) ? <Copy error>{error}</Copy> : null}
      {saved && device ? <View style={[styles.panel, { borderColor: theme.accent, backgroundColor: theme.surfaceLow }]}>
        <Heading small>{kind === 'boot' ? 'Auto boot' : 'Auto shutdown'} saved for {device.name}</Heading>
        <Copy status>Next event: {displayOccurrence(savedNext)}</Copy>
      </View> : prepared && draft && device ? <View style={{ gap: designTokens.space.lg }}>
          <Heading small>Review before applying</Heading>
          <Copy>{device.name} · {kind === 'boot' ? 'Auto boot' : 'Auto shutdown'} · {draft.enabled ? 'On' : 'Off'}</Copy>
          <Copy>{displayClock(draft.time)} · {draft.mode === 'once' ? 'Once' : draft.mode === 'daily' ? 'Every day' : draft.mode === 'weekdays' ? 'Weekdays' : draft.days.map(day => weekdays[day]).join(', ')}</Copy>
          <Copy>{draft.start_date}{draft.mode !== 'once' ? ` to ${draft.end_date || 'no end date'}` : ''} · Asia/Manila</Copy>
          <Copy>{prepared.summary}</Copy>
          <Copy>Next occurrence: {displayOccurrence(prepared.previewNext ?? null)}</Copy>
        </View> : draft && device && (kind === 'boot' || kind === 'shutdown') ? <>
        <Choices disabled={busy} label={kind === 'boot' ? 'Auto boot schedule' : 'Auto shutdown schedule'} value={draft.enabled ? 'on' : 'off'} options={[{ value: 'on', label: 'On' }, { value: 'off', label: 'Off' }]}
          onChange={(value) => patch({ enabled: value === 'on' })} />
        <Field editable={!busy} required error={error?.includes("time such as") ? error : undefined} label="Time" hint="12-hour time, such as 8:50 AM." value={clock} onChangeText={(value) => { setClock(value); setPrepared(null); setError(null); }} placeholder="8:50 AM" />
        <Choices<ScheduleRule['mode']> disabled={busy} label="Repeat" value={draft.mode} options={[
          { value: 'once', label: 'Once' }, { value: 'daily', label: 'Every day' }, { value: 'weekdays', label: 'Weekdays' }, { value: 'custom', label: 'Custom days' },
        ]} onChange={(mode) => patch({ mode })} />
        {draft.mode === 'custom' ? <View style={styles.field}>
          <Copy>Days</Copy>
          <View style={styles.options}>{weekdays.map((day, index) => <Pressable key={day} onFocus={() => setFocusedDay(keyboardFocusVisible() ? index : null)} onBlur={() => setFocusedDay(null)} accessibilityRole="button" disabled={busy} aria-pressed={draft.days.includes(index)} accessibilityState={{ selected: draft.days.includes(index), disabled: busy }}
            onPress={() => patch({ days: draft.days.includes(index) ? draft.days.filter((item) => item !== index) : [...draft.days, index].sort() })}
            style={({ pressed }) => [styles.option, { flexBasis: '20%', flexGrow: 1, backgroundColor: draft.days.includes(index) ? theme.accentSoft : theme.surfaceLow, borderColor: focusedDay === index ? theme.text : draft.days.includes(index) ? theme.accent : theme.borderStrong, transform: [{ scale: pressed ? .985 : 1 }] }]}>
            <Text style={{ color: theme.text }}>{day}</Text>
          </Pressable>)}</View>
        </View> : null}
        <View style={{ flexDirection: 'row', alignItems: 'flex-start', gap: designTokens.space.md }}>
          <View style={{ flex: 1, minWidth: 0 }}><Field editable={!busy} required error={error?.includes("start date") ? error : undefined} label="Start date" hint="YYYY-MM-DD" placeholder="YYYY-MM-DD" value={draft.start_date} onChangeText={(start_date) => patch({ start_date })} /></View>
          {draft.mode !== 'once' ? <View style={{ flex: 1, minWidth: 0 }}><Field editable={!busy} error={error?.toLowerCase().includes("end date") ? error : undefined} label="End date" hint="Optional" placeholder="No end date" value={draft.end_date ?? ''} onChangeText={(end_date) => patch({ end_date: end_date || null })} /></View> : null}
        </View>
        {schedule?.next ? <Copy>Currently saved next event: {displayOccurrence(schedule.next)}</Copy> : null}
        {draft.skip_occurrence ? <Copy>A single occurrence is currently skipped. Applying changes keeps that skip unless the controller reports otherwise.</Copy> : null}
      </> : device ? <Copy>{remote.loading ? 'Loading saved schedule…' : 'This schedule is unavailable. Refresh the device and try again.'}</Copy> : null}
    </ScrollView>
    <View style={[styles.footer, { backgroundColor: theme.surface, borderColor: theme.border }]}>
      {saved ? <View style={{ flex: 1 }}><Action label="Back to device" primary onPress={requestLeave} /></View> : <>
        <View style={{ flex: 1 }}><Action label={prepared ? 'Edit' : 'Cancel'} disabled={busy} onPress={prepared ? () => setPrepared(null) : requestLeave} /></View>
        {draft && device ? <View style={{ flex: 2 }}><Action label={prepared ? busy ? 'Applying…' : 'Apply schedule' : busy ? 'Reviewing…' : 'Review changes'} primary disabled={busy || uncertain} onPress={() => { void (prepared ? apply() : review()); }} /></View> : null}
      </>}
    </View>
  </KeyboardAvoidingView></ConfigurationGate>;
}
