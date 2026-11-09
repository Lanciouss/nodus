import { useCallback, useEffect, useRef, useState } from 'react';
import { useFocusEffect } from 'expo-router';
import { Platform } from 'react-native';
import { useOwnerAccount } from './owner-context';
import { useDeviceConfiguration } from './configuration-context';
import { agentHubEnabled } from './agent-hub';
import { aiDeviceEligible, AiRequestError, parseConnections, parseReviewResult, parseReviews, requestAi, selectedConnection,
  type AiRoute, type Connections, type Reviews, type ReviewCreate, type ConsentChange } from './ai-control';

type State = { scope: string; connections: Connections | null; reviews: Reviews | null; loading: boolean; busy: boolean; denied: boolean; error: string; notice: string };
export function useAiControl(deviceId: string) {
  const owner = useOwnerAccount(), { config } = useDeviceConfiguration();
  const device = owner.document?.workspace.configuration.devices.find(d => d.id === deviceId);
  const eligible = aiDeviceEligible(owner.session, config, device);
  const revision = owner.document?.workspace.revision ?? 0;
  const scope = JSON.stringify([owner.session?.baseUrl, owner.session?.controllerId, owner.session?.tokenId, deviceId, device?.revision, revision]);
  const current = useRef(scope); current.current = scope;
  const [focused, setFocused] = useState(false), [tick, setTick] = useState(0);
  const active = useRef(false), denied = useRef(''), writes = useRef(false), mutation = useRef<AbortController | null>(null);
  const readEpoch = useRef(0), readAbort = useRef<AbortController | null>(null);
  useFocusEffect(useCallback(() => { active.current = true; setFocused(true); return () => { active.current = false; mutation.current?.abort(); setFocused(false); }; }, []));
  const [state, setState] = useState<State>({ scope: '', connections: null, reviews: null, loading: true, busy: false, denied: false, error: '', notice: '' });
  const refresh = useCallback(() => setTick(n => n + 1), []);
  useEffect(() => {
    if (!agentHubEnabled || !focused || !eligible || !owner.session || Platform.OS !== 'web') return;
    const session = owner.session;
    let live = true, epoch = 0, timer: ReturnType<typeof setTimeout> | undefined, request: AbortController | undefined;
    const visible = () => document.visibilityState !== 'hidden';
    const load = async () => {
      if (!visible() || writes.current || denied.current === scope || request) return;
      const attempt = ++epoch;
      const readAttempt = ++readEpoch.current;
      request = new AbortController(); const controller = request, timeout = setTimeout(() => controller.abort(), 10000);
      readAbort.current = controller;
      setState(old => old.scope === scope ? { ...old, loading: true } : { scope, connections: null, reviews: null, loading: true, busy: false, denied: false, error: '', notice: '' });
      try {
        const [connections, reviews] = await Promise.all([
          requestAi(session, '/v1/ai-connections', controller.signal, value => parseConnections(value, session.controllerId)),
          requestAi(session, '/v1/ai-review-queue', controller.signal, value => parseReviews(value, session.controllerId)),
        ]);
        if (!live || epoch !== attempt || readAttempt !== readEpoch.current || current.current !== scope || denied.current === scope || controller.signal.aborted) return;
        setState(old => ({ ...old, scope, connections, reviews, loading: false, denied: false, error: '' }));
      } catch (cause) {
        if (!live || epoch !== attempt || readAttempt !== readEpoch.current || current.current !== scope) return;
        const auth = cause instanceof AiRequestError && [401, 403].includes(cause.status);
        if (auth) denied.current = scope;
        // Failed refreshes clear private projections; stale prompts must not linger.
        setState(old => ({ ...old, scope, connections: null, reviews: null, loading: false, denied: auth, error: message(cause) }));
      } finally {
        clearTimeout(timeout); if (request === controller) request = undefined;
        if (readAbort.current === controller) readAbort.current = null;
        if (live && epoch === attempt && readAttempt === readEpoch.current && current.current === scope && denied.current !== scope && visible()) timer = setTimeout(() => { void load(); }, 15000);
      }
    };
    const visibility = () => { clearTimeout(timer); epoch++; request?.abort(); request = undefined; if (visible()) void load(); else mutation.current?.abort(); };
    document.addEventListener('visibilitychange', visibility); void load();
    return () => { live = false; clearTimeout(timer); request?.abort(); mutation.current?.abort(); document.removeEventListener('visibilitychange', visibility); };
  }, [scope, focused, eligible, owner.session, tick]);

  async function mutate<T>(route: AiRoute, body: object, parse: (v: unknown) => T, notice: string): Promise<boolean> {
    if (!agentHubEnabled || !eligible || !owner.session || current.current !== scope || !active.current || denied.current === scope || writes.current) return false;
    writes.current = true;
    readEpoch.current++; readAbort.current?.abort();
    const controller = new AbortController(); mutation.current = controller;
    const timeout = setTimeout(() => controller.abort(), 10000);
    setState(old => ({ ...old, loading: false, busy: true, error: '', notice: '' }));
    try {
      await requestAi(owner.session, route, controller.signal, parse, body);
      if (current.current !== scope || !active.current || controller.signal.aborted) return false;
      setState(old => ({ ...old, notice })); refresh(); return true;
    } catch (cause) {
      if (current.current !== scope || !active.current) return false;
      const auth = cause instanceof AiRequestError && [401, 403].includes(cause.status);
      if (auth) denied.current = scope;
      const conflict = cause instanceof AiRequestError && cause.status === 409;
      setState(old => ({ ...old, connections: null, reviews: null, denied: auth, error: conflict ? '' : message(cause), notice: conflict ? message(cause) : '' }));
      // Refresh the observation after a conflict, never repeat the mutation.
      if (conflict) refresh();
      return false;
    } finally {
      clearTimeout(timeout); if (mutation.current === controller) mutation.current = null;
      writes.current = false;
      if (current.current === scope && active.current) setState(old => ({ ...old, busy: false }));
    }
  }
  const fresh = state.scope === scope && focused && eligible;
  return { device, workspaceRevision: revision, eligible, signedIn: !!owner.session, ready: owner.ready,
    loading: !owner.ready || eligible && (!fresh || state.loading), busy: fresh && state.busy, denied: fresh && state.denied,
    connections: fresh && !state.denied ? state.connections : null, reviews: fresh && !state.denied ? state.reviews : null,
    error: fresh ? state.error : '', notice: fresh ? state.notice : '', refresh,
    check: (id: string) => fresh && selectedConnection(state.connections, deviceId, id) ? mutate(`/v1/ai-connections/${id}/check`, {}, v => parseConnections(v, owner.session!.controllerId), 'Connection checked. Recording remains inactive.') : Promise.resolve(false),
    consent: (id: string, body: ConsentChange) => fresh && selectedConnection(state.connections, deviceId, id)?.installationId === body.installationId ? mutate(`/v1/ai-connections/${id}/consent`, body, v => parseConnections(v, owner.session!.controllerId), body.messages ? 'Future permission saved. Recording has not started.' : 'Recording permission is off.') : Promise.resolve(false),
    create: (body: ReviewCreate) => body.deviceId === deviceId && body.deviceRevision === device?.revision && body.workspaceRevision === revision
      ? mutate('/v1/ai-review-queue', body, v => parseReviewResult(v, owner.session!.controllerId), 'Review saved on the controller. Nothing will be sent automatically.') : Promise.resolve(false),
    transition: (id: string, action: 'cancel' | 'acknowledge') => fresh && state.reviews?.records.some(r => r.id === id && r.deviceId === deviceId)
      ? mutate(`/v1/ai-review-queue/${id}/${action}`, {}, v => parseReviewResult(v, owner.session!.controllerId), action === 'cancel' ? 'Review canceled. No agent session was changed.' : 'Marked reviewed. No prompt was sent.') : Promise.resolve(false),
  };
}
function message(cause: unknown) { return cause instanceof AiRequestError ? cause.message : 'The controller did not answer or returned unreadable data. Your draft is kept. Check the connection and retry.'; }
export type AiControl = ReturnType<typeof useAiControl>;
