import { Text } from '@/components/premium/text';
import { usePathname } from 'expo-router';
import { useState } from 'react';
import { Platform, Pressable, StyleSheet, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { UiIcon } from './ui-icon';
import { MotionLink } from './motion-link';
import { usePowerTheme } from '@/theme/theme-context';
import { typography } from '@/theme/typography';
import { material } from '@/components/workspace/material';
import { tokens as t } from '@/theme/tokens';
import { haptics } from '@/components/premium/haptics';
import { keyboardFocusVisible } from './focus-visible';
import { agentHubEnabled } from '@/data/agent-hub';

type Item = { key: string; label: string; icon: 'devices' | 'schedule' | 'terminal' | 'settings' | 'chat'; route?: string };

const items: Item[] = [
  { key: 'devices', label: 'Devices', icon: 'devices', route: '/' },
  { key: 'terminal', label: 'Terminal', icon: 'terminal', route: '/terminal' },
  { key: 'schedule', label: 'Schedule', icon: 'schedule', route: '/schedules' },
  ...(agentHubEnabled ? [{ key: 'ai', label: 'AI', icon: 'chat' as const, route: '/ai' }] : []),
  { key: 'settings', label: 'Settings', icon: 'settings', route: '/settings' },
];

export function BottomNav() {
  const { theme } = usePowerTheme();
  const insets = useSafeAreaInsets();
  const pathname = usePathname();
  const [focusedKey, setFocusedKey] = useState<string | null>(null);
  const active = pathname === '/ai' ? 'ai' : ['/settings', '/account', '/profiles'].includes(pathname) ? 'settings' : ['/terminal', '/devices/terminal'].includes(pathname) ? 'terminal' : ['/schedules', '/schedules/edit'].includes(pathname) ? 'schedule' : ['/', '/devices/add', '/devices/edit', '/devices/pair', '/devices/detail'].includes(pathname) ? 'devices' : null;

  return (
    <View style={[styles.wrap, material(theme, 'chrome'), { marginBottom: Math.min(t.space.md, Math.max(t.space.sm, insets.bottom)) }]}>
      {items.map((item) => {
        const selected = active === item.key;
        return (
          <MotionLink key={item.key} href={item.route as never} current={item.route === pathname}><Pressable
            key={item.key}
            accessibilityRole="link"
            aria-current={selected ? item.route === pathname ? 'page' : 'location' : undefined}
            accessibilityState={Platform.OS === 'web' ? { disabled: !item.route } : { selected, disabled: !item.route }}
            disabled={!item.route}
            onFocus={() => setFocusedKey(keyboardFocusVisible() ? item.key : null)} onBlur={() => setFocusedKey(null)}
            onPressIn={() => haptics.selection()}
            style={StyleSheet.flatten([styles.item, { backgroundColor: selected ? `${theme.accent}18` : t.paint.ctransparent, borderColor: focusedKey === item.key ? theme.text : t.paint.ctransparent }])}
          >
            <UiIcon name={item.icon} color={selected ? theme.accent : theme.textSecondary} size={t.size.icon} />
            <Text style={[styles.label, { color: selected ? theme.accent : theme.textSecondary }]}>{item.label}</Text>
          </Pressable></MotionLink>
        );
      })}
    </View>
  );
}

const styles = StyleSheet.create({
  wrap: {
    minHeight: t.size.dock,
    padding: t.space.xs,
    marginHorizontal: t.space.lg,
    marginBottom: 0,
    marginTop: t.space.sm,
    borderWidth: 1,
    borderRadius: t.space.xxxl,
    flexDirection: 'row',
    alignItems: 'stretch',
  },
  item: {
    cursor: 'pointer',
    flex: 1,
    borderWidth: 1,
    borderRadius: t.radius.sheet,
    alignItems: 'center',
    justifyContent: 'center',
    gap: t.space.xs,
    position: 'relative',
  },
  icon: {
    fontSize: t.type.headline.fontSize,
  },
  label: {
    fontFamily: typography.emphasis,
    fontSize: t.type.caption.fontSize,
    lineHeight: t.type.caption.lineHeight,
  },
  indicator: {
    position: 'absolute',
    bottom: 4,
    width: 12,
    height: 2,
    borderRadius: t.radius.pill,
    opacity: .6,
  },
});
