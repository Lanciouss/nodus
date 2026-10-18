import Svg, { Circle, Line, Rect } from 'react-native-svg';
import { LinearGradient } from 'expo-linear-gradient';
import { Platform, useWindowDimensions } from 'react-native';
import type { PowerTheme } from '@/theme/themes';
import { tokens as t } from '@/theme/tokens';

export function ThemePreview({ theme }: { theme: PowerTheme }) {
  const { width } = useWindowDimensions();
  const previewWidth = width < 480 ? 88 : 112;
  return <LinearGradient colors={[`${theme.accent}30`, theme.background, theme.background]} style={{ width: previewWidth, height: 56, flexShrink: 0, borderRadius: t.radius.input, overflow: 'hidden', borderWidth: t.size.rim, borderColor: theme.border }}>
    <Svg width={previewWidth} height={56} viewBox="0 0 76 68" aria-hidden accessible={Platform.OS === 'web' ? undefined : false}>
      {[17, 27].map(r => <Circle key={r} cx="38" cy="34" r={r} stroke={theme.accent} opacity=".12" fill="none" />)}
      <Line x1="38" y1="12" x2="38" y2="33" stroke={theme.accent} />
      <Line x1="38" y1="33" x2="15" y2="54" stroke={theme.accent} />
      <Line x1="38" y1="33" x2="61" y2="54" stroke={theme.accent} opacity=".5" />
      <Circle cx="38" cy="12" r="5" fill={theme.background} stroke={theme.accent} />
      <Circle cx="38" cy="33" r="10" fill={theme.surfaceHigh} stroke={t.color.champagne} />
      <Circle cx="15" cy="54" r="6" fill={theme.background} stroke={theme.accent} />
      <Circle cx="61" cy="54" r="6" fill={theme.background} stroke={theme.textSecondary} />
      <Rect x="35" y="29" width="6" height="8" rx="1" stroke={theme.accent} fill="none" />
    </Svg>
  </LinearGradient>;
}
