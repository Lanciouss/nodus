import { useLayoutEffect, useRef, useSyncExternalStore } from 'react';
import type { View } from 'react-native';
import { useUIPreferences } from '@/theme/ui-preferences';
import { tokens } from '@/theme/tokens';

type Options = { kind?: 'page' | 'panel'; animateOnActivation?: boolean };
const media = () => window.matchMedia('(prefers-reduced-motion: reduce)');
const motionSnapshot = () => media().matches || document.visibilityState === 'hidden';
function subscribeMotion(notify: () => void) {
  const query = media();
  query.addEventListener('change', notify);
  document.addEventListener('visibilitychange', notify);
  return () => { query.removeEventListener('change', notify); document.removeEventListener('visibilitychange', notify); };
}

export function animateContentEntry(node: HTMLElement | null, reduced: boolean, kind: 'page' | 'panel' = 'panel') {
  if (!node?.animate || reduced || document.documentElement.dataset.snapshotTransition === 'true' || document.documentElement.dataset.morphing === 'true') return;
  const direction = document.documentElement.dataset.routeDirection;
  const offset = direction === 'history' ? 0 : direction === 'back' ? -12 : 12;
  const animation = node.animate([
    { opacity: 0.3, transform: kind === 'page' ? `translateX(${offset}px)` : 'translateY(4px)' },
    { opacity: 1, transform: 'translate(0px, 0px)' },
  ], { duration: kind === 'page' ? tokens.motion.duration.base : tokens.motion.duration.fast, easing: 'cubic-bezier(.16,1,.3,1)' });
  void animation.finished.catch(() => {});
  return () => animation.cancel();
}

export function useContentEntry(key: string, active = true, { kind = 'panel', animateOnActivation = true }: Options = {}) {
  const ref = useRef<View>(null);
  const previous = useRef<{ key: string; active: boolean } | null>(null);
  const systemReduced = useSyncExternalStore(subscribeMotion, motionSnapshot, () => true);
  const { preferences } = useUIPreferences();
  const reduced = systemReduced || preferences.reduceMotion;
  useLayoutEffect(() => {
    const old = previous.current;
    previous.current = { key, active };
    if (!active || !(old?.active ? old.key !== key : animateOnActivation)) return;
    return animateContentEntry(ref.current as unknown as HTMLElement | null, reduced, kind);
  }, [key, active, kind, animateOnActivation, reduced]);
  return ref;
}
