import { Text } from '@/components/premium/text';
import { Children, type PropsWithChildren } from 'react';
import { Platform, StyleSheet, View } from 'react-native';
import Svg, { Circle, Path } from 'react-native-svg';
import { LinearGradient } from 'expo-linear-gradient';
import { UiIcon } from '@/components/power/ui-icon';
import { usePowerTheme } from '@/theme/theme-context';
import { KineticButton, type KineticState } from '@/components/power/kinetic-button';
import { typography } from '@/theme/typography';
import { DeviceLens } from './device-lens';
import { tokens as t } from '@/theme/tokens';

export function RadialControls({ children, controller = false, osId, idLike }: PropsWithChildren<{ controller?: boolean; osId?: string; idLike?: string[] }>) {
  const { theme } = usePowerTheme();
  const actions = Children.toArray(children);
  return <View style={{ paddingTop: t.space.xs, gap: t.space.xxl }}>
    <Svg width="100%" height="160" viewBox="0 0 360 160" preserveAspectRatio="none" style={StyleSheet.absoluteFill} aria-hidden accessible={Platform.OS === 'web' ? undefined : false}>
      {actions.map((_, i) => <Path key={i} d={`M180,50 Q180,80 ${360 * (i + .5) / actions.length},154`} fill="none" stroke={theme.accent} strokeWidth=".8" opacity=".24" />)}
      <Circle cx="180" cy="50" r="49" fill="none" stroke={theme.accent} opacity=".07" />
    </Svg>
    <View style={{ alignSelf: 'center' }}><DeviceLens size={t.size.heroNode} icon={controller ? 'server' : 'devices'} osId={osId} idLike={idLike} hub /></View>
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', justifyContent: 'space-evenly', gap: t.space.sm }}>{children}</View>
  </View>;
}

export function OrbitAction({ label, icon, tone = 'accent', state = 'idle', disabled, onPress }: {
  label: string; icon: Parameters<typeof UiIcon>[0]['name']; tone?: 'accent' | 'warning' | 'danger' | 'neutral'; state?: KineticState; disabled?: boolean; onPress: () => void;
}) {
  const { theme } = usePowerTheme();
  const color = tone === 'danger' ? t.color.destructive : tone === 'warning' ? theme.warning : theme.accent;
  return <View style={{ flex: 1, minWidth: 66, alignItems: 'center', gap: t.space.sm }}>
    <KineticButton label={label} orbital state={state} tone={tone} disabled={disabled} onPress={onPress}>
      <UiIcon name={icon} color={color} size={23} />
    </KineticButton>
    <Text style={{ color: theme.textSecondary, fontFamily: typography.body, fontSize: t.type.subhead.fontSize, lineHeight: t.type.subhead.lineHeight, textAlign: 'center', maxWidth: 96 }}>{label}</Text>
  </View>;
}
