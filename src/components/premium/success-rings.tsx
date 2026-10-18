import { StyleSheet } from 'react-native';
import Animated, { useAnimatedStyle, type SharedValue } from 'react-native-reanimated';
import { tokens as t } from '@/theme/tokens';

export function SuccessRing({ progress, index, color }: { progress: SharedValue<number>; index: number; color: string }) {
  const motion = useAnimatedStyle(() => {
    const phase = Math.max(0, Math.min(1, (progress.value * (t.motion.duration.ripple + t.motion.duration.base) - index * t.motion.duration.base / 2) / t.motion.duration.ripple));
    return { opacity: (1 - phase) * .3, transform: [{ scale: 1 + phase * .8 }] };
  });
  return <Animated.View pointerEvents="none" style={[StyleSheet.absoluteFill, { borderRadius: t.radius.pill, borderWidth: t.size.rim, borderColor: color }, motion]} />;
}
