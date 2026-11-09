import { useCallback, useId, useRef, useState, type KeyboardEvent } from 'react';
import { useFocusEffect } from 'expo-router';
import { Platform, Pressable, ScrollView, View } from 'react-native';
import { Text } from '@/components/premium/text';
import { ScreenShell } from '@/components/power/screen-shell';
import { IconButton } from '@/components/workspace/icon-button';
import { useDeviceConfiguration } from '@/data/configuration-context';
import { profileConfiguration, useControllerProfiles } from '@/data/controller-profiles';
import { Action, ConfigurationGate, Copy, Heading } from '@/components/devices/settings-ui';
import { ConfirmationDialog } from '@/components/devices/confirmation-dialog';
import { DeviceTerminalCard } from '@/components/premium/device-terminal-card';
import TerminalSessionPanel from './terminal-session-panel';
import { usePowerTheme } from '@/theme/theme-context';
import { tokens as t } from '@/theme/tokens';
import { useTerminalExit } from './use-terminal-exit';
import { useContentEntry } from '@/components/power/content-entry';

type Tab = { id: string; deviceId: string; live: boolean; number: number };
export function TerminalWorkspace({ initialDeviceId }: { initialDeviceId?: string }) {
  const { config } = useDeviceConfiguration();
  const { selectedId } = useControllerProfiles();
  const { theme } = usePowerTheme();
  const groupId = useId();
  const counter = useRef(initialDeviceId ? 1 : 0);
  const [tabs, setTabs] = useState<Tab[]>(() => initialDeviceId ? [{ id: 'terminal-1', deviceId: initialDeviceId, live: false, number: 1 }] : []);
  const [active, setActive] = useState(initialDeviceId ? 'terminal-1' : '');
  const [picker, setPicker] = useState(false);
  const [closing, setClosing] = useState<string | null>(null);
  const devices = config ? profileConfiguration(config, selectedId).devices : [];
  const exit = useTerminalExit(tabs.some(tab => tab.live));
  useFocusEffect(useCallback(() => () => { setTabs([]); setActive(''); }, []));
  const liveChanged = useCallback((id: string, live: boolean) => setTabs(old => old.map(tab => tab.id === id && tab.live !== live ? { ...tab, live } : tab)), []);
  function add(deviceId: string) {
    if (tabs.length >= 4) return;
    const number = ++counter.current, id = `terminal-${number}`;
    setTabs(old => [...old, { id, number, deviceId, live: false }]); setActive(id); setPicker(false);
  }
  function remove(id: string) {
    const index = tabs.findIndex(tab => tab.id === id);
    const next = tabs.filter(tab => tab.id !== id);
    setTabs(next); setClosing(null);
    if (active === id) setActive(next[Math.min(index, next.length - 1)]?.id ?? '');
  }
  const choosing = picker || tabs.length === 0;
  const pickerEntry = useContentEntry('terminal-picker', choosing);
  return <ScreenShell headerTitle="Terminal" headerAction={tabs.length < 4 ? <IconButton label="New terminal tab" icon="plus" onPress={() => setPicker(true)} /> : undefined}><ConfigurationGate><View style={{ flex: 1, minHeight: 0, paddingHorizontal: t.space.lg, paddingBottom: t.space.lg, gap: t.space.md }}>
    {tabs.length ? <View style={{ flexDirection: 'row', alignItems: 'center', gap: t.space.sm, minHeight: 48 }}>
      <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: t.space.sm }} accessibilityRole="tablist" accessibilityLabel="Terminal sessions" style={{ flex: 1 }}>
        {tabs.map(tab => <View key={tab.id} style={{ flexDirection: 'row', alignItems: 'center', backgroundColor: tab.id === active ? theme.surfaceHigh : theme.surface, borderRadius: t.radius.input }}>
          <Pressable nativeID={`${groupId}-${tab.id}`} accessibilityRole="tab" accessibilityLabel={`${config?.devices.find(device => device.id === tab.deviceId)?.name ?? 'Device'} terminal ${tab.number}`} aria-selected={tab.id === active} tabIndex={tab.id === active ? 0 : -1}
            {...(Platform.OS === 'web' ? { onKeyDown: (event: KeyboardEvent) => {
              const index = tabs.findIndex(item => item.id === tab.id);
              const next = event.key === 'Home' ? 0 : event.key === 'End' ? tabs.length - 1 : event.key === 'ArrowRight' ? (index + 1) % tabs.length : event.key === 'ArrowLeft' ? (index - 1 + tabs.length) % tabs.length : null;
              if (next === null) return;
              event.preventDefault(); setActive(tabs[next].id); setPicker(false); document.getElementById(`${groupId}-${tabs[next].id}`)?.focus();
            } } : {})}
            onPress={() => { setActive(tab.id); setPicker(false); }}
            style={{ minHeight: 48, paddingHorizontal: t.space.md, justifyContent: 'center', cursor: 'pointer' }}>
            <Text numberOfLines={1} style={[t.type.callout, { color: tab.id === active ? theme.accent : theme.textSecondary, maxWidth: 150 }]}>{config?.devices.find(device => device.id === tab.deviceId)?.name ?? 'Device'} · {tab.number}</Text>
          </Pressable>
          <IconButton label={`Close terminal ${tab.number}`} icon="close" onPress={() => tab.live ? setClosing(tab.id) : remove(tab.id)} />
        </View>)}
      </ScrollView>
    </View> : null}
    <View ref={pickerEntry} style={{ flex: 1, minHeight: 0 }}>
      {tabs.map(tab => <SessionPane key={tab.id} tab={tab} active={!choosing && tab.id === active} onLiveChanged={liveChanged} />)}
      {choosing ? <ScrollView contentContainerStyle={{ paddingVertical: t.space.md, gap: t.space.md }}>
        <Heading small align="left">{tabs.length ? 'New terminal' : 'Choose a device'}</Heading>
        <Copy>Each tab opens a separate shell. Switching tabs keeps it connected. We’ll ask before leaving live shells.</Copy>
        {devices.map(device => <DeviceTerminalCard key={device.id} name={device.name} onPress={() => add(device.id)} />)}
        {!devices.length ? <Copy>Add and pair a controller before opening a terminal.</Copy> : null}
        {tabs.length ? <Action label="Back to open terminals" onPress={() => setPicker(false)} /> : null}
      </ScrollView> : null}
    </View>
    <ConfirmationDialog visible={!!closing} title="Close this terminal?" onClose={() => setClosing(null)} footer={<><Action label="Close terminal" danger onPress={() => { if (closing) remove(closing); }} /><Action label="Keep terminal open" onPress={() => setClosing(null)} /></>}>
      <Copy>This disconnects only this tab’s shell. Commands already sent are not undone; detached jobs may keep running.</Copy>
    </ConfirmationDialog>
    <ConfirmationDialog visible={exit.confirming} title="Disconnect open terminals?" onClose={exit.stay} footer={<><Action label="Stay in Terminal" primary onPress={exit.stay} /><Action label="Disconnect and leave" danger onPress={exit.leave} /></>}>
      <Copy>Leaving closes every shell in this workspace. Commands already sent are not undone; detached jobs may keep running.</Copy>
    </ConfirmationDialog>
  </View></ConfigurationGate></ScreenShell>;
}
function SessionPane({ tab, active, onLiveChanged }: { tab: Tab; active: boolean; onLiveChanged: (id: string, live: boolean) => void }) {
  const live = useCallback((value: boolean) => onLiveChanged(tab.id, value), [tab.id, onLiveChanged]);
  const entry = useContentEntry(tab.id, active);
  return <View ref={entry} aria-hidden={!active} accessibilityElementsHidden={!active} style={{ position: 'absolute', inset: 0, display: active ? 'flex' : 'none' }}>
    <TerminalSessionPanel deviceId={tab.deviceId} active={active} onLiveChange={live} />
  </View>;
}
