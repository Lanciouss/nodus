import { createContext, useCallback, useContext, useEffect, useRef, useState, type PropsWithChildren } from 'react';
import { AppState, Platform } from 'react-native';
import type { Configuration } from '@/domain/devices';
import { readOwnerSession, writeOwnerSession } from './owner-credentials';
import type { OwnerSession } from './owner-session';
import { AccountRequestError, ownerRequest, parseWorkspace, readOwnerDocument, signInOwner, type OwnerDocument, type OwnerWorkspace, type Presentation } from './owner-api';

type OwnerAccountContextValue = {
  session: OwnerSession | null; document: OwnerDocument | null; ready: boolean; configured: boolean; supported: boolean; error: string | null; syncing: boolean;
  refresh: () => Promise<void>;
  signIn: (fields: { username: string; password: string; deviceName: string }, setup?: { code: string; configuration: Configuration; presentation: Presentation }) => Promise<void>;
  signOut: () => Promise<void>; revoke: (id: string) => Promise<void>;
  saveConfiguration: (change: (value: Configuration) => Configuration) => Promise<void>;
  savePresentation: (presentation: Presentation) => Promise<void>;
};
const Context = createContext<OwnerAccountContextValue | null>(null);
export function OwnerAccountProvider({ children }: PropsWithChildren) {
  const [session, setSession] = useState<OwnerSession | null>(null), [document, setDocument] = useState<OwnerDocument | null>(null);
  const [ready, setReady] = useState(false), [configured, setConfigured] = useState(false), [supported, setSupported] = useState(false);
  const [error, setError] = useState<string | null>(null), [syncing, setSyncing] = useState(false);
  const current = useRef<OwnerSession | null>(null), acknowledged = useRef<OwnerDocument | null>(null);
  const writes = useRef<Promise<unknown>>(Promise.resolve()), pending = useRef(0), generation = useRef(0);
  const baseUrl = Platform.OS === 'web' && typeof window !== 'undefined' ? window.location.origin : '';
  const refresh = useCallback(async () => {
    if (!baseUrl || pending.current) return;
    const attempt = generation.current, active = current.current;
    try {
      if (active) {
        const result = await readOwnerDocument(active);
        if (attempt !== generation.current || pending.current) return;
        acknowledged.current = result; setDocument(result); setConfigured(true); setSupported(true);
      } else {
        const result = await ownerRequest<{ configured: boolean }>(baseUrl, '/status');
        if (typeof result.configured !== 'boolean') throw new Error('The controller returned an unreadable account status.');
        if (attempt !== generation.current) return;
        setConfigured(result.configured); setSupported(true);
      }
      setError(null);
    } catch (cause) {
      if (attempt !== generation.current) return;
      if (cause instanceof AccountRequestError && cause.status === 404) setSupported(false);
      if (cause instanceof AccountRequestError && cause.status === 401 && active) {
        try { await writeOwnerSession(null); } catch { /* The expired token is rejected by the controller even if browser storage cannot clear it. */ }
        current.current = null; acknowledged.current = null; setSession(null); setDocument(null); setConfigured(true);
      }
      setError(cause instanceof Error ? cause.message : 'Workspace could not sync. Retry.');
    }
  }, [baseUrl]);
  useEffect(() => {
    let active = true;
    void (async () => {
      try {
        const saved = Platform.OS === 'web' ? await readOwnerSession() : null;
        if (!active) return;
        if (saved?.baseUrl === baseUrl) { current.current = saved; setSession(saved); }
        await refresh();
      } catch { if (active) setError('The saved sign-in could not be restored. Sign in again.'); }
      finally { if (active) setReady(true); }
    })();
    return () => { active = false; }; 
  }, [baseUrl, refresh]);
  useEffect(() => {
    const poll = () => { if (AppState.currentState === 'active') void refresh(); };
    const timer = setInterval(poll, 15000), listener = AppState.addEventListener('change', state => { if (state === 'active') void refresh(); });
    return () => { clearInterval(timer); listener.remove(); };
  }, [refresh]);
  async function signIn(fields: { username: string; password: string; deviceName: string }, setup?: { code: string; configuration: Configuration; presentation: Presentation }) {
    if (!baseUrl) throw new Error('Open the private HTTPS controller app to sign in.');
    const next = await signInOwner(baseUrl, fields, setup);
    try { await writeOwnerSession(next); }
    catch { await ownerRequest(next.baseUrl, '/revoke', next, { sessionId: next.tokenId }).catch(() => {}); throw new Error('This client could not save the sign-in. Enable browser storage and retry.'); }
    generation.current++; current.current = next; acknowledged.current = null; setSession(next); setDocument(null); setConfigured(true); setSupported(true);
    await refresh();
  }
  async function save(patch: (document: OwnerDocument) => Partial<OwnerWorkspace>) {
    pending.current++; setSyncing(true);
    const attempt = generation.current;
    const operation = writes.current.then(async () => {
      const active = current.current, previous = acknowledged.current;
      if (!active || !previous || attempt !== generation.current) throw new Error('Sign in and refresh the workspace before saving.');
      const result = parseWorkspace(await ownerRequest<OwnerWorkspace>(active.baseUrl, '/workspace', active, { expectedRevision: previous.workspace.revision, ...patch(previous) }));
      if (attempt !== generation.current) return;
      const next = { ...previous, workspace: result }; acknowledged.current = next; setDocument(next); setError(null);
    });
    writes.current = operation.catch(() => {});
    try { await operation; }
    catch (cause) { setError(cause instanceof Error ? cause.message : 'Workspace could not be saved.'); throw cause; }
    finally { pending.current--; setSyncing(pending.current > 0); }
  }
  async function signOut() {
    const active = current.current;
    let revoked = !active, cleared = false;
    try { if (active) await ownerRequest(active.baseUrl, '/revoke', active, { sessionId: active.tokenId }); revoked = true; }
    catch { /* Local sign-out still works while the controller is offline. */ }
    try { await writeOwnerSession(null); cleared = true; } catch { /* Report both outcomes below. */ }
    if (!revoked && !cleared) throw new Error('Could not revoke or clear this sign-in. Restore the connection and retry.');
    generation.current++; current.current = null; acknowledged.current = null; setSession(null); setDocument(null);
    setError(!revoked ? 'Signed out locally. Server revocation was not confirmed; revoke this sign-in from another signed-in client when the controller returns.' : !cleared ? 'Access was revoked, but this browser could not clear its saved credential. Sign in again or clear site data.' : null);
  }
  async function revoke(id: string) {
    if (!current.current) return;
    if (id === current.current.tokenId) return signOut();
    await ownerRequest(current.current.baseUrl, '/revoke', current.current, { sessionId: id }); await refresh();
  }
  return <Context.Provider value={{ session, document, ready, configured, supported, error, syncing, refresh, signIn, signOut, revoke,
    saveConfiguration: change => save(previous => ({ configuration: change(previous.workspace.configuration) })),
    savePresentation: presentation => save(() => ({ presentation })),
  }}>{children}</Context.Provider>;
}
export function useOwnerAccount() {
  const value = useContext(Context);
  if (!value) throw new Error('Owner account provider is missing.');
  return value;
}
