import { Text } from '@/components/premium/text';
import { tokens as designTokens } from '@/theme/tokens';
import { StyleSheet, View } from 'react-native';

import { usePowerTheme } from '@/theme/theme-context';

type StatusTone = 'accent' | 'success' | 'warning' | 'muted';

export function StatusPill({ label, tone = 'accent' }: { label: string; tone?: StatusTone }) {
  const { theme } = usePowerTheme();
  const color =
    tone === 'success'
      ? theme.success
      : tone === 'warning'
        ? theme.warning
        : tone === 'muted'
          ? theme.textMuted
          : theme.accent;

  return (
    <View style={[styles.pill, { borderColor: theme.border, backgroundColor: `${color}13` }]}>
      <View style={[styles.dot, { backgroundColor: color, shadowColor: color }]} />
      <Text style={[styles.text, { color }]}>{label}</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  pill: {
    minHeight: 28,
    paddingVertical: designTokens.space.xs,
    flexShrink: 0,
    paddingHorizontal: designTokens.space.sm,
    borderWidth: StyleSheet.hairlineWidth,
    borderRadius: designTokens.radius.chip,
    flexDirection: 'row',
    alignItems: 'center',
    gap: designTokens.space.xs,
  },
  dot: {
    width: 6,
    height: 6,
    borderRadius: designTokens.radius.pill,
    shadowOpacity: designTokens.shadowValues.n0_8,
    shadowRadius: designTokens.shadowValues.n7,
  },
  text: {
    fontSize: designTokens.type.caption.fontSize,
    lineHeight: designTokens.type.subhead.lineHeight,
    fontWeight: '600',
  },
});
