import { tokens as designTokens } from '@/theme/tokens';
import { PropsWithChildren, useEffect, useRef, useState } from 'react';
import { Animated, Easing, Platform, StyleProp, ViewStyle } from 'react-native';
import { useReducedMotionPreference } from './use-reduced-motion';

export function Presence({ visible, children, style }: PropsWithChildren<{ visible: boolean; style?: StyleProp<ViewStyle> }>) {
  const [present, setPresent] = useState(visible);
  const progress = useRef(new Animated.Value(visible ? 1 : 0)).current;
  const reduced = useReducedMotionPreference();
  const last = useRef(children);
  if (visible) last.current = children;
  useEffect(() => {
    if (visible) setPresent(true);
    const animation = Animated.timing(progress, { toValue: visible ? 1 : 0, duration: reduced ? designTokens.motion.duration.off : visible ? designTokens.motion.duration.fast : designTokens.motion.duration.fast, easing: Easing.out(Easing.cubic), useNativeDriver: Platform.OS !== 'web' });
    animation.start(({ finished }) => { if (finished && !visible) setPresent(false); });
    return () => animation.stop();
  }, [visible, progress, reduced]);
  if (!present) return null;
  return <Animated.View pointerEvents={visible ? 'auto' : 'none'} accessibilityElementsHidden={!visible}
    style={[style, { opacity: progress, transform: [{ translateY: reduced ? 0 : progress.interpolate({ inputRange: [0, 1], outputRange: [8, 0] }) }] }]}>
    {last.current}
  </Animated.View>;
}
