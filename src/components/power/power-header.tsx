import { Text } from '@/components/premium/text';
import { StyleSheet, View } from 'react-native';
import { usePathname } from 'expo-router';
import { PowerLogo } from '@/components/power/power-logo';
import { usePowerTheme } from '@/theme/theme-context';
import { tokens as t } from '@/theme/tokens';
import { IconButton } from '@/components/workspace/icon-button';
import { useRouter } from './use-motion-router';
import { useControllerProfiles } from '@/data/controller-profiles';
import { type ReactNode } from 'react';

export function PowerHeader({ title: customTitle, action, hideLogo = false, backDisabled = false }: { title?: string; action?: ReactNode; hideLogo?: boolean; backDisabled?: boolean }) {
  const { theme } = usePowerTheme();
  const path = usePathname();
  const router = useRouter();
  const { selectedId } = useControllerProfiles();
  const titles: Record<string, string> = { '/': 'Devices', '/settings': 'Settings', '/terminal': 'Terminal', '/schedules': 'Schedule', '/profiles': 'Profiles', '/ai': 'AI' };
  const title = customTitle ?? titles[path];
  const subpage = path === '/devices/detail' || path === '/devices/terminal' || path === '/profiles' || path === '/account';
  const backPath = path === '/account' ? '/settings' : path === '/profiles' ? selectedId ? '/settings' : '/welcome' : '/';
  return (
    <View style={styles.wrap}>
      <View style={styles.row}>
        {subpage ? <IconButton label={path === '/account' ? 'Back to Settings' : path === '/profiles' ? selectedId ? 'Back to Settings' : 'Back to Welcome' : 'Back to Devices'} icon="back" disabled={backDisabled} minimal={path === '/account'} onPress={() => router.replace(backPath)} /> : hideLogo ? <View style={styles.brand} /> : <View accessibilityRole="image" accessibilityLabel="Nodus" style={styles.brand}>
          <PowerLogo size={t.space.section} />
        </View>}
        {title ? <Text accessibilityRole="header" aria-level={1} numberOfLines={2} style={[customTitle && path === '/devices/detail' ? t.type.headline : t.type.title1, { color: theme.text, flex: 1, minWidth: 0, textAlign: 'center' }]}>{title}</Text> : <View style={{ flex: 1 }} />}
        <View style={styles.brand}>{action ?? (subpage && !hideLogo ? <PowerLogo size={t.space.section} /> : path === '/' ? <IconButton label="Add device" icon="plus" onPress={() => router.push('/devices/add')} /> : null)}</View>
      </View>
    </View>
  );
}
const styles = StyleSheet.create({
  wrap: { zIndex: 10 },
  row: { minHeight: 64, paddingHorizontal: t.space.lg, paddingVertical: t.space.sm, flexDirection: 'row', alignItems: 'center', gap: t.space.md },
  brand: { width: t.size.hit, height: t.size.hit, alignItems: 'center', justifyContent: 'center', flexShrink: 0 },
});
