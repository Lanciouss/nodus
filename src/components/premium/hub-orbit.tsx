import { memo } from 'react';
import { Circle, G } from 'react-native-svg';
import Animated, { useAnimatedProps, type SharedValue } from 'react-native-reanimated';
import { tokens as t } from '@/theme/tokens';

const Particle = Animated.createAnimatedComponent(Circle);
const RotatingRing = Animated.createAnimatedComponent(G);
function RingHighlight({ x, y, clock, color }: { x: number; y: number; clock: SharedValue<number>; color: string }) {
  const props = useAnimatedProps(() => ({ transform: `rotate(${clock.value * 1800} ${x} ${y})` }));
  return <RotatingRing animatedProps={props}>
    <Circle cx={x} cy={y} r={t.size.hubNode / 2 + 7} fill="none" stroke={color} strokeOpacity={.38} strokeWidth={t.size.rim}
      strokeDasharray="24 124" strokeLinecap="round" />
  </RotatingRing>;
}
function OrbitParticle({ x, y, radius, turns, clock, color }: { x: number; y: number; radius: number; turns: number; clock: SharedValue<number>; color: string }) {
  const props = useAnimatedProps(() => ({ cx: x + radius * Math.cos(clock.value * Math.PI * 2 * turns), cy: y + radius * Math.sin(clock.value * Math.PI * 2 * turns) }));
  return <Particle animatedProps={props} r={t.size.stroke} fill={color} opacity={.4} />;
}
export const HubOrbit = memo(function HubOrbit({ x, y, color, clock, reduced }: { x: number; y: number; color: string; clock: SharedValue<number>; reduced: boolean }) {
  return <>{[1.6, 2.4].map((scale, index) => {
    const radius = t.size.hubNode * scale / 2;
    return <Circle key={index} cx={x} cy={y} r={radius} stroke={color} strokeOpacity={.06} strokeWidth={t.size.rim} fill="none" />;
  })}{!reduced ? <><RingHighlight x={x} y={y} clock={clock} color={color} /><OrbitParticle x={x} y={y} radius={t.size.hubNode * .8} turns={2} clock={clock} color={color} /><OrbitParticle x={x} y={y} radius={t.size.hubNode * 1.2} turns={3} clock={clock} color={color} /></> : null}</>;
});
