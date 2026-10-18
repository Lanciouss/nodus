import AsyncStorage from '@react-native-async-storage/async-storage';
import { createContext, PropsWithChildren, useContext, useEffect, useRef, useState } from 'react';
import { Platform } from 'react-native';

export type UIPreferences = { reduceMotion: boolean; fluidBackground: boolean; contrast: 'low' | 'high' };
const defaults: UIPreferences = { reduceMotion: false, fluidBackground: true, contrast: 'low' };
const key = 'power-control.presentation.v1';
export function parseUIPreferences(raw: string | null): UIPreferences {
  if (raw === null) return defaults;
  const value = JSON.parse(raw);
  if (!value || typeof value.reduceMotion !== 'boolean' || typeof value.fluidBackground !== 'boolean') throw new Error('Invalid presentation preferences');
  return { reduceMotion: value.reduceMotion, fluidBackground: value.fluidBackground, contrast: value.contrast === 'high' ? 'high' : 'low' };
}
const Context = createContext<{ preferences: UIPreferences; saving: boolean; error: string | null; update: (patch: Partial<UIPreferences>) => void } | null>(null);
export function UIPreferencesProvider({ children }: PropsWithChildren) {
  const [preferences, setPreferences] = useState(defaults);
  const current = useRef(preferences);
  const writes = useRef(Promise.resolve());
  const generation = useRef(0);
  const [ready, setReady] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => { if (Platform.OS === 'web') document.documentElement.dataset.reduceMotion = String(preferences.reduceMotion); }, [preferences.reduceMotion]);
  useEffect(() => {
    let active = true;
    const timeout = setTimeout(() => {
      if (active) { active = false; setError('Presentation settings could not be loaded. Choose your preferences again to save them.'); setReady(true); }
    }, 1500);
    AsyncStorage.getItem(key).then(raw => {
      const restored = parseUIPreferences(raw);
      if (active) { current.current = restored; setPreferences(restored); }
    }).catch(() => { if (active) setError('Presentation settings could not be loaded. Choose your preferences again to save them.'); })
      .finally(() => { clearTimeout(timeout); if (active) setReady(true); });
    return () => { active = false; clearTimeout(timeout); };
  }, []);
  function update(patch: Partial<UIPreferences>) {
    const next = { ...current.current, ...patch };
    current.current = next; setPreferences(next); setSaving(true); setError(null);
    const attempt = ++generation.current;
    writes.current = writes.current.then(() => AsyncStorage.setItem(key, JSON.stringify(next)))
      .then(() => { if (attempt === generation.current) setSaving(false); })
      .catch(() => { if (attempt === generation.current) { setSaving(false); setError('Applied for now, but not saved. Try changing this setting again.'); } });
  }
  return <Context.Provider value={{ preferences, update, saving, error }}>{ready ? children : null}</Context.Provider>;
}
export function useUIPreferences() {
  const value = useContext(Context);
  if (!value) throw new Error('UI preferences provider is missing');
  return value;
}
