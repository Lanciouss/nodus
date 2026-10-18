import { Text } from '@/components/premium/text';
import { tokens as designTokens } from '@/theme/tokens';
import { StyleSheet, View } from 'react-native';

import { usePowerTheme } from '@/theme/theme-context';

export function SectionLabel({
  eyebrow,
  right,
}: {
  eyebrow: string;
  right?: string;
}) {
  const { theme } = usePowerTheme();
  return (
    <View style={styles.row}>
      <Text style={[styles.eyebrow, { color: theme.textMuted }]}>{eyebrow.toUpperCase()}</Text>
      {right ? <Text style={[styles.right, { color: theme.textMuted }]}>{right}</Text> : null}
    </View>
  );
}

const styles = StyleSheet.create({
  row: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    gap: designTokens.space.sm,
  },
  eyebrow: {
    fontSize: designTokens.type.overline.fontSize,
    fontWeight: '600',
    letterSpacing: 1.05,
  },
  right: {
    fontFamily: 'Courier',
    fontSize: designTokens.type.overline.fontSize,
    letterSpacing: 0.35,
  },
});
