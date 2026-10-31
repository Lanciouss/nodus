import { useRouter as useExpoRouter } from 'expo-router';
import { useMemo } from 'react';
import { flushSync } from 'react-dom';
import './workspace-motion.css';
import { requestNavigation } from './navigation-guard';
import { runMorphNavigation } from './morphing-page-transition';

let active: ViewTransition | undefined;
let sequence = 0;
export function transitionScene(change: () => void, back = false) {
  const current = ++sequence;
  active?.skipTransition();
  document.documentElement.dataset.navDirection = back ? 'back' : 'forward';
  if (!document.startViewTransition || document.documentElement.dataset.reduceMotion === 'true' || window.matchMedia('(prefers-reduced-motion: reduce)').matches) { change(); return; }
  active = document.startViewTransition(() => { if (current === sequence) flushSync(change); });
  void active.finished.catch(() => {});
}
function navigatePage(change: () => void, back: boolean, destination?: string, reverseMorph = false) {
  requestNavigation(() => {
    ++sequence;
    active?.skipTransition();
    document.documentElement.dataset.navDirection = back ? 'back' : 'forward';
    document.documentElement.dataset.routeDirection = back ? 'back' : 'forward';
    runMorphNavigation(change, reverseMorph, destination);
  });
}
export function useRouter() {
  const router = useExpoRouter();
  return useMemo(() => {
    const navigate = (change: () => void, destination: Parameters<typeof router.push>[0]) => {
      const tabs = ['/', '/terminal', '/schedules', '/settings'];
      const target = typeof destination === 'string' ? destination.split('?')[0] : destination.pathname;
      const from = tabs.indexOf(window.location.pathname), to = tabs.indexOf(target);
      navigatePage(change, from >= 0 && to >= 0 && to < from, target);
    };
    return {
      ...router,
      push: ((...args: Parameters<typeof router.push>) => navigate(() => router.push(...args), args[0])) as typeof router.push,
      replace: ((...args: Parameters<typeof router.replace>) => {
        const destination = typeof args[0] === 'string' ? args[0].split('?')[0] : args[0].pathname;
        navigatePage(() => router.replace(...args), true, destination, true);
      }) as typeof router.replace,
      back: () => navigatePage(() => router.back(), true, undefined, true),
    };
  }, [router]);
}
