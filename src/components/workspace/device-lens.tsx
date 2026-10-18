import { memo, useId } from 'react';
import { Platform, StyleSheet, View } from 'react-native';
import { LinearGradient } from 'expo-linear-gradient';
import Svg, { Defs, LinearGradient as SvgGradient, Path, Stop } from 'react-native-svg';
import { UiIcon } from '@/components/power/ui-icon';
import { usePowerTheme } from '@/theme/theme-context';
import { tokens as t } from '@/theme/tokens';
import { OsLogo } from '@/components/power/os-logo';
import { osLogoId } from '@/domain/operating-system';

export const DeviceLens = memo(function DeviceLens({ size, icon, osId, idLike, color, hub = false, state }: {
  size: number; icon: Parameters<typeof UiIcon>[0]['name']; osId?: string; idLike?: string[]; color?: string; hub?: boolean; state?: 'reachable' | 'unavailable' | 'unknown';
}) {
  const { theme } = usePowerTheme();
  const ink = color ?? theme.accent;
  const id = `lens-${useId().replace(/:/g, '')}`;
  return <View pointerEvents="none" style={{ width: size, height: size, flexShrink: 0, borderRadius: size / 2,
    borderWidth: t.size.rim, borderColor: hub ? `${t.color.champagne}30` : state === 'unavailable' || state === 'unknown' ? `${t.color.unavailable}30` : `${ink}26`, backgroundColor: theme.background,
    boxShadow: t.shadow.lens(ink), overflow: 'visible' }}>
    <View style={{ position: 'absolute', top: t.space.xs, left: t.space.xs, right: t.space.xs, bottom: t.space.xs, borderRadius: t.radius.pill, borderWidth: t.size.rim, borderColor: `${t.color.white}0A`, overflow: 'hidden' }}>
    <LinearGradient colors={[theme.surfaceHigh, theme.background, `${ink}19`]} locations={[0, .6, 1]}
      start={{ x: .12, y: 0 }} end={{ x: .85, y: 1 }} style={StyleSheet.absoluteFill} />
    <LinearGradient colors={[`${theme.text}12`, t.paint.ctransparent, `${ink}0A`]} locations={[0, .44, 1]}
      start={{ x: 0, y: 0 }} end={{ x: 1, y: .85 }} style={StyleSheet.absoluteFill} />
    <Svg width={size} height={size} viewBox="0 0 100 100" style={StyleSheet.absoluteFill} aria-hidden accessible={Platform.OS === 'web' ? undefined : false}>
      <Defs><SvgGradient id={id} x1="0" y1="0" x2="1" y2="1"><Stop offset="0" stopColor={theme.text} stopOpacity=".6" /><Stop offset="1" stopColor={theme.text} stopOpacity="0" /></SvgGradient></Defs>
      <Path d="M 13 47 A 38 38 0 0 1 72 18" stroke={`url(#${id})`} strokeWidth=".8" fill="none" strokeLinecap="round" />
    </Svg>
    <View style={[StyleSheet.absoluteFill, { alignItems: 'center', justifyContent: 'center' }]}>{osLogoId(osId, idLike)
      ? <OsLogo osId={osId} idLike={idLike} color={ink} size={hub ? 30 : t.size.icon} />
      : <UiIcon name={icon} color={ink} size={t.size.icon} />}</View>
    </View>
    {state ? <View style={{ position: 'absolute', bottom: t.space.none, right: t.space.none, width: t.space.md, height: t.space.md, borderRadius: t.radius.pill, borderWidth: t.space.xxs, borderColor: theme.background,
      backgroundColor: state === 'reachable' ? t.color.online : theme.background, boxShadow: state === 'reachable' ? undefined : t.shadow.ring(t.color.unavailable) }} /> : null}
  </View>;
});
