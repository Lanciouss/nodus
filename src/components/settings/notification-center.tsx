import { useEffect, useRef, useState, type PropsWithChildren } from 'react';
import { Platform, Pressable, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { useDeviceConfiguration } from '@/data/configuration-context';
import { useControllerProfiles } from '@/data/controller-profiles';
import { activePairing, notificationSettings } from '@/data/controller-api';
import { announceNotice, deliverNormalAlert, freshNotices, subscribeNotices, type AppNotice } from '@/data/notifications';
import { Text } from '@/components/premium/text';
import { UiIcon } from '@/components/power/ui-icon';
import { usePowerTheme } from '@/theme/theme-context';
import { material } from '@/components/workspace/material';
import { tokens as t } from '@/theme/tokens';

export function NotificationCenter({ children }: PropsWithChildren) {
  const { config } = useDeviceConfiguration();
  const { selectedId } = useControllerProfiles();
  const baseUrl = config?.connections.find(c => c.controllerId === selectedId)?.baseUrl;
  const { theme } = usePowerTheme();
  const insets = useSafeAreaInsets();
  const [notice, setNotice] = useState<AppNotice | null>(null);
  const since = useRef(0);
  const seen = useRef(new Set<string>());
  const mode = useRef<'normal' | 'ntfy' | 'off' | null>(null);
  useEffect(() => subscribeNotices(setNotice), []);
  useEffect(() => { if (!notice) return; const timer = setTimeout(() => setNotice(null), 7000); return () => clearTimeout(timer); }, [notice]);
  useEffect(() => {
    if (!selectedId || !baseUrl) return;
    if (!since.current) since.current = Date.now();
    mode.current = null;
    let active = true, polling = false, failures = 0;
    async function poll() {
      if (!active || polling || (Platform.OS === 'web' && document.visibilityState !== 'visible')) return;
      polling = true;
      try {
        const pairing = await activePairing(selectedId!, baseUrl!);
        if (!pairing) return;
        const settings = await notificationSettings(pairing);
        if (!active) return;
        failures = 0; mode.current = settings.mode;
        const notices = freshNotices(settings.events, seen.current, since.current);
        if (settings.mode !== 'off') for (const item of notices) {
          announceNotice(item);
          if (settings.mode === 'normal') void deliverNormalAlert(item).catch(() => {});
        }
      } catch {
        if (active && ++failures === 2 && mode.current && mode.current !== 'off') {
          const item = { id: `connection-${Date.now().toString(36)}`, title: 'Controller connection interrupted', body: 'Check Tailscale and that the controller is online, then refresh.' };
          announceNotice(item);
          if (mode.current === 'normal') void deliverNormalAlert(item).catch(() => {});
        }
      } finally { polling = false; }
    }
    void poll();
    const interval = setInterval(() => { void poll(); }, 15000);
    if (Platform.OS === 'web') window.addEventListener('focus', poll);
    return () => { active = false; clearInterval(interval); if (Platform.OS === 'web') window.removeEventListener('focus', poll); };
  }, [selectedId, baseUrl]);
  return <View style={{ flex: 1 }}>{children}{notice ? <View role="alert" style={[{ position: 'absolute', top: insets.top + 72, left: 16, right: 16, maxWidth: 480, alignSelf: 'center', zIndex: 2000, padding: 16, borderRadius: t.radius.card, flexDirection: 'row', gap: 12 }, material(theme, 'sheet')]}>
    <View style={{ flex: 1, gap: 4 }}><Text style={[t.type.headline, { color: theme.text }]}>{notice.title}</Text><Text style={[t.type.callout, { color: theme.textSecondary }]}>{notice.body}</Text></View>
    <Pressable accessibilityRole="button" accessibilityLabel="Dismiss notification" onPress={() => setNotice(null)} style={{ minWidth: 44, minHeight: 44, alignItems: 'center', justifyContent: 'center', cursor: 'pointer' }}><UiIcon name="close" color={theme.textSecondary} /></Pressable>
  </View> : null}</View>;
}
