import { AccessibilityInfo, AppState } from 'react-native';
import { useEffect, useState } from 'react';
import { useUIPreferences } from '@/theme/ui-preferences';

export function useReducedMotionPreference() {
  const { preferences } = useUIPreferences();
  const [reduced, setReduced] = useState(true);
  const [inactive, setInactive] = useState(false);

  useEffect(() => {
    let mounted = true;
    AccessibilityInfo.isReduceMotionEnabled().then((value) => {
      if (mounted) setReduced(value);
    }).catch(() => { if (mounted) setReduced(true); });

    const activity = AppState.addEventListener('change', state => setInactive(state !== 'active'));
    const subscription = AccessibilityInfo.addEventListener('reduceMotionChanged', setReduced);
    return () => {
      mounted = false;
      subscription.remove();
      activity.remove();
    };
  }, []);

  return preferences.reduceMotion || reduced || inactive;
}
