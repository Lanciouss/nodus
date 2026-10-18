import { useEffect, useId } from 'react';
import { Platform, StyleSheet, useWindowDimensions, View } from 'react-native';
import Svg, { Defs, Ellipse, Path, RadialGradient, Rect, Stop } from 'react-native-svg';
import Animated, { cancelAnimation, Easing, useAnimatedStyle, useSharedValue, withRepeat, withTiming, type SharedValue } from 'react-native-reanimated';
import { usePowerTheme } from '@/theme/theme-context';
import { useUIPreferences } from '@/theme/ui-preferences';
import { useMotion } from './use-motion';

function WaterLight({ clock, index }: { clock: SharedValue<number>; index: number }) {
  const { theme } = usePowerTheme();
  const { width } = useWindowDimensions();
  const id = `water-${useId().replace(/:/g, '')}`;
  const size = Math.max(600, Math.min(width * 1.8, 1600));
  const motion = useAnimatedStyle(() => ({
    opacity: .65 + clock.value * .25,
    transform: [
      { translateX: clock.value * (index ? -36 : 42) },
      { translateY: clock.value * (index ? 24 : -18) },
      { rotate: `${clock.value * (index ? -5 : 7)}deg` },
      { scale: 1 + clock.value * .04 },
    ],
  }));
  return <Animated.View style={[{ position: 'absolute', width: size, height: size * .7, top: -size * .24 + index * 140, left: (width - size) / 2 }, motion]}>
    <Svg width="100%" height="100%" viewBox="0 0 1000 700" aria-hidden accessible={Platform.OS === 'web' ? undefined : false}>
      <Defs><RadialGradient id={id} cx="50%" cy="35%" rx="55%" ry="60%">
        <Stop offset="0" stopColor={theme.accent} stopOpacity={index ? '.08' : '.22'} />
        <Stop offset=".5" stopColor={theme.accent} stopOpacity={index ? '.025' : '.065'} />
        <Stop offset="1" stopColor={theme.accent} stopOpacity="0" />
      </RadialGradient></Defs>
      <Rect width="1000" height="700" fill={`url(#${id})`} />
      {[0, 1, 2, 3, 4].map(ring => <Ellipse key={ring} cx="520" cy={-20 - ring * 13} rx={220 + ring * 78} ry={200 + ring * 45}
        fill="none" stroke={theme.accent} strokeWidth={ring === 1 ? 1.5 : .7} strokeOpacity={.11 - ring * .015} />)}
      <Path d="M-100 285 C150 165 320 450 570 310 S960 170 1100 290" fill="none" stroke={theme.accent} strokeWidth="1.2" strokeOpacity=".09" />
      <Path d="M-100 290 C160 185 335 460 580 320 S970 195 1100 310" fill="none" stroke={theme.accent} strokeWidth="8" strokeOpacity=".018" />
    </Svg>
  </Animated.View>;
}
export function AmbientField({ active = true }: { active?: boolean }) {
  const { theme } = usePowerTheme();
  const { preferences } = useUIPreferences();
  const { reduced } = useMotion();
  const clock = useSharedValue(0);
  const current = useSharedValue(0);
  useEffect(() => {
    if (active && !reduced && preferences.fluidBackground) {
      clock.value = withRepeat(withTiming(1, { duration: 14000, easing: Easing.inOut(Easing.sin) }), -1, true);
      current.value = withRepeat(withTiming(1, { duration: 21000, easing: Easing.inOut(Easing.sin) }), -1, true);
    } else { cancelAnimation(clock); cancelAnimation(current); }
    return () => { cancelAnimation(clock); cancelAnimation(current); };
  }, [active, reduced, preferences.fluidBackground, clock, current]);
  return <View pointerEvents="none" style={[StyleSheet.absoluteFill, { overflow: 'hidden', backgroundColor: theme.background }]}>
    {preferences.fluidBackground ? <><WaterLight index={0} clock={clock} /><WaterLight index={1} clock={current} /><WaterLight index={2} clock={clock} /></> : null}
  </View>;
}
