import AsyncStorage from '@react-native-async-storage/async-storage';
import { createContext, useCallback, useContext, useEffect, useRef, useState, type PropsWithChildren } from 'react';
import { useDeviceConfiguration } from './configuration-context';
export { profileConfiguration } from '@/domain/controller-profiles';

const key = 'power-control.selected-profile.v1';
const Context = createContext<{ selectedId: string | null; ready: boolean; error: string | null; select: (id: string | null) => Promise<void> } | null>(null);
export function ControllerProfilesProvider({ children }: PropsWithChildren) {
  const { config } = useDeviceConfiguration();
  const [saved, setSaved] = useState<string | null>(null);
  const [ready, setReady] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const writes = useRef(Promise.resolve());
  const started = useRef(false);
  useEffect(() => {
    if (!config || started.current) return;
    started.current = true;
    let active = true;
    const timeout = setTimeout(() => { if (active) { active = false; setError('Could not restore your profile. Choose a controller to continue.'); setReady(true); } }, 1500);
    AsyncStorage.getItem(key).then(async raw => {
      if (!active) return;
      const id: unknown = raw === null ? config.devices.find(device => device.controller)?.id ?? null : JSON.parse(raw);
      if (id !== null && typeof id !== 'string') throw new Error();
      if (raw === null) {
        const migration = writes.current.then(() => AsyncStorage.setItem(key, JSON.stringify(id)));
        writes.current = migration.catch(() => {}); await migration;
      }
      if (active) setSaved(id as string | null);
    }).catch(() => { if (active) setError('Your profile selection could not be restored. Choose a controller below.'); })
      .finally(() => { clearTimeout(timeout); if (active) setReady(true); });
    return () => { active = false; clearTimeout(timeout); };
  }, [config]);
  const selectedId = saved;
  const validId = config?.devices.some(device => device.id === selectedId && device.controller) ? selectedId : null;
  const select = useCallback(async (id: string | null) => {
    if (id && !config?.devices.some(device => device.id === id && device.controller)) throw new Error('This controller is no longer saved. Choose another profile.');
    const operation = writes.current.catch(() => {}).then(() => AsyncStorage.setItem(key, JSON.stringify(id)));
    writes.current = operation;
    try { await operation; setSaved(id); setError(null); }
    catch { throw new Error('Could not save your profile selection. Check browser storage and try again.'); }
  }, [config]);
  return <Context.Provider value={{ selectedId: validId, ready, error, select }}>{children}</Context.Provider>;
}
export function useControllerProfiles() {
  const value = useContext(Context);
  if (!value) throw new Error('Controller profile provider is missing.');
  return value;
}
