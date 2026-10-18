import { Text } from '@/components/premium/text';
import { tokens as designTokens } from '@/theme/tokens';
import { Pressable, StyleSheet, View } from 'react-native';
import { DeviceIdentity } from '@/components/power/device-identity';
import { StatusPill } from '@/components/power/status-pill';
import { usePowerTheme } from '@/theme/theme-context';

export function DeviceCard({ kind, name, osId, osName, subtitle, status, statusTone = 'accent', nextTime, nextDetail, onOpen }: {
  kind: 'server' | 'laptop'; name: string; osId?: string; osName?: string; subtitle: string;
  status: string; statusTone?: 'accent' | 'success' | 'warning' | 'muted';
  nextTime: string; nextDetail: string; onOpen?: () => void;
}) {
  const { theme } = usePowerTheme();
  const accent = kind === 'server' ? theme.accent : theme.accentSecondary;
  const [clock, meridiem] = nextTime.split(' ');
  return (
    <View style={[styles.card, { backgroundColor: theme.surface, borderColor: theme.border }]}>
      <View style={[styles.edge, { backgroundColor: accent }]} />
      <View style={styles.header}>
        <DeviceIdentity name={name} osId={osId} osName={osName} />
        <View style={styles.subtitleRow}>
          <Text style={[styles.subtitle, { color: theme.textSecondary }]}>{subtitle}</Text>
          <StatusPill label={status} tone={statusTone} />
        </View>
      </View>
      <View style={[styles.next, { borderTopColor: theme.border }]}>
        <Text style={[styles.nextLabel, { color: theme.textSecondary }]}>Next shutdown</Text>
        <View style={styles.timeRow}>
          <Text style={[styles.time, { color: theme.text }]}>{clock}</Text>
          <Text style={[styles.meridiem, { color: accent }]}>{meridiem}</Text>
        </View>
        <Text style={[styles.nextDetail, { color: theme.textSecondary }]}>{nextDetail}</Text>
      </View>
      <Pressable accessibilityRole="button" accessibilityLabel={`Open ${name}`} onPress={onOpen}
        style={[styles.open, { borderColor: theme.borderStrong }]}>
        <Text style={[styles.openText, { color: accent }]}>Open device</Text>
        <Text style={[styles.openArrow, { color: accent }]}>→</Text>
      </Pressable>
    </View>
  );
}
const styles = StyleSheet.create({
  card: { borderRadius: designTokens.radius.button, borderWidth: StyleSheet.hairlineWidth, padding: designTokens.space.lg, gap: designTokens.space.lg, overflow: 'hidden' },
  edge: { position: 'absolute', left: 0, top: 18, bottom: 18, width: 2, borderRadius: designTokens.radius.pill },
  header: { gap: designTokens.space.md },
  subtitleRow: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: designTokens.space.sm },
  subtitle: { flexShrink: 1, fontSize: designTokens.type.subhead.fontSize, lineHeight: designTokens.type.subhead.lineHeight },
  next: { borderTopWidth: StyleSheet.hairlineWidth, paddingTop: designTokens.space.lg, gap: designTokens.space.xs },
  nextLabel: { fontSize: designTokens.type.subhead.fontSize, lineHeight: designTokens.type.subhead.lineHeight },
  timeRow: { flexDirection: 'row', alignItems: 'baseline', flexWrap: 'wrap', columnGap: designTokens.space.sm },
  time: { fontFamily: 'BoldFrameTwo', fontSize: designTokens.type.display.fontSize, lineHeight: designTokens.type.display.lineHeight },
  meridiem: { fontFamily: 'BoldFrameOne', fontSize: designTokens.type.title2.fontSize, lineHeight: designTokens.type.title2.lineHeight },
  nextDetail: { fontSize: designTokens.type.caption.fontSize, lineHeight: designTokens.type.subhead.lineHeight },
  open: { minHeight: 46, borderTopWidth: StyleSheet.hairlineWidth, paddingTop: designTokens.space.md, flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', gap: designTokens.space.md },
  openText: { fontSize: designTokens.type.callout.fontSize, lineHeight: designTokens.type.callout.lineHeight, fontWeight: '600', flexShrink: 1 },
  openArrow: { fontSize: designTokens.type.title2.fontSize, lineHeight: designTokens.type.title2.lineHeight },
});
