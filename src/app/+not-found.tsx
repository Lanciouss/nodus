import { ScrollView } from 'react-native';
import { useRouter } from '@/components/power/use-motion-router';
import { ScreenShell } from '@/components/power/screen-shell';
import { Action, Copy, Heading, settingsStyles } from '@/components/devices/settings-ui';

export default function NotFoundScreen() {
  const router = useRouter();
  return <ScreenShell><ScrollView contentContainerStyle={settingsStyles.page}>
    <Heading>Page not found</Heading>
    <Copy>This link does not match a screen. Your saved devices are still available.</Copy>
    <Action label="Back to devices" primary onPress={() => router.replace('/')} />
  </ScrollView></ScreenShell>;
}
