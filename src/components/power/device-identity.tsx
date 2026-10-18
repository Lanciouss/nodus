import { Text } from '@/components/premium/text';
import { StyleSheet, View } from 'react-native';
import { OsLogo } from '@/components/power/os-logo';
import { usePowerTheme } from '@/theme/theme-context';
import { typography } from '@/theme/typography';
import { tokens as t } from '@/theme/tokens';

export function DeviceIdentity({ name, osId, osName, large = false }: { name: string; osId?: string; osName?: string; large?: boolean }) {
  const { theme } = usePowerTheme();
  return (
    <View style={styles.row}>
      <View style={styles.logo} accessibilityRole="image" accessibilityLabel={osName ?? 'Operating system unknown'}>
        <OsLogo osId={osId} />
      </View>
      <Text numberOfLines={2} accessibilityRole={large ? 'header' : undefined} maxFontSizeMultiplier={large ? t.effect.fontScaleMax : undefined} aria-level={large ? 1 : undefined} style={[styles.name, large ? t.type.title1 : t.type.headline, { color: theme.text }]}>{name}</Text>
    </View>
  );
}
const styles = StyleSheet.create({
  row: { flexDirection: 'row', alignItems: 'flex-start', gap: t.space.sm, minWidth: 0 },
  logo: { paddingTop: t.space.xxs, flexShrink: 0 },
  name: { fontFamily: typography.emphasis, flex: 1, minWidth: 0, fontSize: t.type.headline.fontSize, lineHeight: t.type.body.lineHeight, fontWeight: '600' },
  largeName: { fontSize: t.type.title2.fontSize, lineHeight: t.type.title2.lineHeight },
});
