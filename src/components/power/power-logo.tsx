import { forwardRef } from 'react';
import { Animated, Platform, StyleSheet, View } from 'react-native';
import Svg, { Path, PathProps } from 'react-native-svg';

import { usePowerTheme } from '@/theme/theme-context';

// Animated adds this native layout hint; it is not a valid SVG DOM attribute.
const RingPath = forwardRef<Path, PathProps & { collapsable?: boolean }>(
  function RingPath({ collapsable: _collapsable, ...props }, ref) {
    return <Path ref={ref} {...props} />;
  },
);
const AnimatedPath = Animated.createAnimatedComponent(RingPath);
const ringLength = 341;

/** Original plug-and-ring mark. Without a progress value it renders statically. */
export function PowerLogo({
  size = 128,
  progress,
  reducedMotion = false,
}: {
  size?: number;
  progress?: Animated.Value;
  reducedMotion?: boolean;
}) {
  const { theme } = usePowerTheme();
  const animated = progress && !reducedMotion;
  const ringOffset = animated
    ? progress.interpolate({ inputRange: [0, 0.06, 0.56, 1], outputRange: [ringLength, ringLength, 0, 0], extrapolate: 'clamp' })
    : 0;
  const plugOpacity = animated
    ? progress.interpolate({ inputRange: [0, 0.25, 0.48, 1], outputRange: [0, 0, 1, 1], extrapolate: 'clamp' })
    : 1;
  const plugPosition = animated
    ? progress.interpolate({ inputRange: [0, 0.25, 0.58, 1], outputRange: [8, 8, 0, 0], extrapolate: 'clamp' })
    : 0;

  return (
    <View style={{ width: size, height: size }} accessible={false}>
      <Svg width={size} height={size} viewBox="0 0 160 160" aria-hidden accessible={Platform.OS === 'web' ? undefined : false}>
        <AnimatedPath
          d="M 53 137 A 63 63 0 1 1 107 137"
          fill="none"
          stroke={theme.accent}
          strokeWidth={10}
          strokeLinecap="round"
          strokeDasharray={`${ringLength} ${ringLength}`}
          strokeDashoffset={ringOffset}
          opacity={animated ? progress.interpolate({ inputRange: [0, 0.06, 0.1, 1], outputRange: [0, 0, 1, 1] }) : 1}
        />
      </Svg>
      <Animated.View style={[StyleSheet.absoluteFill, { opacity: plugOpacity, transform: [{ translateY: plugPosition }] }]}>
        <Svg width={size} height={size} viewBox="0 0 160 160" aria-hidden accessible={Platform.OS === 'web' ? undefined : false}>
          <Path d="M 65 47 V 60 M 95 47 V 60" stroke={theme.accent} strokeWidth={10} strokeLinecap="round" />
          <Path d="M 55 68 H 105 V 85 C 105 102 96 109 80 109 C 64 109 55 102 55 85 Z" fill={theme.accent} />
          <Path d="M 80 105 V 115 C 80 136 91 144 107 137" fill="none" stroke={theme.accent} strokeWidth={10} strokeLinecap="round" />
        </Svg>
      </Animated.View>
    </View>
  );
}
