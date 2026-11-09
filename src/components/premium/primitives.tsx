import { Text } from '@/components/premium/text';
import { useState, type ComponentProps, type PropsWithChildren } from 'react';
import { ActivityIndicator, Pressable, View, type StyleProp, type ViewStyle } from 'react-native';
import { LinearGradient } from 'expo-linear-gradient';
import { usePowerTheme } from '@/theme/theme-context';
import { tokens as t } from '@/theme/tokens';
import { UiIcon } from '@/components/power/ui-icon';
import { material } from '@/components/workspace/material';
import { ConfirmationDialog } from '@/components/devices/confirmation-dialog';
import { Field } from '@/components/devices/settings-ui';
import { haptics } from './haptics';
import { keyboardFocusVisible } from '@/components/power/focus-visible';
import { BinarySwitch } from '@/components/devices/binary-switch';

export function RimBorder({ children, radius = t.radius.card, style }: PropsWithChildren<{ radius?: number; style?: StyleProp<ViewStyle> }>) {
  const { theme } = usePowerTheme();
  return <LinearGradient colors={[`${theme.text}09`, `${theme.text}04`, `${theme.accent}06`]} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }}
    style={[{ padding: t.size.rim, borderRadius: radius, borderCurve: 'continuous' }, style]}>{children}</LinearGradient>;
}
export function Surface({ children, style, glass = false }: PropsWithChildren<{ style?: StyleProp<ViewStyle>; glass?: boolean }>) {
  const { theme } = usePowerTheme();
  return <RimBorder><View style={[material(theme, glass ? 'sheet' : 'row'), { borderRadius: t.radius.card - t.size.rim, borderCurve: 'continuous', overflow: 'hidden', padding: t.space.lg, gap: t.space.md }, style]}>{children}</View></RimBorder>;
}
export function Button({ label, onPress, disabled, loading, tone = 'secondary', icon, accessibilityLabel, testID, compact = false }: {
  label: string; onPress: () => void; disabled?: boolean; loading?: boolean; tone?: 'primary' | 'secondary' | 'destructive' | 'icon';
  icon?: ComponentProps<typeof UiIcon>['name']; accessibilityLabel?: string; testID?: string; compact?: boolean;
}) {
  const { theme } = usePowerTheme();
  const fill = tone === 'primary' ? theme.accent : tone === 'destructive' ? `${t.color.destructive}24` : theme.surface;
  const ink = tone === 'primary' ? theme.background : tone === 'destructive' ? t.color.destructive : theme.text;
  const [focused, setFocused] = useState(false);
  return <Pressable testID={testID} accessibilityRole="button" accessibilityLabel={accessibilityLabel ?? label} disabled={disabled || loading}
    onFocus={() => setFocused(keyboardFocusVisible())} onBlur={() => setFocused(false)}
    aria-busy={loading} onPress={() => { haptics.press(); onPress(); }}
    style={({ pressed }) => [{ ...material(theme), backgroundColor: fill, minHeight: tone === 'icon' ? t.size.hit : t.size.button,
      minWidth: t.size.hit, paddingHorizontal: compact ? t.space.sm : t.space.lg, borderWidth: t.size.controlBorder, borderColor: focused ? theme.text : theme.border,
      borderRadius: tone === 'icon' ? t.radius.pill : t.radius.button, borderCurve: 'continuous', justifyContent: 'center', alignItems: 'center',
      opacity: disabled ? .5 : 1, cursor: 'pointer', transform: [{ scale: pressed ? .985 : 1 }] }]}>
    <View style={{ flexDirection: 'row', gap: t.space.sm, alignItems: 'center', opacity: loading ? 0 : 1 }}>
      {icon ? <UiIcon name={icon} color={ink} size={t.size.icon} /> : null}<Text style={[compact ? t.type.caption : t.type.callout, { color: ink }]}>{tone === 'icon' ? '' : label}</Text>
    </View>{loading ? <ActivityIndicator color={ink} style={{ position: 'absolute' }} /> : null}
  </Pressable>;
}
export function StatusChip({ label, state = 'unknown' }: { label: string; state?: 'reachable' | 'unavailable' | 'unknown' | 'pending' | 'failure' }) {
  const { theme } = usePowerTheme();
  const color = state === 'reachable' ? t.color.online : state === 'pending' ? t.color.waking : state === 'failure' ? t.color.destructive : t.color.unavailable;
  return <View style={{ alignSelf: 'flex-start', minHeight: t.space.xxl, borderRadius: t.radius.input, borderWidth: t.size.rim, borderColor: theme.border, backgroundColor: `${color}24`, paddingHorizontal: t.space.sm, flexDirection: 'row', alignItems: 'center', gap: t.space.xs }}>
    <View style={{ width: t.space.xs, height: t.space.xs, borderRadius: t.radius.pill, borderWidth: t.size.rim, borderColor: color, backgroundColor: state === 'unavailable' || state === 'unknown' ? t.color.transparent : color }} />
    <Text style={[t.type.caption, { color: t.color.text1 }]}>{label}</Text>
  </View>;
}
export function SegmentedControl<T extends string>({ value, options, onChange, label }: { value: T; options: { value: T; label: string }[]; onChange: (value: T) => void; label: string }) {
  const { theme } = usePowerTheme();
  return <RimBorder radius={t.radius.card}><View role="group" accessibilityLabel={label} style={{ flexDirection: 'row', padding: t.space.xxs, backgroundColor: theme.surface, borderRadius: t.radius.card - t.size.rim }}>
    {options.map(option => <Pressable key={option.value} accessibilityRole="button" aria-pressed={value === option.value} onPress={() => { haptics.selection(); onChange(option.value); }}
      style={{ flex: 1, minHeight: t.size.hit, alignItems: 'center', justifyContent: 'center', backgroundColor: value === option.value ? theme.accentSoft : t.color.transparent, borderWidth: t.size.controlBorder, borderColor: theme.border, borderRadius: t.radius.card - t.space.xxs }}>
      <Text style={[t.type.callout, { color: value === option.value ? theme.text : theme.textSecondary }]}>{option.label}</Text>
    </Pressable>)}
  </View></RimBorder>;
}
export function Toggle({ value, onChange, label, disabled = false }: { value: boolean; onChange: (value: boolean) => void; label: string; disabled?: boolean }) {
  return <BinarySwitch value={value} label={label} disabled={disabled} onChange={onChange} />;
}
export const Input = Field;
export const BottomSheet = ConfirmationDialog;
export function Toast({ title, detail, visible }: { title: string; detail?: string; visible: boolean }) {
  if (!visible) return null;
  return <Surface glass><Text accessibilityLiveRegion="polite" style={[t.type.callout, { color: t.color.text1 }]}>{title}</Text>{detail ? <Text style={[t.type.subhead, { color: t.color.text2 }]}>{detail}</Text> : null}</Surface>;
}
export function Dropdown<T extends string>({ visible, title, options, onChange, onClose }: { visible: boolean; title: string; options: { value: T; label: string }[]; onChange: (value: T) => void; onClose: () => void }) {
  return <BottomSheet visible={visible} title={title} onClose={onClose}>{options.map(option => <Button key={option.value} label={option.label} onPress={() => onChange(option.value)} />)}</BottomSheet>;
}
