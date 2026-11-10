import { useState } from 'react';
import { View } from 'react-native';
import { Action, Copy, Heading } from '@/components/devices/settings-ui';
import { BinarySwitch } from '@/components/devices/binary-switch';
import { ConfirmationDialog } from '@/components/devices/confirmation-dialog';
import { selectedConnection, type AiConnection } from '@/data/ai-control';
import type { AiControl } from '@/data/use-ai-control';
import { tokens as t } from '@/theme/tokens';

export const connectionLabels: Record<AiConnection['connection'], string> = { unchecked: 'Not checked', available: 'Compatible', unsupported: 'Unsupported version', offline: 'Offline', incompatible: 'Version mismatch', stale: 'Check expired' };
export function ConnectionPermissions({ connection: initial, control, visible = true, onClose, onClosed }: { connection: AiConnection; control: AiControl; visible?: boolean; onClose: () => void; onClosed?: () => void }) {
  const [draft, setDraft] = useState(() => ({ row: initial, messages: initial.consent.messages }));
  const current = selectedConnection(control.connections, control.device?.id ?? '', initial.id);
  const matches = !!current && current.installationId === draft.row.installationId && current.consent.revision === draft.row.consent.revision;
  const dirty = draft.messages !== draft.row.consent.messages;
  const [discarding, setDiscarding] = useState(false);
  const [details, setDetails] = useState(false);
  const close = () => dirty ? setDiscarding(true) : onClose();
  const canSave = matches && (!draft.messages || current.connection === 'available' && current.capabilities.messages);
  return <ConfirmationDialog visible={visible} onClosed={onClosed} title={discarding ? 'Discard permission change?' : 'Hermes connection'} subtitle={control.device?.name} busy={control.busy} onClose={close}
    footer={discarding ? <><Action label="Keep editing" onPress={() => setDiscarding(false)} /><Action label="Discard change" danger onPress={onClose} /></>
      : <Action primary label={control.busy ? 'Saving…' : draft.messages ? 'Save permission' : 'Turn permission off'} disabled={control.busy || !canSave || !dirty} onPress={() => {
        void control.consent(initial.id, { expectedRevision: draft.row.consent.revision, installationId: draft.row.installationId,
          messages: draft.messages, images: false, scope: 'future-only' }).then(ok => { if (ok) onClose(); });
      }} />}>
    {discarding ? <Copy>This change has not been saved. Discarding it keeps the controller’s current permission.</Copy> : <>
      <View style={{ gap: t.space.sm }}><Heading small align="left">{current ? connectionLabels[current.connection] : 'Connection needs refreshing'}</Heading>
        <Action label={control.busy ? 'Working…' : 'Check compatibility'} disabled={control.busy || control.denied || !current} onPress={() => { void control.check(initial.id); }} /></View>
      <View style={{ gap: t.space.sm }}>
        <BinarySwitch label="Allow future message recording" value={draft.messages} disabled={control.busy || !matches || !draft.messages && !(current?.connection === 'available' && current.capabilities.messages)} onChange={messages => setDraft({ ...draft, messages })} />
        <Copy>Recording inactive</Copy></View>
      <Action label={details ? 'Hide details' : 'Details'} onPress={() => setDetails(!details)} />
      {details ? <><Copy>Future Hermes messages on {control.device?.name} only. Existing history is not imported; recording and images are unavailable.</Copy><Copy>Workspace changes reset permission. Revoking it works while offline.</Copy></> : null}
      {!matches ? <><Copy error>Permission or workspace changed. Refresh the current permission and choose again. Your previous choice will not be reapplied.</Copy><Action label="Review current permission" disabled={control.busy || !current} onPress={() => { if (current) setDraft({ row: current, messages: current.consent.messages }); }} /></> : null}
      {current && !['available', 'unchecked'].includes(current.connection) ? <Copy>Check the controller connector, then retry.</Copy> : null}
      {control.notice ? <Copy status>{control.notice}</Copy> : null}
      {control.error ? <><Copy error>{control.error}</Copy><Action label="Refresh connection data" disabled={control.busy || control.loading} onPress={control.refresh} /></> : null}
    </>}
  </ConfirmationDialog>;
}
