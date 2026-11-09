export type PromptReminder = { id: string; title: string; prompt: string; dueAt: number; reviewed: boolean };
export function reviewTime(value: string): number | null {
  if (!/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$/.test(value)) return null;
  const parts = value.split(/[-T:]/).map(Number), date = new Date(value);
  if (!Number.isFinite(date.getTime()) || date.getFullYear() !== parts[0] || date.getMonth() + 1 !== parts[1] || date.getDate() !== parts[2] || date.getHours() !== parts[3] || date.getMinutes() !== parts[4]) return null;
  return date.getTime();
}
export function parsePromptReminders(raw: string | null): PromptReminder[] {
  if (!raw) return [];
  if (raw.length > 80000) throw new Error('Saved reminders are too large. They have not been overwritten.');
  const value = JSON.parse(raw);
  if (!Array.isArray(value) || value.length > 16 || value.some(r => !r || typeof r.id !== 'string' || !/^[a-f0-9-]{36}$/.test(r.id) || typeof r.title !== 'string' || !r.title.trim() || r.title.length > 80 || typeof r.prompt !== 'string' || !r.prompt.trim() || r.prompt.length > 4000 || typeof r.dueAt !== 'number' || !Number.isFinite(r.dueAt) || r.dueAt <= 0 || typeof r.reviewed !== 'boolean') || new Set(value.map(r => r.id)).size !== value.length) throw new Error('Saved reminders could not be read. They have not been overwritten.');
  return value.map(r => ({ id: r.id, title: r.title, prompt: r.prompt, dueAt: r.dueAt, reviewed: r.reviewed }));
}
