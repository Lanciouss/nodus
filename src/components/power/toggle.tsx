import { BinarySwitch } from '@/components/devices/binary-switch';

export function PowerToggle({ value, onChange, label }: { value: boolean; onChange?: (value: boolean) => void; label?: string }) {
  return <BinarySwitch value={value} label={label ?? 'Power schedule'} disabled={!onChange} onChange={next => onChange?.(next)} />;
}
