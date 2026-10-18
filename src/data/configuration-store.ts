import { Configuration, emptyConfiguration, parseConfiguration } from '../domain/devices';

export const configurationKey = 'power-control.devices.v1';
type Storage = { getItem(key: string): Promise<string | null>; setItem(key: string, value: string): Promise<unknown> };

export function createConfigurationStore(storage: Storage) {
  let current: Configuration | null = null;
  let queue: Promise<unknown> = Promise.resolve();
  return {
    async load() {
      const raw = await storage.getItem(configurationKey);
      current = raw === null ? emptyConfiguration() : parseConfiguration(raw);
      return current;
    },
    update(change: (config: Configuration) => Configuration) {
      const operation = queue.then(async () => {
        if (!current) throw new Error('Load saved device settings before making changes.');
        const next = change(current);
        await storage.setItem(configurationKey, JSON.stringify(next));
        current = next;
        return next;
      });
      queue = operation.catch(() => {});
      return operation;
    },
  };
}
