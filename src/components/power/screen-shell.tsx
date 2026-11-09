import { tokens as designTokens } from '@/theme/tokens';
import { PropsWithChildren, type ReactNode, useCallback, useState } from 'react';
import { useFocusEffect, useGlobalSearchParams, usePathname } from 'expo-router';
import { Platform, StyleSheet, useWindowDimensions, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { WorkspaceSidebar } from './workspace-sidebar';
import { BottomNav } from '@/components/power/bottom-nav';
import { PowerHeader } from '@/components/power/power-header';
import { usePowerTheme } from '@/theme/theme-context';
import { PageMetadata } from './page-metadata';
import { SkipToContent } from './skip-to-content';
import { AmbientField } from '@/components/premium/ambient-field';
import { focusSceneIfUnclaimed } from './focus-visible';
import { useContentEntry } from './content-entry';

export function ScreenShell({
  children,
  showHeader = true,
  showBottomNav = true,
  headerTitle,
  headerAction,
  hideHeaderLogo = false,
  backDisabled = false,
}: PropsWithChildren<{
  showHeader?: boolean;
  showBottomNav?: boolean;
  headerTitle?: string;
  headerAction?: ReactNode;
  hideHeaderLogo?: boolean;
  backDisabled?: boolean;
}>) {
  const { theme } = usePowerTheme();
  const { width } = useWindowDimensions();
  const [active, setActive] = useState(true);
  const path = usePathname();
  const params = useGlobalSearchParams();
  const sceneKey = path + JSON.stringify(Object.entries(params).sort(([a], [b]) => a.localeCompare(b)));
  const scene = useContentEntry(sceneKey, active && showHeader, { kind: 'page' });
  useFocusEffect(useCallback(() => {
    setActive(true);
    const frame = Platform.OS === 'web' ? requestAnimationFrame(() => {
      if (showHeader) focusSceneIfUnclaimed();
    }) : undefined;
    return () => { setActive(false); if (frame !== undefined) cancelAnimationFrame(frame); };
  }, [showHeader]));
  const desktop = width >= 1024;
  return (
    <View style={[styles.root, { backgroundColor: theme.background }]}>
      <PageMetadata />
      {showHeader ? <SkipToContent /> : null}
      <View style={[styles.safe, desktop && { padding: designTokens.space.lg }]}>
        <View style={[styles.phone, { backgroundColor: theme.background, borderColor: theme.border, maxWidth: desktop ? 1560 : undefined, flexDirection: desktop ? 'row' : 'column', borderWidth: desktop ? 1 : 0, borderRadius: desktop ? designTokens.radius.button : designTokens.space.none }]}>
          {desktop ? <WorkspaceSidebar /> : null}
          <View style={{ flex: 1, minWidth: 0, overflow: 'hidden' }}>
          <AmbientField active={active} />
          <SafeAreaView edges={showBottomNav && !desktop ? ['top'] : ['top', 'bottom']} style={{ flex: 1 }}>
          {showHeader ? <PowerHeader title={headerTitle} action={headerAction} hideLogo={hideHeaderLogo || desktop} backDisabled={backDisabled} /> : null}
          <View ref={scene} nativeID={active && showHeader ? 'workspace-scene' : undefined} role="main" tabIndex={-1} style={styles.content}>{children}</View>
          {showBottomNav && !desktop ? <BottomNav /> : null}
          </SafeAreaView>
          </View>
        </View>
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  root: {
    flex: 1,
  },
  safe: {
    flex: 1,
    alignItems: 'center',
    justifyContent: 'center',
    paddingHorizontal: designTokens.space.none,
  },
  phone: {
    width: '100%',
    maxWidth: 1560,
    flex: 1,
    overflow: 'hidden',
  },
  content: {
    flex: 1,
  },
});
