import { ScrollView, View, useWindowDimensions } from 'react-native';
import { ScreenShell } from '@/components/power/screen-shell';
import { PowerLogo } from '@/components/power/power-logo';
import { Action, Copy, Heading } from '@/components/devices/settings-ui';
import { useRouter } from '@/components/power/use-motion-router';
import { useDeviceConfiguration } from '@/data/configuration-context';
import { tokens as t } from '@/theme/tokens';
import { useOwnerAccount } from '@/data/owner-context';

export default function WelcomeScreen() {
  const router = useRouter();
  const { width } = useWindowDimensions();
  const { config, error, retry } = useDeviceConfiguration();
  const owner = useOwnerAccount();
  return <ScreenShell showHeader={false} showBottomNav={false}><ScrollView contentContainerStyle={{ flexGrow: 1, justifyContent: 'center', padding: t.space.xxl }}>
    <View style={{ width: '100%', maxWidth: 440, alignSelf: 'center', gap: t.space.xl }}>
      {width < 1024 ? <View style={{ alignSelf: 'center', marginBottom: t.space.lg }}><PowerLogo size={72} /></View> : null}
      <Heading>Your devices, connected.</Heading>
      <Copy>Connect your private controller with a pairing code. Your devices and SSH access stay on your private network.</Copy>
      {error ? <><Copy error>{error}</Copy><Action label="Retry loading profiles" onPress={retry} /></> : null}
      <Action label={owner.configured ? 'Sign in' : 'Create owner account'} primary onPress={() => router.push('/account')} disabled={!owner.ready} />
      {!owner.configured ? <Action label="Connect with a pairing code" onPress={() => router.push('/connect')} disabled={!config} /> : null}
      {config?.devices.some(device => device.controller) ? <Action label="Choose a saved profile" onPress={() => router.push('/profiles')} /> : null}
      <Action label="Appearance & settings" onPress={() => router.push('/settings')} />
    </View>
  </ScrollView></ScreenShell>;
}
