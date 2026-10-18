import { tokens as designTokens } from '@/theme/tokens';
import { useId } from 'react';
import { Platform, StyleSheet, View } from 'react-native';
import { LinearGradient } from 'expo-linear-gradient';
import Svg, { Defs, Ellipse, RadialGradient, Rect, Stop } from 'react-native-svg';
import { usePowerTheme } from '@/theme/theme-context';

export function OrbitBackdrop() {
  const { theme } = usePowerTheme();
  const id = `halo-${useId().replace(/:/g, '')}`;
  return <View pointerEvents="none" style={StyleSheet.absoluteFill}>
    <LinearGradient colors={[`${theme.accent}0D`, `${theme.accent}02`, designTokens.paint.ctransparent]} locations={[0, .35, 1]}
      start={{ x: .85, y: 0 }} end={{ x: .2, y: .7 }} style={StyleSheet.absoluteFill} />
    <Svg width="100%" height="100%" viewBox="0 0 440 760" preserveAspectRatio="xMidYMin slice" aria-hidden accessible={Platform.OS === 'web' ? undefined : false}>
      <Defs><RadialGradient id={id} cx="75%" cy="0%" rx="65%" ry="35%"><Stop offset="0" stopColor={theme.accent} stopOpacity=".10" /><Stop offset="1" stopColor={theme.background} stopOpacity="0" /></RadialGradient></Defs>
      <Rect width="440" height="760" fill={`url(#${id})`} />
      {[200, 320].map(r => <Ellipse key={r} cx="280" cy="-100" rx={r * 1.1} ry={r * .64} fill="none" stroke={theme.accent} strokeWidth=".6" opacity=".07" />)}
    </Svg>
  </View>;
}
