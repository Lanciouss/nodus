import { useEffect, useState } from 'react';
import { View } from 'react-native';
import { Action, Copy, Field, Heading } from '@/components/devices/settings-ui';
import { useOwnerAccount } from '@/data/owner-context';
import { parsePromptReminders, reviewTime, type PromptReminder } from '@/domain/prompt-reminders';
import { tokens as t } from '@/theme/tokens';

export function PromptReminders({ deviceId }: { deviceId: string }) {
  const { session } = useOwnerAccount();
  const key = `nodus.prompt-review.v1:${session?.username}:${session?.controllerId}:${deviceId}`;
  return <ReminderEditor key={key} storageKey={key} />;
}
function ReminderEditor({ storageKey: key }: { storageKey: string }) {
  const [loaded] = useState(() => {
    try { return { items: parsePromptReminders(localStorage.getItem(key)), error: '' }; }
    catch { return { items: [] as PromptReminder[], error: 'Saved reminders could not be read. Original data has been kept. Restore browser storage access and reopen this panel.' }; }
  });
  const [items, setItems] = useState<PromptReminder[]>(loaded.items), [error, setError] = useState(loaded.error);
  const ready = !loaded.error;
  const [title, setTitle] = useState(''), [prompt, setPrompt] = useState(''), [when, setWhen] = useState('');
  const [editing, setEditing] = useState(false), [review, setReview] = useState<string | null>(null), [message, setMessage] = useState('');
  const [removing, setRemoving] = useState<string | null>(null);
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 15000);
    return () => clearInterval(timer);
  }, []);
  const save = (next: PromptReminder[]) => {
    try { localStorage.setItem(key, JSON.stringify(next)); setItems(next); setError(''); return true; }
    catch { setError('This browser could not save reminders. Check storage access and retry.'); return false; }
  };
  const selected = items.find(item => item.id === review);
  return <View style={{ gap: t.space.lg }}>
    <Heading small align="left">Prompt review reminders</Heading>
    <Copy>Saved only in this browser for this owner and device. Due reminders appear here when you reopen this panel. They do not send prompts or background alerts.</Copy>
    <Copy>Automatic usage-limit detection is unavailable. Set a review time yourself; Nodus will never guess that a provider’s limit has reset.</Copy>
    {error ? <Copy error>{error}</Copy> : null}{message ? <Copy status>{message}</Copy> : null}
    {removing ? <>
      <Heading small align="left">Remove this reminder?</Heading><Copy>Its saved prompt will be removed from this browser. No running session or scheduled device action is affected.</Copy>
      <Action label="Keep reminder" onPress={() => setRemoving(null)} /><Action label="Remove saved reminder" danger onPress={() => { if (save(items.filter(r => r.id !== removing))) { setRemoving(null); setMessage('Reminder removed. No running session was affected.'); } }} />
    </> : selected ? <>
      <Heading small align="left">{selected.title}</Heading><Copy>{selected.prompt}</Copy>
      <Action label="Copy prompt for Herdr" onPress={() => {
        if (!navigator.clipboard?.writeText) { setError('Clipboard is unavailable. Select and copy the prompt manually.'); return; }
        void navigator.clipboard.writeText(selected.prompt).then(() => setMessage('Prompt copied. Review the target session in Herdr before sending it.')).catch(() => setError('Clipboard is unavailable. Select and copy the prompt manually.'));
      }} />
      <Action label="Mark reviewed" onPress={() => { if (save(items.map(item => item.id === selected.id ? { ...item, reviewed: true } : item))) { setReview(null); setMessage('Marked reviewed. No prompt was sent.'); } }} />
      <Action label="Back to reminders" onPress={() => setReview(null)} />
    </> : editing ? <>
      <Field label="Reminder name" required value={title} onChangeText={setTitle} maxLength={80} />
      <Field label="Prompt to review" required value={prompt} onChangeText={setPrompt} maxLength={4000} multiline hint="Stored in this browser. Do not include passwords, tokens or private keys." />
      <Field label="Review date and time" required value={when} onChangeText={setWhen} placeholder="2026-11-10T09:00" hint={`YYYY-MM-DDTHH:MM · ${Intl.DateTimeFormat().resolvedOptions().timeZone}`} />
      <Action label="Save review reminder" primary disabled={!ready} onPress={() => {
        const dueAt = reviewTime(when);
        if (!title.trim() || !prompt.trim() || dueAt === null || dueAt <= Date.now()) { setError('Enter a name, prompt and valid future local date/time in the format shown.'); return; }
        if (items.length >= 16) { setError('Keep at most 16 reminders. Remove a reviewed reminder first.'); return; }
        if (save([...items, { id: crypto.randomUUID(), title: title.trim(), prompt: prompt.trim(), dueAt, reviewed: false }])) { setEditing(false); setTitle(''); setPrompt(''); setWhen(''); setMessage('Review reminder saved in this browser. Nothing will be sent automatically.'); }
      }} />
      <Action label="Cancel reminder" onPress={() => { setEditing(false); setError(''); }} />
    </> : <>
      {!items.length && ready ? <Copy>No reminders saved.</Copy> : items.map(item => <View key={item.id} style={{ gap: t.space.sm }}><Heading small align="left">{item.title}</Heading><Copy>{item.reviewed ? 'Reviewed' : item.dueAt <= now ? 'Ready for review' : 'Scheduled review'} · {new Date(item.dueAt).toLocaleString()}</Copy><View style={{ flexDirection: 'row', gap: t.space.sm }}><View style={{ flex: 1 }}><Action label="Review prompt" onPress={() => { setReview(item.id); setMessage(''); }} /></View><View style={{ flex: 1 }}><Action label="Remove reminder" onPress={() => setRemoving(item.id)} /></View></View></View>)}
      <Action label="Add review reminder" disabled={!ready || items.length >= 16} onPress={() => { setEditing(true); setMessage(''); }} />
    </>}
  </View>;
}
