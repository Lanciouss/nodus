import AsyncStorage from '@react-native-async-storage/async-storage';
import { createContext, PropsWithChildren, useCallback, useContext, useEffect, useRef, useState } from 'react';
import { Configuration, Device, removeDevice, saveDevice } from '@/domain/devices';
import { createConfigurationStore } from '@/data/configuration-store';
import { useOwnerAccount } from './owner-context';

type Context = {
  config: Configuration | null; error: string | null; retry: () => void;
  save: (device: Device, baseUrl: string) => Promise<void>;
  remove: (device: Device) => Promise<void>;
};
const ConfigurationContext = createContext<Context | null>(null);
export function DeviceConfigurationProvider({ children }: PropsWithChildren) {
  const owner = useOwnerAccount();
  const store = useRef(createConfigurationStore(AsyncStorage));
  const [config, setConfig] = useState<Configuration | null>(null);
  const [error, setError] = useState<string | null>(null);
  const generation = useRef(0);
  const retry = useCallback(async () => {
    const attempt = ++generation.current;
    try {
      const value = await store.current.load();
      if (attempt === generation.current) { setConfig(value); setError(null); }
    } catch (cause: unknown) {
      if (attempt === generation.current) setError(cause instanceof Error ? cause.message : 'Device settings could not be loaded. Retry.');
    }
  }, []);
  useEffect(() => { void retry(); }, [retry]);
  async function update(change: (value: Configuration) => Configuration) {
    try { setConfig(await store.current.update(change)); }
    catch (cause) { throw cause instanceof Error ? cause : new Error('Device settings could not be saved. Your draft is still here. Retry.'); }
  }
  const change = owner.session ? owner.saveConfiguration : update;
  return <ConfigurationContext.Provider value={{ config: owner.session ? owner.document?.workspace.configuration ?? null : config, error: owner.session ? owner.error : error,
    retry: owner.session ? () => { void owner.refresh(); } : retry,
    save: (device, baseUrl) => change((value) => saveDevice(value, device, baseUrl)), remove: (device) => change((value) => removeDevice(value, device.id, device.revision)) }}>{children}</ConfigurationContext.Provider>;
}
export function useDeviceConfiguration() {
  const value = useContext(ConfigurationContext);
  if (!value) throw new Error('Device configuration provider is missing.');
  return value;
}
