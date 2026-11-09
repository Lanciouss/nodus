import { Text } from '@/components/premium/text';
import { tokens as designTokens } from '@/theme/tokens';
import { useLocalSearchParams, usePathname, type Href } from 'expo-router';
import { Platform, ScrollView, View, Pressable } from 'react-native';
import { useState } from 'react';
import { MotionLink } from './motion-link';
import { useDeviceConfiguration } from '@/data/configuration-context';
import { usePowerTheme } from '@/theme/theme-context';
import { UiIcon } from './ui-icon';
import { PowerLogo } from './power-logo';
import { typography } from '@/theme/typography';
import { keyboardFocusVisible } from './focus-visible';
import { agentHubEnabled } from '@/data/agent-hub';

export function WorkspaceSidebar() {
  const { config } = useDeviceConfiguration();
  const { theme } = usePowerTheme();
  const path = usePathname();
  const { id } = useLocalSearchParams<{ id?: string }>();
  const device = config?.devices.find(item => item.id === id);
  return <View style={{ width: 236, backgroundColor: `${theme.backgroundElevated}F2`, borderRightWidth: 1, borderColor: theme.border }}>
    <View accessibilityRole="image" accessibilityLabel="Nodus" style={{ height: 76, paddingHorizontal: designTokens.space.xxl, flexDirection: 'row', alignItems: 'center', gap: designTokens.space.md }}>
      <PowerLogo size={30} />
    </View>
    <ScrollView contentContainerStyle={{ padding: designTokens.space.lg, gap: designTokens.space.xs }}>
      <NavItem label="Devices" icon="devices" selected={path === '/'} href="/" />
      <NavItem label="Schedules" icon="schedule" selected={path.startsWith('/schedules')} href="/schedules" />
      <NavItem label="Terminal" icon="terminal" selected={path === '/terminal'} href="/terminal" />
      {agentHubEnabled ? <NavItem label="AI" icon="chat" selected={path === '/ai'} href={'/ai' as never} /> : null}
      <NavItem label="Settings" icon="settings" selected={path === '/settings'} href={'/settings' as never} />
      {device ? <View style={{ marginTop: designTokens.space.xxl, gap: designTokens.space.xs }}>
        <Text style={{ color: theme.textSecondary, fontSize: designTokens.type.subhead.fontSize, lineHeight: designTokens.type.callout.lineHeight, paddingHorizontal: designTokens.space.md, marginBottom: designTokens.space.xs }}>{device.name}</Text>
        <NavItem label="Dashboard" icon="power" selected={path === '/devices/detail'} href={{ pathname: '/devices/detail', params: { id: device.id } }} />
        <NavItem label="Terminal" icon="terminal" selected={path === '/devices/terminal'} href={{ pathname: '/devices/terminal', params: { id: device.id } }} />
        <NavItem label="Device settings" icon="settings" selected={path === '/devices/edit'} href={{ pathname: '/devices/edit', params: { id: device.id } }} />
      </View> : null}
      {config?.devices.length ? <View style={{ marginTop: designTokens.space.xxl, gap: designTokens.space.xs }}>
        <Text style={{ color: theme.textSecondary, fontSize: designTokens.type.caption.fontSize, paddingHorizontal: designTokens.space.md, marginBottom: designTokens.space.xs }}>YOUR DEVICES</Text>
        {config.devices.map(item => <NavItem key={item.id} label={item.name} icon="devices" selected={item.id === id} href={{ pathname: '/devices/detail', params: { id: item.id } }} />)}
      </View> : null}
    </ScrollView>
    <View style={{ padding: designTokens.space.lg, borderTopWidth: 1, borderColor: theme.border }}>
      <NavItem label="Add device" icon="plus" href="/devices/add" />
    </View>
  </View>;
}
function NavItem({ label, icon, selected = false, href }: { label: string; icon: Parameters<typeof UiIcon>[0]['name']; selected?: boolean; href: Href }) {
  const { theme } = usePowerTheme();
  const path = usePathname();
  const current = selected && (typeof href === 'string' ? href : href.pathname) === path;
  const [focus, setFocus] = useState(false);
  const [pressed, setPressed] = useState(false);
  return <MotionLink href={href} current={current}><Pressable accessibilityRole="link" aria-current={selected ? current ? 'page' : 'location' : undefined} accessibilityState={Platform.OS === 'web' ? undefined : { selected }} onFocus={() => setFocus(keyboardFocusVisible())} onBlur={() => setFocus(false)}
    onPressIn={() => setPressed(true)} onPressOut={() => setPressed(false)}
    style={{ cursor: 'pointer', minHeight: 48, paddingHorizontal: designTokens.space.md, paddingVertical: designTokens.space.md, borderWidth: designTokens.size.controlBorder, borderColor: focus ? theme.text : designTokens.paint.ctransparent, borderRadius: designTokens.radius.chip,
      backgroundColor: selected ? `${theme.accent}18` : designTokens.paint.ctransparent, transform: [{ scale: pressed ? .99 : 1 }], flexDirection: 'row', alignItems: 'center', gap: designTokens.space.md }}>
    <UiIcon name={icon} color={selected ? theme.accent : theme.textSecondary} size={18} />
    <Text style={{ fontFamily: typography.body, color: selected ? theme.accent : theme.textSecondary, fontSize: designTokens.type.callout.fontSize, lineHeight: designTokens.type.callout.lineHeight, fontWeight: '500', flex: 1, minWidth: 0 }}>{label}</Text>
  </Pressable></MotionLink>;
}
