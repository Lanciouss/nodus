import { tokens as designTokens } from '@/theme/tokens';
import { PropsWithChildren, useEffect } from 'react';
import { Platform, StyleProp, StyleSheet, View, ViewStyle } from 'react-native';
import { LinearGradient } from 'expo-linear-gradient';
import Animated, {
  cancelAnimation,
  useAnimatedStyle,
  useSharedValue,
  withRepeat,
  withSequence,
  withTiming,
} from 'react-native-reanimated';

import { usePowerTheme } from '@/theme/theme-context';
import { useReducedMotionPreference } from '@/components/power/use-reduced-motion';
import { useUIPreferences } from '@/theme/ui-preferences';

type AmbientFluidProps = PropsWithChildren<{
  style?: StyleProp<ViewStyle>;
  intensity?: number;
  active?: boolean;
}>;

function FluidBlob({
  colorA,
  colorB,
  size,
  startX,
  startY,
  driftX,
  driftY,
  duration,
  opacity,
  active,
}: {
  colorA: string;
  colorB: string;
  size: number;
  startX: number;
  startY: number;
  driftX: number;
  driftY: number;
  duration: number;
  opacity: number;
  active: boolean;
}) {
  const reduced = useReducedMotionPreference();
  const progress = useSharedValue(0);

  useEffect(() => {
    if (reduced || !active) {
      progress.value = 0;
      return;
    }
    progress.value = withRepeat(
      withSequence(
        withTiming(1, { duration }),
        withTiming(0, { duration: Math.round(duration * 0.92) }),
      ),
      -1,
      false,
    );
    return () => cancelAnimation(progress);
  }, [duration, progress, reduced, active]);

  const style = useAnimatedStyle(() => ({
    transform: [
      { translateX: startX + driftX * progress.value },
      { translateY: startY + driftY * progress.value },
      { scale: 1 + progress.value * 0.08 },
    ],
  }));

  return (
    <Animated.View
      pointerEvents="none"
      style={[
        styles.blob,
        { width: size, height: size, borderRadius: size / 2, opacity, ...(Platform.OS === 'web' ? { filter: 'blur(18px)' } : {}) },
        style,
      ]}
    >
      <LinearGradient
        colors={[colorA, colorB, designTokens.paint.ctransparent]}
        start={{ x: 0.15, y: 0.15 }}
        end={{ x: 0.85, y: 0.9 }}
        style={StyleSheet.absoluteFill}
      />
    </Animated.View>
  );
}

export function AmbientFluid({ children, style, intensity = 1, active = true }: AmbientFluidProps) {
  const { theme } = usePowerTheme();
  const { preferences } = useUIPreferences();

  return (
    <View style={[styles.container, style]}>
      <View pointerEvents="none" style={[StyleSheet.absoluteFill, { opacity: preferences.fluidBackground ? 1 : 0 }]}>
        <FluidBlob active={active && preferences.fluidBackground}
          colorA={theme.fluidA}
          colorB={theme.fluidB}
          size={180}
          startX={-65}
          startY={-70}
          driftX={32}
          driftY={18}
          duration={designTokens.motion.duration.ambientNear}
          opacity={0.11 * intensity}
        />
        <FluidBlob active={active && preferences.fluidBackground}
          colorA={theme.fluidB}
          colorB={theme.fluidC}
          size={210}
          startX={170}
          startY={20}
          driftX={-42}
          driftY={22}
          duration={designTokens.motion.duration.ambientMid}
          opacity={0.085 * intensity}
        />
        <FluidBlob active={active && preferences.fluidBackground}
          colorA={theme.fluidC}
          colorB={theme.fluidA}
          size={150}
          startX={55}
          startY={100}
          driftX={18}
          driftY={-28}
          duration={designTokens.motion.duration.ambientFar}
          opacity={0.06 * intensity}
        />
      </View>
      {children}
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    overflow: 'hidden',
  },
  blob: {
    position: 'absolute',
    overflow: 'hidden',
  },
});
