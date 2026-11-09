import Head from 'expo-router/head';
import { useEffect } from 'react';
import { Platform } from 'react-native';
import { useLocalSearchParams, usePathname } from 'expo-router';
import { useDeviceConfiguration } from '@/data/configuration-context';
import { usePowerTheme } from '@/theme/theme-context';

export function PageMetadata() {
  const path = usePathname();
  const { id } = useLocalSearchParams<{ id?: string }>();
  const { config } = useDeviceConfiguration();
  const { theme } = usePowerTheme();
  useEffect(() => {
    if (Platform.OS !== 'web') return;
    document.querySelectorAll('meta[name="theme-color"]').forEach(meta => meta.setAttribute('content', theme.background));
    document.documentElement.style.setProperty('--focus-color', theme.text);
    document.documentElement.style.backgroundColor = theme.background;
    document.body.style.backgroundColor = theme.background;
  }, [theme]);
  const device = config?.devices.find(item => item.id === id);
  const titles: Record<string, string> = { '/': 'Devices', '/settings': 'Settings', '/terminal': 'Terminal', '/schedules': 'Schedules', '/ai': 'AI', '/devices/add': 'Add device', '/devices/edit': 'Edit device', '/devices/pair': 'Pair controller', '/devices/detail': 'Device', '/devices/terminal': 'Terminal', '/schedules/edit': 'Edit schedule' };
  const setupTitles: Record<string, string> = { '/welcome': 'Welcome', '/connect': 'Connect controller', '/profiles': 'Controller profiles', '/account': 'Account' };
  return <Head><title>{titles[path] ?? setupTitles[path] ?? 'Page not found'}{device ? ` · ${device.name}` : ''} · Nodus</title><meta name="theme-color" content={theme.background} /></Head>;
}
