import { ScrollView, View } from 'react-native';
import { ScreenShell } from '@/components/power/screen-shell';
import { PowerLogo } from '@/components/power/power-logo';
import { Action, Copy, Heading } from '@/components/devices/settings-ui';
import { useRouter } from '@/components/power/use-motion-router';
import { useDeviceConfiguration } from '@/data/configuration-context';
import { tokens as t } from '@/theme/tokens';

export default function WelcomeScreen() {
  const router = useRouter();
  const { config, error, retry } = useDeviceConfiguration();
  return <ScreenShell showHeader={false} showBottomNav={false}><ScrollView contentContainerStyle={{ flexGrow: 1, justifyContent: 'center', padding: t.space.xxl }}>
    <View style={{ width: '100%', maxWidth: 440, alignSelf: 'center', gap: t.space.xl }}>
      <View style={{ alignSelf: 'center', marginBottom: t.space.lg }}><PowerLogo size={72} /></View>
      <Heading>Your devices, connected.</Heading>
      <Copy>Connect your private controller with a pairing code. Your devices and SSH access stay on your private network.</Copy>
      {error ? <><Copy error>{error}</Copy><Action label="Retry loading profiles" onPress={retry} /></> : null}
      <Action label="Connect a controller" primary onPress={() => router.push('/connect')} disabled={!config} />
      {config?.devices.some(device => device.controller) ? <Action label="Choose a saved profile" onPress={() => router.push('/profiles')} /> : null}
      <Action label="Appearance & settings" onPress={() => router.push('/settings')} />
    </View>
  </ScrollView></ScreenShell>;
}
