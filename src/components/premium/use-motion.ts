import { useReducedMotionPreference } from '@/components/power/use-reduced-motion';
import { tokens } from '@/theme/tokens';

export function useMotion() {
  const reduced = useReducedMotionPreference();
  return { reduced, duration: (value: number) => reduced ? tokens.motion.duration.off : value, spring: tokens.motion.spring };
}
