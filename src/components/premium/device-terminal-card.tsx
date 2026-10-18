import { Text } from '@/components/premium/text';
import { Pressable, View } from 'react-native';
import { usePowerTheme } from '@/theme/theme-context';
import { tokens as t } from '@/theme/tokens';
import { DeviceLens } from '@/components/workspace/device-lens';
import { RimBorder } from './primitives';
import { material } from '@/components/workspace/material';
import { UiIcon } from '@/components/power/ui-icon';

export function DeviceTerminalCard({ name, onPress }: { name: string; onPress: () => void }) {
  const { theme } = usePowerTheme();
  return <RimBorder><Pressable accessibilityRole="button" accessibilityLabel={`Open terminal for ${name}`} onPress={onPress}
    style={({ pressed }) => ({ ...material(theme, 'row'), minHeight: 64, borderRadius: t.radius.card - t.size.rim, borderCurve: 'continuous',
      padding: t.space.md, flexDirection: 'row', gap: t.space.sm, alignItems: 'center', cursor: 'pointer', transform: [{ scale: pressed ? .99 : 1 }] })}>
    <DeviceLens size={t.size.hit} icon="terminal" />
    <Text style={[t.type.callout, { flex: 1, minWidth: 0, color: theme.text, textAlign: 'center' }]}>{name}</Text>
    <View style={{ width: t.size.hit, alignItems: 'center' }}><UiIcon name="next" color={theme.accent} /></View>
  </Pressable></RimBorder>;
}
