import { Text } from '@/components/premium/text';
import { tokens as designTokens } from '@/theme/tokens';
import { PropsWithChildren, useState } from 'react';
import { Pressable, View } from 'react-native';
import { usePowerTheme } from '@/theme/theme-context';
import { Presence } from '@/components/power/presence';
import { UiIcon } from '@/components/power/ui-icon';
import { settingsStyles } from './settings-ui';
import { keyboardFocusVisible } from '@/components/power/focus-visible';
import { material } from '@/components/workspace/material';

export function Disclosure({ label, initiallyOpen = false, children }: PropsWithChildren<{ label: string; initiallyOpen?: boolean }>) {
  const [open, setOpen] = useState(initiallyOpen);
  const [focused, setFocused] = useState(false);
  const { theme } = usePowerTheme();
  return <View style={{ gap: designTokens.space.lg }}>
    <Pressable accessibilityRole="button" accessibilityState={{ expanded: open }} onPress={() => setOpen(!open)}
      onFocus={() => setFocused(keyboardFocusVisible())} onBlur={() => setFocused(false)}
      style={[settingsStyles.action, material(theme), { flexDirection: 'row', justifyContent: 'space-between', gap: designTokens.space.sm, borderColor: focused ? theme.text : theme.border }]}>
      <Text style={[designTokens.type.callout, { color: theme.text, flex: 1, textAlign: 'left' }]}>{label}</Text>
      <UiIcon name={open ? 'up' : 'down'} color={theme.textSecondary} />
    </Pressable>
    <Presence visible={open} style={{ gap: designTokens.space.lg }}>{children}</Presence>
  </View>;
}
