import { Text } from '@/components/premium/text';
import { tokens as designTokens } from '@/theme/tokens';
import { Pressable, StyleSheet, View } from 'react-native';

import { PowerToggle } from '@/components/power/toggle';
import { usePowerTheme } from '@/theme/theme-context';

export function PolicyCard({
  kind,
  enabled,
  rule,
  next,
  managedBy,
  onToggle,
  onManage,
}: {
  kind: 'AUTO BOOT' | 'AUTO SHUTDOWN';
  enabled: boolean;
  rule: string;
  next: string;
  managedBy: string;
  onToggle?: (value: boolean) => void;
  onManage?: () => void;
}) {
  const { theme } = usePowerTheme();
  const accent = kind === 'AUTO SHUTDOWN' ? theme.warning : theme.accent;

  return (
    <View style={[styles.card, { backgroundColor: theme.surface, borderColor: theme.border }]}> 
      <View style={[styles.rail, { backgroundColor: accent }]} />
      <View style={styles.header}>
        <View style={{ flex: 1 }}>
          <Text style={[styles.kind, { color: accent }]}>{kind === 'AUTO BOOT' ? 'Auto boot' : 'Auto shutdown'}</Text>
          <Text style={[styles.managed, { color: theme.textSecondary }]}>{managedBy}</Text>
        </View>
        <PowerToggle label={kind === 'AUTO BOOT' ? 'Auto boot' : 'Auto shutdown'} value={enabled} onChange={onToggle} />
      </View>

      <View style={styles.values}>
        <View style={styles.valueBlock}>
          <Text style={[styles.label, { color: theme.textSecondary }]}>Repeat</Text>
          <Text style={[styles.value, { color: theme.text }]}>{rule}</Text>
        </View>
        <View style={styles.valueBlock}>
          <Text style={[styles.label, { color: theme.textSecondary }]}>Next</Text>
          <Text style={[styles.value, { color: accent }]}>{next}</Text>
        </View>
      </View>

      <Pressable accessibilityRole="button" onPress={onManage} style={[styles.manageRow, { borderTopColor: theme.border }]}>
        <Text style={[styles.manage, { color: theme.textSecondary }]}>Edit schedule</Text>
        <Text style={[styles.manage, { color: accent }]}>›</Text>
      </Pressable>
    </View>
  );
}

const styles = StyleSheet.create({
  card: {
    borderRadius: designTokens.radius.input,
    borderWidth: StyleSheet.hairlineWidth,
    padding: designTokens.space.lg,
    gap: designTokens.space.md,
    overflow: 'hidden',
  },
  rail: {
    position: 'absolute',
    left: 0,
    top: 6,
    bottom: 6,
    width: 2,
    borderRadius: designTokens.radius.pill,
  },
  header: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: designTokens.space.sm,
  },
  kind: {
    fontWeight: '600',
    fontSize: designTokens.type.body.fontSize,
    letterSpacing: 0.2,
  },
  managed: {
    marginTop: designTokens.space.xxs,
    fontSize: designTokens.type.caption.fontSize,
  },
  values: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: designTokens.space.sm,
  },
  valueBlock: {
    flexBasis: 130,
    flexGrow: 1,
  },
  label: {
    
    fontSize: designTokens.type.caption.fontSize,
    letterSpacing: 0.2,
  },
  value: {
    marginTop: designTokens.space.xs,
    
    fontSize: designTokens.type.caption.fontSize,
    fontWeight: '600',
    lineHeight: designTokens.type.subhead.lineHeight,
  },
  manageRow: {
    borderTopWidth: StyleSheet.hairlineWidth,
    paddingTop: designTokens.space.sm,
    minHeight: 44,
    alignItems: 'center',
    flexDirection: 'row',
    justifyContent: 'space-between',
  },
  manage: {
    fontSize: designTokens.type.caption.fontSize,
    fontWeight: '600',
  },
});
