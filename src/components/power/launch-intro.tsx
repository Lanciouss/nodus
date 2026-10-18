import { tokens as designTokens } from '@/theme/tokens';
import { PropsWithChildren, useEffect, useState } from 'react';
import { AccessibilityInfo, Animated, Easing, StyleSheet, View } from 'react-native';

import { PowerLogo } from '@/components/power/power-logo';
import { usePowerTheme } from '@/theme/theme-context';
import { useUIPreferences } from '@/theme/ui-preferences';

/** Mounted once by the root layout; route changes and tab focus never replay it. */
export function LaunchIntro({ children }: PropsWithChildren) {
  const { theme } = usePowerTheme();
  const [progress] = useState(() => new Animated.Value(0));
  const [arrival] = useState(() => new Animated.Value(0));
  const [complete, setComplete] = useState(false);
  const [systemReducedMotion, setReducedMotion] = useState<boolean | null>(null);
  const { preferences } = useUIPreferences();
  const reducedMotion = preferences.reduceMotion ? true : systemReducedMotion;

  useEffect(() => {
    let mounted = true;
    // If accessibility preferences cannot be read, use the quiet/static version.
    const fallback = setTimeout(() => {
      if (mounted) setReducedMotion((value) => value ?? true);
    }, 200);
    AccessibilityInfo.isReduceMotionEnabled()
      .then((value) => {
        if (mounted) setReducedMotion(value);
      })
      .catch(() => {
        if (mounted) setReducedMotion(true);
      });
    const subscription = AccessibilityInfo.addEventListener('reduceMotionChanged', setReducedMotion);
    return () => {
      mounted = false;
      clearTimeout(fallback);
      subscription?.remove();
    };
  }, []);

  useEffect(() => {
    if (complete || reducedMotion === null) return;
    progress.setValue(0);
    arrival.setValue(0);
    const animation = Animated.sequence([
      reducedMotion
        ? Animated.delay(120)
        : Animated.timing(progress, {
            toValue: 1,
            duration: designTokens.motion.duration.logoDraw,
            easing: Easing.linear,
            // SVG stroke drawing must also work in Safari through React Native Web.
            useNativeDriver: false,
            isInteraction: false,
          }),
      Animated.timing(arrival, {
        toValue: 1,
        duration: reducedMotion ? designTokens.motion.duration.fast : designTokens.motion.duration.logoArrival,
        easing: Easing.out(Easing.cubic),
        useNativeDriver: false,
        isInteraction: false,
      }),
    ]);
    animation.start(({ finished }) => {
      if (finished) setComplete(true);
    });
    return () => animation.stop();
  }, [arrival, complete, progress, reducedMotion]);

  const backdropOpacity = arrival.interpolate({ inputRange: [0, 1], outputRange: [1, 0] });
  const brandOpacity = arrival.interpolate({ inputRange: [0, 0.75, 1], outputRange: [1, 0, 0] });
  const brandLift = reducedMotion ? 0 : arrival.interpolate({ inputRange: [0, 1], outputRange: [0, -56] });
  const brandScale = reducedMotion ? 1 : arrival.interpolate({ inputRange: [0, 1], outputRange: [1, 0.86] });
  const contentLift = reducedMotion ? 0 : arrival.interpolate({ inputRange: [0, 1], outputRange: [36, 0] });
  const contentScale = reducedMotion ? 1 : arrival.interpolate({ inputRange: [0, 1], outputRange: [0.975, 1] });

  return (
    <View style={[styles.root, { backgroundColor: theme.background }]}>
      <Animated.View
        testID="launch-content"
        pointerEvents={complete ? 'auto' : 'none'}
        accessibilityElementsHidden={!complete}
        importantForAccessibility={complete ? 'auto' : 'no-hide-descendants'}
        style={[
          styles.content,
          !complete && { opacity: arrival, transform: [{ translateY: contentLift }, { scale: contentScale }] },
        ]}
      >
        {children}
      </Animated.View>
      {!complete ? (
        <View testID="launch-intro" accessibilityRole="image" accessibilityLabel="Nodus" style={styles.overlay}>
          <Animated.View style={[StyleSheet.absoluteFill, { backgroundColor: theme.background, opacity: backdropOpacity }]} />
          <Animated.View
            style={[
              styles.brand,
              {
                opacity: reducedMotion === null ? 0 : brandOpacity,
                transform: [{ translateY: brandLift }, { scale: brandScale }],
              },
            ]}
            accessibilityElementsHidden
          >
            <PowerLogo progress={progress} reducedMotion={reducedMotion !== false} />
          </Animated.View>
        </View>
      ) : null}
    </View>
  );
}

const styles = StyleSheet.create({
  root: {
    flex: 1,
    overflow: 'hidden',
  },
  content: {
    flex: 1,
  },
  overlay: {
    ...StyleSheet.absoluteFill,
    zIndex: 10,
    alignItems: 'center',
    justifyContent: 'center',
    padding: designTokens.space.xxl,
  },
  brand: {
    alignItems: 'center',
    gap: designTokens.space.xxl,
  },
});
