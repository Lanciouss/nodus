import { tokens as designTokens } from '@/theme/tokens';
import { useState } from 'react';
import { Pressable } from 'react-native';
import { UiIcon } from '@/components/power/ui-icon';
import { usePowerTheme } from '@/theme/theme-context';
import { material } from './material';
import { keyboardFocusVisible } from '@/components/power/focus-visible';

export function IconButton({ label, icon, onPress, disabled = false, minimal = false }: { label: string; icon: Parameters<typeof UiIcon>[0]['name']; onPress: () => void; disabled?: boolean; minimal?: boolean }) {
  const { theme } = usePowerTheme();
  const [focused, setFocused] = useState(false);
  return <Pressable accessibilityRole="button" accessibilityLabel={label} accessibilityState={{ disabled }} disabled={disabled} onPress={onPress}
    onFocus={() => setFocused(keyboardFocusVisible())} onBlur={() => setFocused(false)}
    style={({ pressed }) => ({ ...(minimal ? { backgroundColor: 'transparent' } : material(theme)), opacity: disabled ? .5 : 1, width: 48, height: 48, borderRadius: designTokens.radius.card, borderWidth: designTokens.size.controlBorder,
      borderColor: focused ? theme.text : theme.border,
      alignItems: 'center', justifyContent: 'center', transform: [{ scale: pressed ? .985 : 1 }], cursor: 'pointer' })}>
    <UiIcon name={icon} color={theme.accent} size={21} />
  </Pressable>;
}
