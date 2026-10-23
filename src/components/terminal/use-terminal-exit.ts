import { useCallback, useEffect, useLayoutEffect, useRef, useState } from 'react';
import { useFocusEffect, useNavigation } from 'expo-router';
import { Platform } from 'react-native';
import { registerNavigationGuard } from '@/components/power/navigation-guard';

export function useTerminalExit(live: boolean) {
  const navigation = useNavigation();
  const hasLive = useRef(live);
  useLayoutEffect(() => { hasLive.current = live; }, [live]);
  const approved = useRef(false);
  const pending = useRef<(() => void) | null>(null);
  const [confirming, setConfirming] = useState(false);
  useFocusEffect(useCallback(() => {
    approved.current = false;
    const request = (proceed: () => void) => {
      if (!hasLive.current || approved.current) { proceed(); return; }
      if (!pending.current) { pending.current = proceed; setConfirming(true); }
    };
    const unregister = registerNavigationGuard(request);
    const unsubscribe = navigation.addListener('beforeRemove', event => {
      if (!hasLive.current || approved.current) return;
      event.preventDefault();
      request(() => navigation.dispatch(event.data.action));
    });
    return () => { unregister(); unsubscribe(); pending.current = null; setConfirming(false); };
  }, [navigation]));
  useEffect(() => {
    if (Platform.OS !== 'web' || !live) return;
    const warn = (event: BeforeUnloadEvent) => { if (!approved.current) { event.preventDefault(); event.returnValue = ''; } };
    window.addEventListener('beforeunload', warn);
    return () => window.removeEventListener('beforeunload', warn);
  }, [live]);
  return {
    confirming,
    stay: () => { pending.current = null; setConfirming(false); },
    leave: () => {
      const proceed = pending.current;
      if (!proceed) return;
      pending.current = null; approved.current = true; setConfirming(false); proceed();
    },
  };
}
