import { Text } from '@/components/premium/text';
import { useState } from 'react';
import { Pressable, View } from 'react-native';
import { usePowerTheme } from '@/theme/theme-context';
import { UiIcon } from '@/components/power/ui-icon';
import { material } from '@/components/workspace/material';
import { tokens as t } from '@/theme/tokens';
import { keyboardFocusVisible } from '@/components/power/focus-visible';

export function SummaryRow({ label, value, detail, onPress, icon, inset = false, showValue = false }: { label: string; value?: string; detail?: string; onPress: () => void; icon?: Parameters<typeof UiIcon>[0]['name']; inset?: boolean; showValue?: boolean }) {
  const { theme } = usePowerTheme();
  const [focused, setFocused] = useState(false);
  return <Pressable accessibilityRole="button" accessibilityLabel={[label, value, detail].filter(Boolean).join(', ')} onPress={onPress}
    onFocus={() => setFocused(keyboardFocusVisible())} onBlur={() => setFocused(false)}
    style={({ pressed }) => ({ ...material(theme, 'row'), cursor: 'pointer', flexShrink: 0, minHeight: inset ? 54 : 60, borderWidth: t.size.controlBorder, borderColor: focused ? theme.text : theme.border, borderRadius: t.radius.button,
      paddingHorizontal: t.space.md, paddingVertical: t.space.md, flexDirection: 'row', alignItems: 'center', gap: t.space.sm, transform: [{ scale: pressed ? .99 : 1 }],
      ...(inset ? { borderRadius: 0, borderWidth: 0, backgroundImage: 'none', boxShadow: 'none', backgroundColor: 'transparent' } : {}) })}>
    {icon ? <View style={{ width: t.size.icon, alignItems: 'center', flexShrink: 0 }}><UiIcon name={icon} color={theme.accent} size={t.size.icon} /></View> : null}
    <Text style={[t.type.callout, { flex: 1, minWidth: 0, color: theme.text, textAlign: 'left' }]}>{label}</Text>
    {showValue && value ? <Text numberOfLines={1} style={[t.type.caption, { maxWidth: '38%', color: theme.textSecondary, fontVariant: ['tabular-nums'], textAlign: 'right' }]}>{value}</Text> : null}
    <View style={{ width: t.size.icon, alignItems: 'center', flexShrink: 0 }}><UiIcon name="next" color={theme.accent} size={18} /></View>
  </Pressable>;
}
