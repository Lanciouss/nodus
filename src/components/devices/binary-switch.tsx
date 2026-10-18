import { useEffect, useState } from 'react';
import { Animated, Pressable, View } from 'react-native';
import { UiIcon } from '@/components/power/ui-icon';
import { usePowerTheme } from '@/theme/theme-context';
import { useReducedMotionPreference } from '@/components/power/use-reduced-motion';
import { keyboardFocusVisible } from '@/components/power/focus-visible';
import { tokens as t } from '@/theme/tokens';
import { Text } from '@/components/premium/text';

export function BinarySwitch({ label, value, onChange, disabled = false, showLabel = true }: { label: string; value: boolean; onChange: (value: boolean) => void; disabled?: boolean; showLabel?: boolean }) {
  const { theme } = usePowerTheme();
  const reduced = useReducedMotionPreference();
  const [position] = useState(() => new Animated.Value(value ? 1 : 0));
  const [focused, setFocused] = useState(false);
  const color = value ? '#56F5A0' : '#FF727F';
  const icon = /motion/i.test(label) ? 'pause' : /background/i.test(label) ? 'waves' : /controller/i.test(label) ? 'server' : /wake/i.test(label) ? 'wake' : 'schedule';
  useEffect(() => {
    const motion = Animated.timing(position, { toValue: value ? 1 : 0, duration: reduced ? 0 : 160, useNativeDriver: false });
    motion.start(); return () => motion.stop();
  }, [value, position, reduced]);
  return <Pressable accessibilityRole="switch" accessibilityLabel={label} aria-checked={value} accessibilityState={{ checked: value, disabled }} disabled={disabled}
    onPress={() => onChange(!value)} onFocus={() => setFocused(keyboardFocusVisible())} onBlur={() => setFocused(false)}
    style={({ pressed }) => ({ alignSelf: showLabel ? 'stretch' : 'flex-start', minWidth: 0, flexShrink: 1, minHeight: 48, flexDirection: 'row', alignItems: 'center', gap: t.space.md, paddingHorizontal: t.space.md, paddingVertical: t.space.sm, cursor: 'pointer', opacity: disabled ? .45 : pressed ? .8 : 1, borderRadius: t.radius.input, backgroundColor: theme.surface, boxShadow: '0 3px 10px #00000030', borderWidth: 1, borderColor: focused ? theme.text : 'transparent' })}>
    <UiIcon name={icon} color={theme.textSecondary} size={20} />
    {showLabel ? <Text style={[t.type.callout, { color: theme.text, flex: 1, minWidth: 0 }]}>{label}</Text> : null}
      <View style={{ width: 48, height: 28, flexShrink: 0, padding: 3, borderRadius: t.radius.pill, backgroundColor: `${color}26` }}>
        <Animated.View style={{ width: 22, height: 22, borderRadius: 11, backgroundColor: color, alignItems: 'center', justifyContent: 'center', boxShadow: `0 2px 6px #00000040`, transform: [{ translateX: position.interpolate({ inputRange: [0, 1], outputRange: [0, 20] }) }] }}><UiIcon name={value ? 'check' : 'close'} color={theme.background} size={13} /></Animated.View>
      </View>
  </Pressable>;
}
