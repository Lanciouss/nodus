import { useState } from 'react';
import { ScrollView, View } from 'react-native';
import { ScreenShell } from '@/components/power/screen-shell';
import { SummaryRow } from '@/components/devices/summary-row';
import { ConfirmationDialog } from '@/components/devices/confirmation-dialog';
import { Action, Choices, Copy, settingsStyles } from '@/components/devices/settings-ui';
import { AppearancePicker } from '@/components/settings/appearance-picker';
import { useUIPreferences } from '@/theme/ui-preferences';
import Constants from 'expo-constants';
import { tokens as t } from '@/theme/tokens';
import { useRouter } from '@/components/power/use-motion-router';
import { useControllerProfiles } from '@/data/controller-profiles';
import { BinarySwitch } from '@/components/devices/binary-switch';
import { NotificationSettings } from '@/components/settings/notification-settings';
import { ControllerAddresses } from '@/components/settings/controller-addresses';

export default function SettingsScreen() {
  const { preferences, update, saving, error } = useUIPreferences();
  const [panel, setPanel] = useState<'appearance' | 'motion' | 'about' | null>(null);
  const router = useRouter();
  const { selectedId } = useControllerProfiles();
  return <ScreenShell showBottomNav={!!selectedId}><ScrollView contentContainerStyle={settingsStyles.page}>
    <SummaryRow icon="server" label="Controller profiles" onPress={() => router.push('/profiles')} />
    <ControllerAddresses />
    <NotificationSettings />
    <SummaryRow icon="appearance" label="Appearance" onPress={() => setPanel('appearance')} />
    <SummaryRow icon="wake" label="Motion & effects" onPress={() => setPanel('motion')} />
    <SummaryRow icon="info" label="About & access" onPress={() => setPanel('about')} />
    {error ? <Copy error>{error}</Copy> : null}
    <ConfirmationDialog visible={!!panel} title={panel === 'appearance' ? 'Appearance' : panel === 'motion' ? 'Motion & effects' : 'About & access'} onClose={() => setPanel(null)} footer={<Action label="Done" onPress={() => setPanel(null)} />}>
      {panel === 'appearance' ? <View style={{ gap: t.space.lg }}><Choices label="Color contrast" value={preferences.contrast} options={[{ value: 'low', label: 'Low contrast' }, { value: 'high', label: 'High contrast' }]} onChange={contrast => update({ contrast })} /><Copy>High contrast uses deeper backgrounds and darker surfaces. Text stays readable in both modes.</Copy><AppearancePicker />{saving || error ? <Copy status error={!!error}>{error ?? 'Saving…'}</Copy> : null}</View> : panel === 'motion' ? <View style={{ gap: t.space.lg }}>
        <BinarySwitch showLabel label="Reduce motion" value={preferences.reduceMotion} onChange={reduceMotion => update({ reduceMotion })} />
        <BinarySwitch showLabel label="Fluid background" value={preferences.fluidBackground} onChange={fluidBackground => update({ fluidBackground })} />
        {saving || error ? <Copy status error={!!error}>{error ?? 'Saving…'}</Copy> : null}
      </View> : <View style={{ gap: t.space.lg }}>
        <Copy>Version {Constants.expoConfig?.version ?? '1.0.0'}</Copy>
        <Copy>Connect Tailscale to use your private controller. Device settings and pairing are saved on this phone.</Copy>
        <Copy>To revoke this phone’s access, open a controller → Status & events → Disconnect this phone. Other phones and schedules are unaffected.</Copy>
        <Copy>Schedules use Asia/Manila and 12-hour time. Presentation preferences do not change device schedules.</Copy>
      </View>}
    </ConfirmationDialog>
  </ScrollView></ScreenShell>;
}
