import { Text } from '@/components/premium/text';
import { tokens as designTokens } from '@/theme/tokens';
import { StyleSheet, View } from 'react-native';
import { AmbientFluid } from '@/components/power/ambient-fluid';
import { usePowerTheme } from '@/theme/theme-context';

export function TimeHero({ action, time, detail, countdown, warning = false }: {
  action: string; time: string; detail: string; countdown?: string; warning?: boolean;
}) {
  const { theme } = usePowerTheme();
  const accent = warning ? theme.warning : theme.accent;
  const [clock, meridiem] = time.split(' ');
  return (
    <AmbientFluid intensity={warning ? 0.72 : 0.52}
      style={[styles.wrap, { backgroundColor: theme.surfaceLow, borderColor: theme.border }]}>
      <Text style={[styles.label, { color: theme.textSecondary }]}>Next {action.toLowerCase()}</Text>
      <View style={styles.timeRow}>
        <Text style={[styles.time, { color: theme.text }]}>{clock}</Text>
        <Text style={[styles.meridiem, { color: accent }]}>{meridiem}</Text>
      </View>
      <Text style={[styles.detail, { color: theme.textSecondary }]}>{detail}{countdown ? ` · ${countdown}` : ''}</Text>
    </AmbientFluid>
  );
}
const styles = StyleSheet.create({
  wrap: { borderRadius: designTokens.radius.input, borderWidth: StyleSheet.hairlineWidth, padding: designTokens.space.xl, gap: designTokens.space.sm },
  label: { fontSize: designTokens.type.subhead.fontSize, lineHeight: designTokens.type.subhead.lineHeight },
  timeRow: { flexDirection: 'row', alignItems: 'baseline', flexWrap: 'wrap', columnGap: designTokens.space.sm },
  time: { fontFamily: 'BoldFrameTwo', fontSize: designTokens.type.display.fontSize, lineHeight: designTokens.type.display.lineHeight },
  meridiem: { fontFamily: 'BoldFrameOne', fontSize: designTokens.type.title2.fontSize, lineHeight: designTokens.type.title1.lineHeight },
  detail: { fontSize: designTokens.type.subhead.fontSize, lineHeight: designTokens.type.callout.lineHeight },
});
