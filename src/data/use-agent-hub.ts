import { useCallback, useEffect, useState } from 'react';
import { useFocusEffect } from 'expo-router';
import { AppState, Platform } from 'react-native';
import { useOwnerAccount } from './owner-context';
import { useDeviceConfiguration } from './configuration-context';
import { agentHubEnabled, hubOwnerMatchesDevice, HubRequestError, mergeHubEvents, parseHubEvents, parseHubOverview, requestHub, type HubEvents, type HubOverview } from './agent-hub';

export function useAgentHub(deviceId: string, enabled: boolean) {
  const { session, ready } = useOwnerAccount(), { config } = useDeviceConfiguration();
  const [focused, setFocused] = useState(false), [revision, setRevision] = useState(0);
  useFocusEffect(useCallback(() => { setFocused(true); return () => setFocused(false); }, []));
  const device = config?.devices.find(d => d.id === deviceId);
  const url = config?.connections.find(c => c.controllerId === deviceId)?.baseUrl;
  const eligible = hubOwnerMatchesDevice(session, device, url);
  const identity = `${deviceId}:${session?.tokenId ?? ''}:${url ?? ''}`;
  const [state, setState] = useState<{ identity: string; overview: HubOverview | null; activity: HubEvents | null; error: string; loading: boolean; denied: boolean }>({ identity: '', overview: null, activity: null, error: '', loading: true, denied: false });
  useEffect(() => {
    if (!agentHubEnabled || !enabled || !focused || !eligible || !session || Platform.OS !== 'web') return;
    let active = true, timer: ReturnType<typeof setTimeout> | undefined, abort: AbortController | undefined;
    let activity: HubEvents | null = null, failures = 0, denied = false, epoch = 0;
    const visible = () => document.visibilityState !== 'hidden' && AppState.currentState === 'active';
    const poll = async () => {
      if (!active || denied || !visible() || abort) return;
      const attempt = ++epoch, controller = new AbortController(); abort = controller;
      const timeout = setTimeout(() => controller.abort(), 10000);
      try {
        const overview = await requestHub(session, '', controller.signal, parseHubOverview);
        let events = await requestHub(session, '/events', controller.signal, parseHubEvents, activity);
        if (events.generation !== overview.generation) {
          // Keep only one generation; the two HTTP snapshots need not be atomic.
          activity = null;
          events = await requestHub(session, '/events', controller.signal, parseHubEvents);
          if (events.generation !== overview.generation) throw new Error('The Agent host reconnected. Refreshing its latest observation…');
        }
        if (!active || epoch !== attempt) return;
        activity = mergeHubEvents(activity, events); failures = 0;
        setState({ identity, overview, activity, error: '', loading: false, denied: false });
      } catch (cause) {
        if (!active || epoch !== attempt) return;
        denied = cause instanceof HubRequestError && [401, 403].includes(cause.status); failures++;
        const error = cause instanceof Error && cause.name !== 'AbortError' ? cause.message : 'The controller did not answer. Check its connection and retry.';
        setState(old => ({ identity, overview: !denied && old.identity === identity ? old.overview : null, activity: !denied && old.identity === identity ? old.activity : null, error, loading: false, denied }));
      } finally {
        clearTimeout(timeout); if (abort === controller) abort = undefined;
        if (active && epoch === attempt && !denied && visible()) timer = setTimeout(() => { void poll(); }, Math.min(30000, 5000 * 2 ** Math.min(failures, 3)));
      }
    };
    const visibility = () => { clearTimeout(timer); epoch++; abort?.abort(); abort = undefined; if (visible()) void poll(); };
    document.addEventListener('visibilitychange', visibility);
    const listener = AppState.addEventListener('change', visibility);
    void poll();
    return () => { active = false; epoch++; clearTimeout(timer); abort?.abort(); document.removeEventListener('visibilitychange', visibility); listener.remove(); };
  }, [identity, enabled, eligible, focused, session, revision]);
  const active = agentHubEnabled && enabled && focused && eligible;
  const current = active && state.identity === identity;
  return { overview: current ? state.overview : null, activity: current ? state.activity : null, loading: !ready || active && (!current || state.loading),
    error: current ? state.error : '', denied: current && state.denied, signedIn: !!session, eligible, controller: !!device?.controller,
    refresh: () => setRevision(r => r + 1) };
}
