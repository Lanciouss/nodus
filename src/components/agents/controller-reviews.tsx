import { useRef, useState } from 'react';
import { Platform, View } from 'react-native';
import { Action, Copy, Field, Heading } from '@/components/devices/settings-ui';
import { ConfirmationDialog } from '@/components/devices/confirmation-dialog';
import type { AiControl } from '@/data/use-ai-control';
import { reviewDraftError, type ReviewCreate } from '@/data/ai-control';
import { reviewTime } from '@/domain/prompt-reminders';
import { tokens as t } from '@/theme/tokens';
import { AiRow } from './ai-controls-ui';

const stateLabel = { scheduled: 'Scheduled', due: 'Ready for review', invalidated: 'Needs renewed review', canceled: 'Canceled', acknowledged: 'Reviewed' };
export function ControllerReviews({ control }: { control: AiControl }) {
  const [editor, setEditor] = useState<'closed' | 'open' | 'closing'>('closed'), [selected, setSelected] = useState<string | null>(null), [canceling, setCanceling] = useState(false);
  const restoreFocus = useRef(false), listId = `ai-reviews-${control.device?.id}`;
  const closeReview = () => { restoreFocus.current = true; setSelected(null); setCanceling(false); };
  const records = control.reviews?.records.filter(r => r.deviceId === control.device?.id) ?? [];
  const pending = records.filter(r => !['canceled', 'acknowledged'].includes(r.state));
  const [history, setHistory] = useState(false);
  const record = records.find(r => r.id === selected);
  return <View nativeID={listId} tabIndex={-1} accessibilityLabel="Prompt reviews" style={{ gap: t.space.lg }}>
    <View style={{ gap: t.space.sm }}><Heading small align="left">Prompt reviews</Heading>
      <Copy>Save a prompt and a time to review it. It stays on this controller and is never sent automatically.</Copy></View>
    <Action label="Schedule a review" primary disabled={control.busy || !control.reviews || control.reviews.records.length >= 128} onPress={() => setEditor('open')} />
    {control.reviews && !pending.length ? <Copy>No pending reviews for this device.</Copy> : null}
    {pending.map(r => <AiRow key={r.id} title={stateLabel[r.state]} detail={formatTime(r.dueAt)} onPress={() => { setSelected(r.id); setCanceling(false); }} />)}
    {records.some(r => ['canceled', 'acknowledged'].includes(r.state)) ? <><Action label={history ? 'Hide closed reviews' : 'Show closed reviews'} onPress={() => setHistory(!history)} />
      {history ? records.filter(r => ['canceled', 'acknowledged'].includes(r.state)).map(r => <AiRow key={r.id} title={stateLabel[r.state]} detail={formatTime(r.dueAt)} onPress={() => { setSelected(r.id); setCanceling(false); }} />) : null}</> : null}
    {control.reviews && control.reviews.records.length >= 128 ? <Copy error>Controller review storage is full, including closed items. No more reviews can be saved. Contact the administrator; canceling does not free a slot.</Copy> : null}
    <Copy>Due items appear here while Nodus is open. Background alerts and usage-limit detection are unavailable. Workspace changes, including saved appearance, invalidate pending reviews.</Copy>
    {editor !== 'closed' && control.device ? <ReviewEditor control={control} visible={editor === 'open'} onClose={() => setEditor('closing')} onClosed={() => setEditor('closed')} /> : null}
    <ConfirmationDialog visible={selected !== null} title={canceling ? 'Cancel this review?' : record ? stateLabel[record.state] : 'Review unavailable'} subtitle={control.device?.name} busy={control.busy}
      onClose={closeReview} onClosed={() => {
        if (restoreFocus.current && Platform.OS === 'web') requestAnimationFrame(() => {
          const focused = document.activeElement;
          if (document.visibilityState !== 'hidden' && !document.querySelector('[role="dialog"]') && (!focused || focused === document.body || !focused.getClientRects().length)) document.getElementById(listId)?.focus();
        });
        restoreFocus.current = false;
      }} footer={canceling ? <><Action label="Keep review" onPress={() => setCanceling(false)} /><Action label={control.busy ? 'Canceling…' : 'Cancel review'} danger disabled={control.busy || !record} onPress={() => { if (record) void control.transition(record.id, 'cancel').then(ok => { if (ok) closeReview(); }); }} /></>
        : record ? <>{record.state === 'due' ? <Action label={control.busy ? 'Saving…' : 'Mark reviewed — do not send'} primary disabled={control.busy} onPress={() => { void control.transition(record.id, 'acknowledge').then(ok => { if (ok) closeReview(); }); }} /> : null}
          {['due', 'scheduled', 'invalidated'].includes(record.state) ? <Action label="Cancel this review" disabled={control.busy} onPress={() => setCanceling(true)} /> : null}</> : undefined}>
      {canceling ? <Copy>This closes the saved review. It does not stop a running session, delete a chat or change a power schedule. Closed items still occupy storage.</Copy> : record ? <>
        <Copy>{formatTime(record.dueAt)}</Copy>
        {record.prompt !== undefined ? <Copy>{record.prompt}</Copy> : <Copy>The workspace or device changed. Its old prompt is hidden. Create a new review after checking the destination.</Copy>}
        <Copy>Marking reviewed records that you checked it. It does not authorize or send anything to an AI tool.</Copy>
      </> : <Copy>Refresh the list to view this review. Cached prompt text has been cleared.</Copy>}
      {control.notice ? <Copy status>{control.notice}</Copy> : null}
      {control.error ? <><Copy error>{control.error}</Copy><Action label="Refresh review data" disabled={control.busy || control.loading} onPress={control.refresh} /></> : null}
    </ConfirmationDialog>
  </View>;
}
function localTime(value: number) {
  const date = new Date(value), pad = (n: number) => String(n).padStart(2, '0');
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}`;
}
function ReviewEditor({ control, visible, onClose, onClosed }: { control: AiControl; visible: boolean; onClose: () => void; onClosed: () => void }) {
  const device = control.device!;
  const [draft, setDraft] = useState<ReviewCreate>(() => ({ id: crypto.randomUUID(), deviceId: device.id, deviceRevision: device.revision, workspaceRevision: control.workspaceRevision, dueAt: Date.now() + 3600000, prompt: '' }));
  const [when, setWhen] = useState(() => localTime(draft.dueAt)), [error, setError] = useState(''), [discarding, setDiscarding] = useState(false);
  const changed = draft.deviceRevision !== device.revision || draft.workspaceRevision !== control.workspaceRevision;
  const close = () => draft.prompt ? setDiscarding(true) : onClose();
  const submit = () => {
    const dueAt = reviewTime(when), body = { ...draft, dueAt: dueAt ?? 0 };
    const problem = reviewDraftError(body, device, control.workspaceRevision);
    if (problem) { setError(problem); return; }
    setDraft(body); setError(''); void control.create(body).then(ok => { if (ok) onClose(); });
  };
  return <ConfirmationDialog visible={visible} onClosed={onClosed} title={discarding ? 'Discard this draft?' : 'Schedule prompt review'} subtitle={device.name} busy={control.busy} onClose={close}
    footer={discarding ? <><Action label="Keep editing" onPress={() => setDiscarding(false)} /><Action label="Discard draft" danger onPress={onClose} /></>
      : <Action label={control.busy ? 'Saving…' : 'Save review on controller'} primary disabled={control.busy || changed || !control.reviews} onPress={submit} />}>
    {discarding ? <Copy>This removes the unsaved draft from this screen. A previously submitted request may still be saved on the controller; check the review list before creating another.</Copy> : <>
      <Copy>Save a private prompt for {device.name}. At the chosen time, review it here. Nothing is sent or started automatically.</Copy>
      <Field label="Prompt to review" required multiline value={draft.prompt} onChangeText={prompt => setDraft({ ...draft, prompt })} editable={!control.busy} style={{ minHeight: 120, textAlignVertical: 'top' }} hint={`${[...draft.prompt].length.toLocaleString()} / 4,000 characters. Do not include passwords or tokens.`} />
      <Field label="Review date and time" required value={when} onChangeText={setWhen} editable={!control.busy} placeholder="YYYY-MM-DDTHH:MM" hint={`Local time · ${Intl.DateTimeFormat().resolvedOptions().timeZone}. Within 90 days; a past time is ready immediately.`} />
      {changed ? <><Copy error>The workspace changed. Your draft is kept but cannot be submitted to the changed destination.</Copy><Action label="Review destination and start a new intent" disabled={control.busy} onPress={() => { setDraft({ ...draft, id: crypto.randomUUID(), deviceRevision: device.revision, workspaceRevision: control.workspaceRevision }); setError(''); }} /></> : null}
      {error || control.error ? <Copy error>{error || control.error}</Copy> : null}
      {control.notice ? <Copy status>{control.notice}</Copy> : null}
      {control.error ? <Action label="Refresh review data" disabled={control.busy || control.loading} onPress={control.refresh} /> : null}
      <Copy>Workspace changes invalidate saved reviews. Background alerts and usage-limit detection are unavailable.</Copy>
    </>}
  </ConfirmationDialog>;
}
function formatTime(value: number) { return new Intl.DateTimeFormat(undefined, { dateStyle: 'medium', timeStyle: 'short' }).format(value); }
