import { usePathname, useRouter } from 'expo-router';
import { useEffect, type PropsWithChildren } from 'react';
import { View } from 'react-native';
import { useControllerProfiles } from '@/data/controller-profiles';
import { useDeviceConfiguration } from '@/data/configuration-context';
import { useOwnerAccount } from '@/data/owner-context';

export function ProfileGate({ children }: PropsWithChildren) {
  const { selectedId, ready } = useControllerProfiles();
  const { config } = useDeviceConfiguration();
  const path = usePathname();
  const router = useRouter();
  const owner = useOwnerAccount();
  const setup = ['/welcome', '/connect', '/profiles', '/settings', '/account', '/devices/add', '/devices/edit', '/devices/pair'].includes(path);
  const destination = owner.configured && !owner.session && !['/account', '/welcome', '/settings'].includes(path) ? '/account'
    : ready && config && !selectedId && !setup ? '/welcome' : null;
  const hidden = !!destination || !ready && !!config;
  useEffect(() => { if (destination && destination !== path) router.replace(destination); }, [destination, path, router]);
  // Keep the navigator mounted so sign-out cannot reset its route and repeat the redirect.
  return <View style={{ flex: 1, opacity: hidden ? 0 : 1 }} pointerEvents={hidden ? 'none' : 'auto'} accessibilityElementsHidden={hidden} importantForAccessibility={hidden ? 'no-hide-descendants' : 'auto'}>{children}</View>;
}
