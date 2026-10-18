import { tokens as designTokens } from '@/theme/tokens';
import { useState } from 'react';
import { Pressable } from 'react-native';
import { UiIcon } from '@/components/power/ui-icon';
import { usePowerTheme } from '@/theme/theme-context';
import { material } from './material';
import { keyboardFocusVisible } from '@/components/power/focus-visible';

export function IconButton({ label, icon, onPress }: { label: string; icon: Parameters<typeof UiIcon>[0]['name']; onPress: () => void }) {
  const { theme } = usePowerTheme();
  const [focused, setFocused] = useState(false);
  return <Pressable accessibilityRole="button" accessibilityLabel={label} onPress={onPress}
    onFocus={() => setFocused(keyboardFocusVisible())} onBlur={() => setFocused(false)}
    style={({ pressed }) => ({ ...material(theme), width: 48, height: 48, borderRadius: designTokens.radius.card, borderWidth: designTokens.size.controlBorder,
      borderColor: focused ? theme.text : theme.border,
      alignItems: 'center', justifyContent: 'center', transform: [{ scale: pressed ? .985 : 1 }], cursor: 'pointer' })}>
    <UiIcon name={icon} color={theme.accent} size={21} />
  </Pressable>;
}
