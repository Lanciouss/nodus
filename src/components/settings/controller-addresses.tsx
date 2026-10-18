import { useState, useSyncExternalStore } from 'react';
import { nativeControllerPickerAvailable, openNativeControllers } from '@/data/notifications';
import { SummaryRow } from '@/components/devices/summary-row';
import { Copy } from '@/components/devices/settings-ui';

const subscribe = () => () => {};
export function ControllerAddresses() {
  const available = useSyncExternalStore(subscribe, nativeControllerPickerAvailable, () => false);
  const [error, setError] = useState('');
  if (!available) return null;
  return <><SummaryRow icon="server" label="Saved controller addresses" onPress={() => {
    setError(''); void openNativeControllers().catch(() => setError('Could not open saved addresses. Reload this app and try again.'));
  }} />{error ? <Copy error>{error}</Copy> : null}</>;
}
