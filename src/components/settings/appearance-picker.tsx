import { Text } from '@/components/premium/text';
import { tokens as designTokens } from '@/theme/tokens';
import { useId, useState, type KeyboardEvent } from 'react';
import { Platform, Pressable, View } from 'react-native';
import { usePowerTheme } from '@/theme/theme-context';
import { themeOrder, themes } from '@/theme/themes';
import { UiIcon } from '@/components/power/ui-icon';
import { Copy } from '@/components/devices/settings-ui';
import { ThemePreview } from '@/components/workspace/theme-preview';
import { typography } from '@/theme/typography';
import { material } from '@/components/workspace/material';
import { keyboardFocusVisible } from '@/components/power/focus-visible';

export function AppearancePicker() {
  const { theme, themeName, setThemeName, storageError } = usePowerTheme();
  const [focused, setFocused] = useState<string | null>(null);
  const groupId = useId();
  function selectWithKeyboard(event: KeyboardEvent, name: typeof themeName) {
    const index = themeOrder.indexOf(name);
    const next = event.key === 'Home' ? 0 : event.key === 'End' ? themeOrder.length - 1
      : ['ArrowRight', 'ArrowDown'].includes(event.key) ? (index + 1) % themeOrder.length
      : ['ArrowLeft', 'ArrowUp'].includes(event.key) ? (index + themeOrder.length - 1) % themeOrder.length
      : [' ', 'Spacebar'].includes(event.key) ? index : null;
    if (next === null) return;
    event.preventDefault();
    setThemeName(themeOrder[next]);
    document.getElementById(`${groupId}-${themeOrder[next]}`)?.focus();
  }
  return <View style={{ gap: designTokens.space.lg }}>
    <View accessibilityRole="radiogroup" accessibilityLabel="Color theme" style={{ gap: designTokens.space.sm }}>
      {themeOrder.map(name => {
        const item = themes[name]; const selected = name === themeName;
        return <Pressable key={name} accessibilityRole="radio" accessibilityLabel={item.label} accessibilityState={{ checked: selected }} aria-checked={selected}
          nativeID={`${groupId}-${name}`} tabIndex={Platform.OS === 'web' ? selected ? 0 : -1 : undefined}
          {...(Platform.OS === 'web' ? { onKeyDown: (event: KeyboardEvent) => selectWithKeyboard(event, name) } : {})}
          onPress={() => setThemeName(name)} onFocus={() => setFocused(keyboardFocusVisible() ? name : null)} onBlur={() => setFocused(null)}
          style={({ pressed }) => ({ ...material(theme, 'row'), cursor: 'pointer', minHeight: 76, padding: designTokens.space.sm, flexDirection: 'row', alignItems: 'center', gap: designTokens.space.sm,
            borderWidth: designTokens.size.controlBorder, borderRadius: designTokens.radius.button, borderColor: focused === name ? theme.text : theme.border,
            backgroundColor: selected ? theme.surfaceHigh : theme.surfaceLow, transform: [{ scale: pressed ? .99 : 1 }] })}>
          <ThemePreview theme={item} />
          <Text style={{ fontFamily: typography.emphasis, flex: 1, color: theme.text, fontSize: designTokens.type.body.fontSize, lineHeight: designTokens.type.body.lineHeight, textAlign: 'center' }}>{item.label}</Text>
          <View style={{ width: 24, height: 24, borderRadius: designTokens.radius.input, borderWidth: 1, borderColor: selected ? item.accent : theme.borderStrong, backgroundColor: selected ? item.accent : designTokens.paint.ctransparent, alignItems: 'center', justifyContent: 'center' }}>
            {selected ? <UiIcon name="check" color={item.background} size={16} /> : null}
          </View>
        </Pressable>;
      })}
    </View>
    {storageError ? <Copy error>{storageError} Select a theme again to retry saving.</Copy> : null}
  </View>;
}
