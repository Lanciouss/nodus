import { DeviceForm } from '@/components/devices/device-form';
import { ConfigurationGate } from '@/components/devices/settings-ui';
import { EditorSheet } from '@/components/devices/editor-sheet';
export default function AddDeviceScreen() {
  return <EditorSheet title="Add device"><ConfigurationGate><DeviceForm /></ConfigurationGate></EditorSheet>;
}
