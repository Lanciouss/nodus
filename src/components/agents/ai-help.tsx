import { useState, type PropsWithChildren } from 'react';
import { Pressable } from 'react-native';
import { ConfirmationDialog } from '@/components/devices/confirmation-dialog';
import { UiIcon } from '@/components/power/ui-icon';
import { keyboardFocusVisible } from '@/components/power/focus-visible';
import { usePowerTheme } from '@/theme/theme-context';
import { tokens as t } from '@/theme/tokens';

export function AiHelp({ title, children }: PropsWithChildren<{ title: string }>) {
  const { theme } = usePowerTheme();
  const [open, setOpen] = useState(false), [focused, setFocused] = useState(false);
  return <>
    <Pressable accessibilityRole="button" accessibilityLabel={`About ${title}`} onPress={() => setOpen(true)} onFocus={() => setFocused(keyboardFocusVisible())} onBlur={() => setFocused(false)}
      style={({ pressed }) => ({ width: 44, height: 44, flexShrink: 0, borderRadius: t.radius.input, borderWidth: 1, borderColor: focused ? theme.text : 'transparent', alignItems: 'center', justifyContent: 'center', cursor: 'pointer', opacity: pressed ? .65 : 1 })}>
      <UiIcon name="info" color={theme.textSecondary} size={20} />
    </Pressable>
    <ConfirmationDialog visible={open} title={title} onClose={() => setOpen(false)}>{children}</ConfirmationDialog>
  </>;
}
