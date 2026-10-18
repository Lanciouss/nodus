import { Text } from '@/components/premium/text';
import * as Haptics from 'expo-haptics';
import { PropsWithChildren, useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useFocusEffect } from 'expo-router';
import { LayoutChangeEvent, Pressable, StyleProp, StyleSheet, View, ViewStyle,  } from 'react-native';
import Animated, {
  cancelAnimation,
  Easing,
  useAnimatedStyle,
  useSharedValue,
  withRepeat,
  withTiming,
  withSequence,
} from 'react-native-reanimated';

import { usePowerTheme } from '@/theme/theme-context';
import { useReducedMotionPreference } from '@/components/power/use-reduced-motion';
import { typography } from '@/theme/typography';
import { material } from '@/components/workspace/material';
import { tokens as t } from '@/theme/tokens';
import { haptics } from '@/components/premium/haptics';
import { SuccessRing } from '@/components/premium/success-rings';
import { keyboardFocusVisible } from './focus-visible';



export type KineticState =
  | 'idle'
  | 'pressed'
  | 'pending'
  | 'cancelling'
  | 'unconfirmed'
  | 'success'
  | 'failure';

type KineticButtonProps = PropsWithChildren<{
  label?: string;
  accessibilityLabel?: string;
  state?: KineticState;
  tone?: 'accent' | 'warning' | 'danger' | 'neutral';
  onPress?: () => void;
  disabled?: boolean;
  style?: StyleProp<ViewStyle>;
  compact?: boolean;
  orbital?: boolean;
}>;

export function KineticButton({
  children,
  label,
  accessibilityLabel,
  state = 'idle',
  tone = 'accent',
  onPress,
  disabled,
  style,
  compact,
  orbital,
}: KineticButtonProps) {
  const { theme } = usePowerTheme();
  const reduced = useReducedMotionPreference();
  const [focused, setFocused] = useState(false);
  const [size, setSize] = useState({ width: 1, height: 1 });
  const orbit = useSharedValue(0);
  const press = useSharedValue(1);
  const flash = useSharedValue(state === 'success' ? 1 : 0);
  const shake = useSharedValue(0);
  const successProgress = useSharedValue(1);
  const feedbackState = useRef(state);
  useEffect(() => {
    if (feedbackState.current === state) return;
    feedbackState.current = state;
    if (state === 'success') {
      haptics.success();
      if (!reduced) { successProgress.value = 0; successProgress.value = withTiming(1, { duration: t.motion.duration.ripple + t.motion.duration.base }); }
    }
    if (state === 'failure') {
      haptics.failure();
      if (!reduced) shake.value = withSequence(...[1, -1, 1, -1, 0].map(direction => withTiming(direction * t.space.xs, { duration: t.motion.duration.base / 5 })));
    }
  }, [state, reduced, shake, successProgress]);

  const color =
    tone === 'warning'
      ? theme.warning
      : tone === 'danger'
        ? t.color.destructive
        : tone === 'neutral'
          ? theme.textSecondary
          : theme.accent;


  useFocusEffect(useCallback(() => {
    if (reduced || (state !== 'pending' && state !== 'cancelling' && state !== 'unconfirmed')) {
      orbit.set(0);
      return;
    }
    orbit.set(0);
    orbit.set(withRepeat(
      withTiming(1, {
        duration: state === 'unconfirmed' ? t.motion.duration.ambient : t.motion.duration.pending,
        easing: Easing.linear,
      }),
      -1,
      false,
    ));
    return () => cancelAnimation(orbit);
  }, [orbit, reduced, state]));

  useEffect(() => {
    if (reduced) { flash.value = 0; return; }
    if (state === 'success') {
      flash.value = 0;
      flash.value = withTiming(1, { duration: t.motion.duration.fast }, () => {
        flash.value = withTiming(0, { duration: t.motion.duration.slow });
      });
    }
  }, [flash, state, reduced]);

  const tracerStyle = useAnimatedStyle(() => {
    if (orbital) {
      const angle = orbit.value * Math.PI * 2;
      return { transform: [{ translateX: size.width / 2 + Math.cos(angle) * (size.width / 2 - 3) - 3 }, { translateY: size.height / 2 + Math.sin(angle) * (size.height / 2 - 3) - 3 }] };
    }
    const distance = (state === 'cancelling' ? 1 - orbit.value : orbit.value) * 2 * (size.width + size.height - 12);
    const w = Math.max(1, size.width - 6), h = Math.max(1, size.height - 6);
    const x = distance < w ? distance : distance < w + h ? w : distance < 2 * w + h ? 2 * w + h - distance : 0;
    const y = distance < w ? 0 : distance < w + h ? distance - w : distance < 2 * w + h ? h : 2 * (w + h) - distance;
    return { transform: [{ translateX: x }, { translateY: y }] };
  });

  const containerAnimatedStyle = useAnimatedStyle(() => ({
    transform: [{ scale: press.value }, { translateX: reduced ? 0 : shake.value }],
  }));

  const flashStyle = useAnimatedStyle(() => ({
    opacity: flash.value,
  }));

  const onLayout = (event: LayoutChangeEvent) => {
    const { width, height } = event.nativeEvent.layout;
    setSize({ width, height });
  };

  const content = useMemo(() => {
    if (children) return children;
    return <Text style={[styles.label, { color }]}>{label}</Text>;
  }, [children, color, label]);

  return (
    <Animated.View style={[containerAnimatedStyle, style]}>
      <Pressable
        accessibilityRole="button"
        accessibilityLabel={accessibilityLabel ?? label}
        accessibilityState={{ disabled: !!disabled, busy: state === 'pending' || state === 'cancelling' }}
        onFocus={() => setFocused(keyboardFocusVisible())} onBlur={() => setFocused(false)}
        disabled={disabled || state === 'pending' || state === 'cancelling'}
        onLayout={onLayout}
        onPress={() => {
          void Haptics.selectionAsync().catch(() => {});
          onPress?.();
        }}
        onPressIn={() => {
          press.set(reduced ? 1 : .985);
        }}
        onPressOut={() => {
          press.set(reduced ? 1 : withTiming(1, { duration: 140, easing: Easing.out(Easing.cubic) }));
        }}
        style={[
          styles.pressable,
          compact && styles.compact,
          orbital && { ...material(theme), borderRadius: t.radius.sheet, minHeight: 56, minWidth: 56 },
          {
            backgroundColor: orbital ? theme.surface : tone === 'neutral' ? theme.surfaceHigh : `${color}0D`,
            borderColor: focused ? theme.text : state === 'success' || reduced && state !== 'idle' ? `${color}24` : theme.border,
            opacity: disabled ? 0.55 : 1,
          },
        ]}
      >
        <Animated.View
          pointerEvents="none"
          style={[
            styles.successFlash,
            { borderColor: color, shadowColor: color },
            orbital && { borderRadius: t.radius.sheet },
            flashStyle,
          ]}
        />
        {(state === 'pending' || state === 'cancelling' || state === 'unconfirmed') && !reduced ? (
          <Animated.View pointerEvents="none" style={[{ position: 'absolute', top: 0, left: 0, width: 6, height: 6, borderRadius: t.radius.pill, backgroundColor: color }, tracerStyle]} />
        ) : null}
        <View style={styles.content}>{content}</View>
      </Pressable>
      {orbital && !reduced ? [0, 1, 2].map(index => <SuccessRing key={index} index={index} progress={successProgress} color={theme.accent} />) : null}
    </Animated.View>
  );
}

const styles = StyleSheet.create({
  pressable: {
    cursor: 'pointer',
    minHeight: 48,
    borderWidth: t.size.controlBorder,
    borderRadius: t.radius.chip,
    justifyContent: 'center',
    overflow: 'hidden',
  },
  compact: {
    minHeight: 44,
  },
  content: {
    zIndex: 2,
    paddingHorizontal: t.space.md,
    paddingVertical: t.space.sm,
    alignItems: 'center',
    justifyContent: 'center',
  },
  label: {
    fontFamily: typography.emphasis,
    fontSize: t.type.body.fontSize,
    lineHeight: t.type.body.lineHeight,
    fontWeight: '600',
    textAlign: 'center',
    flexShrink: 1,
  },
  successFlash: {
    position: 'absolute',
    top: 1,
    right: 1,
    bottom: 1,
    left: 1,
    borderWidth: 1.5,
    borderRadius: t.radius.chip,
    shadowOpacity: t.shadowValues.n0_8,
    shadowRadius: t.shadowValues.n14,
  },
});
