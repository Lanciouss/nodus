import { Redirect, usePathname } from 'expo-router';
import type { PropsWithChildren } from 'react';
import { useControllerProfiles } from '@/data/controller-profiles';
import { useDeviceConfiguration } from '@/data/configuration-context';

export function ProfileGate({ children }: PropsWithChildren) {
  const { selectedId, ready } = useControllerProfiles();
  const { config } = useDeviceConfiguration();
  const path = usePathname();
  if (!ready && config) return null;
  const setup = ['/welcome', '/connect', '/profiles', '/settings', '/devices/add', '/devices/edit', '/devices/pair'].includes(path);
  if (config && !selectedId && !setup) return <Redirect href="/welcome" />;
  return children;
}
