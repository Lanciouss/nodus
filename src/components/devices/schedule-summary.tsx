import type { RemoteSchedule } from '@/data/controller-api';
import { displayClock, displayOccurrence } from '@/domain/time';
import { useRouter } from '@/components/power/use-motion-router';
import { SummaryRow } from './summary-row';

export function scheduleDescription(schedule: RemoteSchedule | null, stale = false) {
  if (!schedule) return { value: 'Unavailable', detail: 'Open the device to check its connection.' };
  return {
    value: schedule.rule.enabled ? displayClock(schedule.rule.time) : 'Off',
    detail: stale ? 'Last-known settings. Refresh to verify.' : schedule.rule.enabled
      ? schedule.next ? displayOccurrence(schedule.next) : 'No upcoming event'
      : `Saved time: ${displayClock(schedule.rule.time)}`,
  };
}

export function ScheduleSummary({ id, kind, schedule, stale = false, onPress, inset = false }: { id: string; kind: 'boot' | 'shutdown'; schedule: RemoteSchedule | null; stale?: boolean; onPress?: () => void; inset?: boolean }) {
  const router = useRouter();
  return <SummaryRow inset={inset} showValue icon={kind === 'boot' ? 'wake' : 'power'} label={kind === 'boot' ? 'Auto boot' : 'Auto shutdown'}
    {...scheduleDescription(schedule, stale)}
    onPress={onPress ?? (() => router.push(schedule && !stale ? { pathname: '/schedules/edit', params: { id, kind } } : { pathname: '/devices/detail', params: { id } }))} />;
}
