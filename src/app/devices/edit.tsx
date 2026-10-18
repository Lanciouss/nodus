import { useLocalSearchParams } from 'expo-router';
import { useRouter } from '@/components/power/use-motion-router';
import { View } from 'react-native';
import { DeviceForm } from '@/components/devices/device-form';
import { Action, ConfigurationGate, Copy, settingsStyles } from '@/components/devices/settings-ui';
import { EditorSheet } from '@/components/devices/editor-sheet';
import { useDeviceConfiguration } from '@/data/configuration-context';
export default function EditDeviceScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const { config } = useDeviceConfiguration();
  const router = useRouter();
  const device = config?.devices.find((item) => item.id === id);
  return <EditorSheet title="Edit device" subtitle={device?.name}><ConfigurationGate>
    {device ? <DeviceForm key={device.id} device={device} /> : <View style={settingsStyles.page}><Copy>This device is no longer in your settings.</Copy><Action label="Back to devices" onPress={() => router.replace('/')} /></View>}
  </ConfigurationGate></EditorSheet>;
}
