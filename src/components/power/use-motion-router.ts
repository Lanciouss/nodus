import { useRouter as useExpoRouter } from 'expo-router';
import { useMemo } from 'react';
import { requestNavigation } from './navigation-guard';

export function useRouter() {
  const router = useExpoRouter();
  return useMemo(() => ({
    ...router,
    push: ((...args: Parameters<typeof router.push>) => requestNavigation(() => router.push(...args))) as typeof router.push,
    replace: ((...args: Parameters<typeof router.replace>) => requestNavigation(() => router.replace(...args))) as typeof router.replace,
    back: () => requestNavigation(() => router.back()),
  }), [router]);
}
export function transitionScene(change: () => void, _back = false) { change(); }
