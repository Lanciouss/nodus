import { Text } from '@/components/premium/text';
import { PropsWithChildren, useEffect, useId, useRef, useState } from 'react';
import { Platform, Pressable, ScrollView, StyleSheet, TextInput, TextInputProps, View } from 'react-native';
import { UiIcon } from '@/components/power/ui-icon';
import { usePowerTheme } from '@/theme/theme-context';
import { useDeviceConfiguration } from '@/data/configuration-context';
import { typography } from '@/theme/typography';
import { material } from '@/components/workspace/material';
import { tokens as t } from '@/theme/tokens';
import { haptics } from '@/components/premium/haptics';
import { keyboardFocusVisible } from '@/components/power/focus-visible';
import { BinarySwitch } from './binary-switch';

export function Action({ label, onPress, disabled, primary, danger }: { label: string; onPress: () => void; disabled?: boolean; primary?: boolean; danger?: boolean }) {
  const { theme } = usePowerTheme();
  const [focused, setFocused] = useState(false);
  return <Pressable accessibilityRole="button" accessibilityLabel={label} accessibilityState={{ disabled }} disabled={disabled}
    onPress={() => { haptics.press(); onPress(); }} onFocus={() => setFocused(keyboardFocusVisible())} onBlur={() => setFocused(false)}
    style={({ pressed }) => [settingsStyles.action, material(theme), { minHeight: 48, borderRadius: t.radius.button, borderCurve: 'continuous', backgroundColor: danger ? `${t.color.destructive}24` : primary ? theme.accent : theme.surface, borderColor: focused ? theme.text : theme.border, opacity: disabled ? .5 : 1, transform: [{ scale: pressed ? .985 : 1 }] }]}>
    <Text style={[t.type.callout, { color: danger ? theme.danger : primary ? theme.background : theme.text, textAlign: 'center' }]}>{label}</Text>
  </Pressable>;
}
export function BackLink({ label = 'Devices', onPress, disabled = false }: { label?: string; onPress: () => void; disabled?: boolean }) {
  const { theme } = usePowerTheme();
  const [focused, setFocused] = useState(false);
  return <Pressable accessibilityRole="button" accessibilityLabel={`Back to ${label}`} accessibilityState={{ disabled }} disabled={disabled}
    onPress={onPress} onFocus={() => setFocused(keyboardFocusVisible())} onBlur={() => setFocused(false)}
    style={[settingsStyles.backLink, { borderColor: focused ? theme.text : t.paint.ctransparent, opacity: disabled ? 0.55 : 1 }]}>
    <UiIcon name="back" color={theme.textSecondary} />
    <Text style={[settingsStyles.backLabel, { color: theme.textSecondary }]}>{label}</Text>
  </Pressable>;
}
export function Copy({ children, error = false, status = false, nativeID }: PropsWithChildren<{ error?: boolean; status?: boolean; nativeID?: string }>) {
  const { theme } = usePowerTheme();
  return <Text nativeID={nativeID} accessibilityRole={error ? 'alert' : undefined} accessibilityLiveRegion={error ? 'assertive' : status ? 'polite' : undefined} style={[t.type.subhead, { color: error ? theme.danger : theme.textSecondary }]}>{children}</Text>;
}
export function Heading({ children, small, display, align = 'center' }: PropsWithChildren<{ small?: boolean; display?: boolean; align?: 'left' | 'center' }>) {
  const { theme } = usePowerTheme();
  return <Text accessibilityRole="header" aria-level={small ? 2 : 1} maxFontSizeMultiplier={t.effect.fontScaleMax} style={[small ? t.type.title2 : display ? t.type.largeTitle : t.type.title1, { color: theme.text, textAlign: align }]}>{children}</Text>;
}
export function Field({ label, hint, error, required = false, ...props }: TextInputProps & { label: string; hint?: string; error?: string; required?: boolean }) {
  const { theme } = usePowerTheme();
  const [focused, setFocused] = useState(false);
  const id = useId();
  const input = useRef<TextInput>(null);
  useEffect(() => { if (error && Platform.OS === 'web' && !document.querySelector('[aria-invalid="true"]:focus')) input.current?.focus(); }, [error]);
  return <View style={settingsStyles.field}>
    <Text style={[t.type.callout, { color: theme.text }]}>{label}{required ? ' *' : ''}</Text>
    <TextInput {...props} ref={input} nativeID={id} aria-invalid={!!error} aria-required={required} aria-describedby={error || hint ? `${id}-description` : undefined} accessibilityHint={error || hint} accessibilityLabel={label} autoCapitalize="none" autoCorrect={false} selectionColor={theme.accent}
      onFocus={() => setFocused(true)} onBlur={() => setFocused(false)} placeholderTextColor={theme.textSecondary}
      style={[settingsStyles.input, { color: theme.text, backgroundColor: theme.background, borderColor: error ? theme.danger : focused ? theme.accent : theme.borderStrong }, props.style]} />
    {error ? <Copy nativeID={`${id}-description`} error>{error}</Copy> : hint ? <Copy nativeID={`${id}-description`}>{hint}</Copy> : null}
  </View>;
}
export function Choices<T extends string>({ label, value, options, onChange, disabled = false }: { label: string; value: T; options: { value: T; label: string }[]; onChange: (value: T) => void; disabled?: boolean }) {
  const { theme } = usePowerTheme();
  const [focused, setFocused] = useState<string | null>(null);
  const binary = options.length === 2 && options.some(option => option.value === 'on' || option.value === 'yes') && options.some(option => option.value === 'off' || option.value === 'no');
  if (binary) {
    const positive = options.find(option => option.value === 'on' || option.value === 'yes')!;
    const negative = options.find(option => option.value === 'off' || option.value === 'no')!;
    return <BinarySwitch label={label} value={value === positive.value} disabled={disabled} onChange={checked => onChange(checked ? positive.value : negative.value)} />;
  }
  return <View style={settingsStyles.field}>
    <Text style={[t.type.callout, { color: theme.text }]}>{label}</Text>
    <View role="group" accessibilityLabel={label} style={settingsStyles.options}>
      {options.map((option) => <Pressable key={option.value} disabled={disabled} accessibilityRole="button" accessibilityLabel={`${label}: ${option.label}`} aria-pressed={option.value === value} accessibilityState={{ selected: option.value === value, disabled }}
        onPress={() => onChange(option.value)} onFocus={() => setFocused(keyboardFocusVisible() ? option.value : null)} onBlur={() => setFocused(null)}
        style={({ pressed }) => [settingsStyles.option, material(theme), { flexBasis: options.length > 3 ? '46%' : 0, flexGrow: 1, backgroundColor: option.value === value ? theme.accentSoft : theme.surfaceLow, borderColor: focused === option.value ? theme.text : theme.border, opacity: disabled ? .5 : 1, transform: [{ scale: pressed ? .985 : 1 }] }]}>
        <Text style={[t.type.callout, { color: option.value === value ? theme.accent : theme.textSecondary, flexShrink: 1, textAlign: 'center' }]}>{option.label}</Text>
      </Pressable>)}
    </View>
  </View>;
}
export function ConfigurationGate({ children }: PropsWithChildren) {
  const { config, error, retry } = useDeviceConfiguration();
  if (config) return children;
  return <ScrollView contentContainerStyle={settingsStyles.page}>
    <Heading>Device settings</Heading>
    <Copy error={!!error}>{error ?? 'Loading saved devices…'}</Copy>
    {error ? <Action label="Retry loading" onPress={retry} /> : null}
  </ScrollView>;
}
export const settingsStyles = StyleSheet.create({
  page: { width: '100%', maxWidth: 680, alignSelf: 'center', paddingHorizontal: t.space.lg, paddingTop: t.space.md, paddingBottom: t.space.lg, gap: t.space.md },
  group: { gap: t.space.sm, paddingTop: t.space.sm },
  field: { gap: t.space.sm, minWidth: 0 },
  input: { fontFamily: typography.body, minHeight: 48, borderWidth: 1, borderRadius: t.radius.input, padding: t.space.md, fontSize: t.type.body.fontSize, lineHeight: t.type.body.lineHeight },
  action: { cursor: 'pointer', flexShrink: 0, minHeight: 48, paddingHorizontal: t.space.md, paddingVertical: t.space.md, borderWidth: t.size.controlBorder, borderRadius: t.radius.input, alignItems: 'center', justifyContent: 'center' },
  options: { flexDirection: 'row', flexWrap: 'wrap', justifyContent: 'flex-start', gap: t.space.sm },
  option: { cursor: 'pointer', flexDirection: 'row', alignItems: 'center', gap: t.space.sm, minWidth: 0, minHeight: 48, maxWidth: '100%', borderWidth: t.size.controlBorder, borderRadius: t.radius.input, paddingHorizontal: t.space.md, paddingVertical: t.space.md, justifyContent: 'center' },
  row: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', gap: t.space.md },
  panel: { padding: t.space.lg, borderRadius: t.radius.sheet, borderWidth: 1, gap: t.space.md },
  editorBody: { width: '100%', padding: t.space.lg, paddingBottom: t.space.xl, gap: t.space.xl },
  footer: { padding: t.space.lg, borderTopWidth: 1, flexDirection: 'row', gap: t.space.sm, flexShrink: 0 },
  backLink: { cursor: 'pointer', alignSelf: 'flex-start', minHeight: 44, borderWidth: 1, borderRadius: t.radius.chip, flexDirection: 'row', alignItems: 'center', gap: t.space.xs, paddingHorizontal: t.space.sm, marginLeft: t.space.none, marginTop: t.space.none, marginBottom: t.space.none },
  backGlyph: { fontSize: t.type.title1.fontSize, lineHeight: t.type.title1.lineHeight },
  backLabel: { fontSize: t.type.body.fontSize, lineHeight: t.type.body.lineHeight, fontWeight: '600' },
});
