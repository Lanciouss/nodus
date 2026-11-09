import { useState, type ReactNode } from 'react';
import { Image, Pressable, StyleSheet, View } from 'react-native';
import { Text } from '@/components/premium/text';
import { Copy } from '@/components/devices/settings-ui';
import { UiIcon } from '@/components/power/ui-icon';
import { keyboardFocusVisible } from '@/components/power/focus-visible';
import { usePowerTheme } from '@/theme/theme-context';
import { tokens as t } from '@/theme/tokens';

const logos = { Hermes: require('../../../assets/ai-tools/hermes.png'), Herdr: require('../../../assets/ai-tools/herdr.png'),
  Claude: require('../../../assets/ai-tools/claude.svg'), Codex: require('../../../assets/ai-tools/codex.png') };
export function ToolLogo({ tool }: { tool: keyof typeof logos }) {
  return <Image source={logos[tool]} accessibilityLabel={`${tool} logo`} style={{ width: 24, height: 24, borderRadius: 5 }} resizeMode="contain" />;
}
export function AiRow({ title, detail, leading, trailing, selected, onPress, disabled = false }: {
  title: string; detail?: string; leading?: ReactNode; trailing?: ReactNode; selected?: boolean; onPress: () => void; disabled?: boolean;
}) {
  const { theme } = usePowerTheme(); const [focused, setFocused] = useState(false);
  return <Pressable accessibilityRole="button" accessibilityLabel={detail ? `${title}: ${detail}` : title} accessibilityState={{ selected, disabled }} disabled={disabled}
    onPress={onPress} onFocus={() => setFocused(keyboardFocusVisible())} onBlur={() => setFocused(false)}
    style={({ pressed, hovered }) => [styles.row, { backgroundColor: selected ? theme.accentSoft : hovered ? theme.surfaceHigh : theme.surfaceLow,
      borderColor: focused ? theme.text : 'transparent', opacity: disabled ? .5 : 1, transform: [{ scale: pressed ? .99 : 1 }] }]}>
    {leading}<View style={{ flex: 1, minWidth: 0, gap: t.space.xs }}><Text numberOfLines={2} style={[t.type.callout, { color: theme.text }]}>{title}</Text>{detail ? <Copy>{detail}</Copy> : null}</View>
    {trailing ?? <UiIcon name={selected ? 'check' : 'next'} color={selected ? theme.accent : theme.textSecondary} size={18} />}
  </Pressable>;
}
export function AiTabs<T extends string>({ value, options, onChange, disabled }: { value: T; options: { value: T; label: string }[]; onChange: (value: T) => void; disabled?: boolean }) {
  const { theme } = usePowerTheme(); const [focused, setFocused] = useState<T | null>(null);
  return <View role="group" accessibilityLabel="AI view" style={[styles.tabs, { backgroundColor: theme.surfaceLow }]}>
    {options.map(item => <Pressable key={item.value} accessibilityRole="button" aria-pressed={item.value === value} accessibilityLabel={item.label}
      disabled={disabled} accessibilityState={{ disabled }} onPress={() => onChange(item.value)} onFocus={() => setFocused(keyboardFocusVisible() ? item.value : null)} onBlur={() => setFocused(null)}
      style={({ pressed, hovered }) => [styles.tab, { backgroundColor: value === item.value ? theme.accentSoft : hovered ? theme.surface : 'transparent', borderColor: focused === item.value ? theme.text : 'transparent', opacity: disabled ? .5 : 1, transform: [{ scale: pressed ? .985 : 1 }] }]}>
      <Text style={[t.type.callout, { color: value === item.value ? theme.text : theme.textSecondary, textAlign: 'center' }]}>{item.label}</Text>
    </Pressable>)}
  </View>;
}
const styles = StyleSheet.create({
  row: { minHeight: 64, borderRadius: t.radius.input, borderWidth: 1, padding: t.space.md, flexDirection: 'row', alignItems: 'center', gap: t.space.md, cursor: 'pointer' },
  tabs: { flexDirection: 'row', padding: t.space.xxs, borderRadius: t.radius.button, gap: t.space.xxs },
  tab: { flex: 1, minWidth: 0, minHeight: 48, borderRadius: t.radius.input, borderWidth: 1, alignItems: 'center', justifyContent: 'center', cursor: 'pointer' },
});
