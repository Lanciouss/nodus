import { useLocalSearchParams } from 'expo-router';
import { TerminalWorkspace } from '@/components/terminal/terminal-workspace';

export default function DeviceTerminalScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  return <TerminalWorkspace initialDeviceId={id} />;
}
