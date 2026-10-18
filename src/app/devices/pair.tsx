import { useLocalSearchParams } from 'expo-router';
import { useRouter } from '@/components/power/use-motion-router';
import { useState } from 'react';
import { Platform, ScrollView, View } from 'react-native';
import { Action, ConfigurationGate, Copy, Field, settingsStyles as styles } from '@/components/devices/settings-ui';
import { EditorSheet } from '@/components/devices/editor-sheet';
import { useDeviceConfiguration } from '@/data/configuration-context';
import { pairController } from '@/data/controller-api';
import { controllerErrorMessage } from '@/data/controller-error';
import { usePowerTheme } from '@/theme/theme-context';

export default function PairControllerScreen() {
  const { theme } = usePowerTheme();
  const { id } = useLocalSearchParams<{ id: string }>();
  const router = useRouter();
  const { config } = useDeviceConfiguration();
  const device = config?.devices.find((item) => item.id === id && item.controller);
  const baseUrl = config?.connections.find((item) => item.controllerId === id)?.baseUrl ?? '';
  const [code, setCode] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [connectionCheck, setConnectionCheck] = useState<string | null>(null);
  const [checking, setChecking] = useState(false);
  const originMismatch = Platform.OS === 'web' && !!baseUrl && (() => { try { return new URL(baseUrl).origin !== window.location.origin; } catch { return false; } })();
  async function checkConnection() {
    if (!baseUrl || checking) return;
    setChecking(true);
    setConnectionCheck(null);
    const abort = new AbortController();
    const timeout = setTimeout(() => abort.abort(), 10000);
    try {
      if (originMismatch) {
        setConnectionCheck(`This Home Screen app was opened from ${window.location.origin}. Open ${baseUrl} in Safari, add that page to your Home Screen, and pair from the new icon.`);
        return;
      }
      const health = await fetch(`${baseUrl}/v1/health`, { cache: 'no-store', signal: abort.signal });
      if (!health.ok) throw new Error('health');
      const data = await health.json();
      if (data.apiVersion !== 1) throw new Error('health');
      setConnectionCheck('Controller reached. Generate a fresh pairing code, then pair this phone.');
    } catch (cause) {
      setConnectionCheck(controllerErrorMessage(cause, 'The controller did not answer. Check its address and service, then try again.'));
    } finally { clearTimeout(timeout); setChecking(false); }
  }
  async function pair() {
    if (!device || busy) return;
    if (originMismatch) { setError(`Open ${baseUrl} in Safari, add that page to your Home Screen, and pair from the new icon.`); return; }
    setBusy(true); setError(null);
    try {
      await pairController(device.id, baseUrl, code.trim());
      router.replace({ pathname: '/devices/detail', params: { id: device.id } });
    } catch (cause) { setError(controllerErrorMessage(cause, 'Pairing did not finish. Check the code and address, then try again.')); }
    finally { setBusy(false); }
  }
  return <EditorSheet title="Pair controller" subtitle={device?.name} busy={busy}><ConfigurationGate><ScrollView testID="editor-body-scroll" contentContainerStyle={styles.editorBody} keyboardShouldPersistTaps="handled">
    {device ? <>
      <Copy>On {device.name}, run the pairing command shown in the controller setup instructions. Enter its eight-digit code here within two minutes.</Copy>
      <View style={styles.group}><Copy>{baseUrl || 'Add a private HTTPS API address in Edit device first.'}</Copy></View>
      <Field label="Pairing code" editable={!busy} required hint="Eight digits from the controller. Codes expire after two minutes." error={error && /code|pairing/i.test(error) ? error : undefined} keyboardType="number-pad" value={code} maxLength={8} onChangeText={setCode} />
      {originMismatch ? <Copy error>This app uses a different address. Open {baseUrl} in Safari, add that page to your Home Screen, and pair from the new icon.</Copy> : null}
      {error ? <Copy error>{error}</Copy> : null}
      <Action label={checking ? 'Checking connection…' : 'Check connection'} disabled={!baseUrl || busy || checking} onPress={() => { void checkConnection(); }} />
      {connectionCheck ? <Copy status>{connectionCheck}</Copy> : null}
    </> : <Copy>This controller is no longer in your settings.</Copy>}
  </ScrollView>{device ? <View style={[styles.footer, { backgroundColor: theme.surface, borderColor: theme.border }]}><View style={{ flex: 1 }}><Action label={busy ? 'Pairing…' : 'Pair controller'} primary disabled={busy || originMismatch || !baseUrl || !/^\d{8}$/.test(code)} onPress={() => { void pair(); }} /></View></View> : null}</ConfigurationGate></EditorSheet>;
}
