import { memo } from 'react';
import { Path } from 'react-native-svg';
import Animated, { useAnimatedProps, type SharedValue } from 'react-native-reanimated';
import { tokens as t } from '@/theme/tokens';

const MovingPath = Animated.createAnimatedComponent(Path);
export function curve(start: { x: number; y: number }, end: { x: number; y: number }) {
  const middle = (start.y + end.y) / 2;
  return `M${start.x},${start.y} C${start.x},${middle} ${end.x},${middle} ${end.x},${end.y}`;
}
export const ConnectionLine = memo(function ConnectionLine({ start, end, color, reachable, reduced, flow }: {
  start: { x: number; y: number }; end: { x: number; y: number }; color: string; reachable: boolean; reduced: boolean; flow: SharedValue<number>;
}) {
  const length = Math.hypot(end.x - start.x, end.y - start.y) * 1.15;
  const pulse = useAnimatedProps(() => ({ strokeDashoffset: -flow.value * (length + t.space.xxl), opacity: Math.sin(flow.value * Math.PI) * .8 }));
  const d = curve(start, end);
  return <>
    {reachable ? <Path d={d} fill="none" stroke={color} strokeWidth={t.space.xs} opacity={.1} /> : null}
    <Path d={d} fill="none" stroke={reachable ? color : t.color.unavailable} strokeWidth={reachable ? 1.5 : t.size.rim} strokeLinecap="round" strokeDasharray={reachable ? undefined : '2 6'} opacity={reachable ? .7 : .45} />
    {reachable && !reduced ? <MovingPath animatedProps={pulse} d={d} fill="none" stroke={color} strokeWidth={t.space.xxs} strokeLinecap="round" strokeDasharray={`${t.space.xxl} ${length}`} /> : null}
  </>;
});
