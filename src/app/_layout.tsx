import { Text } from '@/components/premium/text';
import { tokens as designTokens } from '@/theme/tokens';
import { Stack, type ErrorBoundaryProps } from 'expo-router';
import { ActivityIndicator, Platform, Pressable, View } from 'react-native';
import { themes } from '@/theme/themes';
import * as SplashScreen from 'expo-splash-screen';
import { StatusBar } from 'expo-status-bar';
import { useEffect } from 'react';
import { useFonts } from 'expo-font';
import { GestureHandlerRootView } from 'react-native-gesture-handler';
import { useReducedMotionPreference } from '@/components/power/use-reduced-motion';
import { LaunchIntro } from '@/components/power/launch-intro';
import { PowerThemeProvider, usePowerTheme } from '@/theme/theme-context';
import { DeviceConfigurationProvider } from '@/data/configuration-context';
import { UIPreferencesProvider } from '@/theme/ui-preferences';
import { ControllerProfilesProvider } from '@/data/controller-profiles';
import { ProfileGate } from '@/components/devices/profile-gate';
import { NotificationCenter } from '@/components/settings/notification-center';
import { OwnerAccountProvider, useOwnerAccount } from '@/data/owner-context';
import { AccountPresentationBridge } from '@/components/settings/account-presentation-bridge';
import { MorphingPageTransitionHost } from '@/components/power/morphing-page-transition';

SplashScreen.preventAutoHideAsync();

export default function RootLayout() {
  const [fontsLoaded, fontError] = useFonts({
    BoldFrame: require('../../assets/fonts/BoldFrame.ttf'),
    BoldFrameOne: require('../../assets/fonts/BoldFrameOne.ttf'),
    BoldFrameTwo: require('../../assets/fonts/BoldFrameTwo.ttf'),
    Geist: require('../../assets/fonts/Geist-Regular.ttf'),
    GeistSemiBold: require('../../assets/fonts/Geist-SemiBold.ttf'),
    GeistMono: require('../../assets/fonts/GeistMono-Regular.ttf'),
  });
  if (!fontsLoaded && !fontError) return null;
  return (
    <GestureHandlerRootView style={{ flex: 1 }}>
      <UIPreferencesProvider><PowerThemeProvider><OwnerAccountProvider><ConfiguredApp /><MorphingPageTransitionHost /></OwnerAccountProvider></PowerThemeProvider></UIPreferencesProvider>
    </GestureHandlerRootView>
  );
}

function ConfiguredApp() {
  const { session, ready } = useOwnerAccount();
  const { theme } = usePowerTheme();
  if (!ready) return <View accessibilityRole="progressbar" accessibilityLabel="Connecting to controller" style={{ flex: 1, alignItems: 'center', justifyContent: 'center', backgroundColor: theme.background }}><ActivityIndicator color={theme.accent} /></View>;
  return <><AccountPresentationBridge /><DeviceConfigurationProvider key={session?.tokenId ?? 'local'}><ControllerProfilesProvider><ReadyApp /></ControllerProfilesProvider></DeviceConfigurationProvider></>;
}

export function ErrorBoundary({ retry }: ErrorBoundaryProps) {
  const theme = themes.obsidian;
  return <View style={{ flex: 1, justifyContent: 'center', padding: designTokens.space.xxl, gap: designTokens.space.xxl, backgroundColor: theme.background }}>
    <Text accessibilityRole="header" style={{ color: theme.text, fontSize: designTokens.type.title1.fontSize, lineHeight: designTokens.type.largeTitle.lineHeight, fontWeight: '600' }}>The app could not open this screen</Text>
    <Text accessibilityRole="alert" style={{ color: theme.textSecondary, fontSize: designTokens.type.body.fontSize, lineHeight: designTokens.type.body.lineHeight }}>Try opening it again. If the problem continues, reload the app. Your saved devices have not been removed.</Text>
    <Pressable accessibilityRole="button" onPress={() => { void retry(); }} style={{ minHeight: 48, padding: designTokens.space.lg, borderRadius: designTokens.radius.chip, borderWidth: 1, borderColor: theme.accent, cursor: 'pointer' }}>
      <Text style={{ color: theme.text, fontSize: designTokens.type.body.fontSize }}>Try again</Text>
    </Pressable>
  </View>;
}
function ReadyApp() {
  const { themeReady } = usePowerTheme();
  const reduced = useReducedMotionPreference();
  useEffect(() => { if (themeReady) void SplashScreen.hideAsync(); }, [themeReady]);
  if (!themeReady) return null;
  return (
    <>
      <StatusBar style="light" />
      <LaunchIntro>
        <NotificationCenter><ProfileGate><Stack screenOptions={{ headerShown: false, animation: reduced || Platform.OS === 'web' ? 'none' : 'slide_from_right', animationDuration: designTokens.motion.duration.base }}>
          <Stack.Screen name="index" />
        </Stack></ProfileGate></NotificationCenter>
      </LaunchIntro>
    </>
  );
}
