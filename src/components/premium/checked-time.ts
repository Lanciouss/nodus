export function checkedTime(value: string) {
  const date = new Date(value);
  if (!Number.isFinite(date.getTime())) return '—';
  const zone = 'Asia/Manila';
  const day = new Intl.DateTimeFormat('en-CA', { timeZone: zone, year: 'numeric', month: '2-digit', day: '2-digit' });
  return new Intl.DateTimeFormat('en-US', day.format(date) === day.format(new Date())
    ? { timeZone: zone, hour: 'numeric', minute: '2-digit', hour12: true }
    : { timeZone: zone, month: 'short', day: 'numeric' }).format(date);
}
