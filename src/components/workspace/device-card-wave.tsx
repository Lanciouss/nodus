import { useCallback, useEffect, useId, useState } from 'react';
import { Platform, StyleSheet, View } from 'react-native';
import { useFocusEffect } from 'expo-router';
import Svg, { Defs, LinearGradient, Path, Stop } from 'react-native-svg';
import Animated, { cancelAnimation, Easing, useAnimatedStyle, useSharedValue, withRepeat, withTiming } from 'react-native-reanimated';
import { usePowerTheme } from '@/theme/theme-context';
import { useUIPreferences } from '@/theme/ui-preferences';
import { useReducedMotionPreference } from '@/components/power/use-reduced-motion';
import { tokens as t } from '@/theme/tokens';

export function DeviceCardWave() {
  const { theme } = usePowerTheme();
  const { preferences } = useUIPreferences();
  const reduced = useReducedMotionPreference();
  const [active, setActive] = useState(true);
  const clock = useSharedValue(0);
  const id = `card-wave-${useId().replace(/:/g, '')}`;
  useFocusEffect(useCallback(() => { setActive(true); return () => setActive(false); }, []));
  useEffect(() => {
    if (active && !reduced && preferences.fluidBackground) {
      clock.set(withRepeat(withTiming(1, { duration: 9000, easing: Easing.inOut(Easing.sin) }), -1, true));
    } else { cancelAnimation(clock); clock.set(0); }
    return () => cancelAnimation(clock);
  }, [active, reduced, preferences.fluidBackground, clock]);
  const wave = useAnimatedStyle(() => ({
    opacity: .6 + clock.value * .2,
    transform: [{ translateX: -24 + clock.value * 48 }, { translateY: 6 - clock.value * 12 }, { rotate: `${-2 + clock.value * 4}deg` }],
  }));
  if (!preferences.fluidBackground) return null;
  return <View pointerEvents="none" style={[StyleSheet.absoluteFill, { borderRadius: t.radius.card, overflow: 'hidden' }]}>
    <Animated.View testID="device-card-wave" style={[{ position: 'absolute', left: -80, top: -50, width: '170%', height: 220 }, wave]}>
      <Svg width="100%" height="100%" viewBox="0 0 640 220" preserveAspectRatio="none" aria-hidden accessible={Platform.OS === 'web' ? undefined : false}>
        <Defs><LinearGradient id={id} x1="0" y1="0" x2="0.8" y2="1">
          <Stop offset="0" stopColor={theme.accentSecondary} stopOpacity=".3" />
          <Stop offset=".6" stopColor={theme.accentSecondary} stopOpacity=".08" />
          <Stop offset="1" stopColor={theme.accentSecondary} stopOpacity="0" />
        </LinearGradient></Defs>
        <Path d="M-30 80 C90 5 175 140 340 75 S520 20 670 90 L670 240 H-30Z" fill={`url(#${id})`} />
        <Path d="M-30 80 C90 5 175 140 340 75 S520 20 670 90" fill="none" stroke={theme.accentSecondary} strokeOpacity=".18" strokeWidth="1" />
        <Path d="M-30 110 C100 40 190 170 350 105 S520 55 670 120" fill="none" stroke={theme.accentSecondary} strokeOpacity=".08" strokeWidth="1" />
      </Svg>
    </Animated.View>
  </View>;
}
