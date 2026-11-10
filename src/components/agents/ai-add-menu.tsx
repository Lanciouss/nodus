import { useEffect, useRef, useState } from 'react';
import { Platform, Pressable, View } from 'react-native';
import { Action, BackLink, Choices, Copy } from '@/components/devices/settings-ui';
import { ConfirmationDialog } from '@/components/devices/confirmation-dialog';
import { UiIcon } from '@/components/power/ui-icon';
import { keyboardFocusVisible } from '@/components/power/focus-visible';
import { usePowerTheme } from '@/theme/theme-context';
import { tokens as t } from '@/theme/tokens';
import type { AiControl } from '@/data/use-ai-control';
import type { AiConnection } from '@/data/ai-control';
import { previewTools, type PreviewTool } from '@/domain/ai-preview';
import { AiRow, ToolLogo } from './ai-controls-ui';

export function AiAddMenu({ control, onPreview, onConnection, onTerminal, onHerdr }: {
  control: AiControl; onPreview: (tool: PreviewTool) => void; onConnection: (c: AiConnection) => void; onTerminal: () => void; onHerdr: () => void;
}) {
  const { theme } = usePowerTheme();
  const [open, setOpen] = useState(false), [page, setPage] = useState<'new' | 'conversation' | 'provider'>('new');
  const [mode, setMode] = useState<'manual' | 'auto'>('manual'), [tool, setTool] = useState<PreviewTool>('Claude'), [focused, setFocused] = useState(false);
  const afterClose = useRef<(() => void) | null>(null);
  const alive = useRef(false), frame = useRef<number | null>(null);
  useEffect(() => { alive.current = true; return () => { alive.current = false; if (frame.current !== null && Platform.OS === 'web') cancelAnimationFrame(frame.current); }; }, []);
  const rows = control.connections?.connections.filter(c => c.deviceId === control.device?.id) ?? [];
  const finish = (action: () => void) => { afterClose.current = action; setOpen(false); };
  return <>
    <Pressable nativeID="ai-add-button" accessibilityRole="button" accessibilityLabel="Add conversation or provider" accessibilityState={{ disabled: control.busy }} disabled={control.busy}
      onPress={() => { setPage('new'); setMode('manual'); setOpen(true); }} onFocus={() => setFocused(keyboardFocusVisible())} onBlur={() => setFocused(false)}
      style={({ pressed, hovered }) => ({ position: 'absolute', right: t.space.xl, bottom: t.space.lg, width: 56, height: 56, borderRadius: t.radius.pill, alignItems: 'center', justifyContent: 'center',
        backgroundColor: hovered ? theme.surfaceHighest : theme.surfaceHigh, borderWidth: 1, borderColor: focused ? theme.text : theme.border,
        boxShadow: '0 8px 24px #00000080', cursor: 'pointer', opacity: control.busy ? .5 : 1, transform: [{ scale: pressed ? .94 : 1 }] })}>
      <UiIcon name="plus" color={theme.accent} size={26} />
    </Pressable>
    <ConfirmationDialog visible={open} title={page === 'new' ? 'New' : page === 'conversation' ? 'New conversation' : 'Add provider'} subtitle={control.device?.name}
      onClose={() => { afterClose.current = null; setOpen(false); }} onClosed={() => {
        const action = afterClose.current; afterClose.current = null;
        if (action && alive.current) { if (Platform.OS === 'web') frame.current = requestAnimationFrame(() => { if (alive.current) action(); }); else action(); }
      }} footer={page === 'conversation' ? <Action label="Open conversation preview" primary onPress={() => finish(() => onPreview(tool))} /> : undefined}>
      {page !== 'new' ? <BackLink label="New" onPress={() => setPage('new')} /> : null}
      {page === 'new' ? <View style={{ gap: t.space.sm }}>
        <AiRow title="Conversation" leading={<UiIcon name="chat" color={theme.accent} />} onPress={() => setPage('conversation')} />
        <AiRow title="Provider or CLI" leading={<UiIcon name="terminal" color={theme.accent} />} onPress={() => setPage('provider')} />
      </View> : page === 'conversation' ? <>
        <View style={{ gap: t.space.sm }}>{previewTools.map(name => <AiRow key={name} title={name} leading={<ToolLogo tool={name} />} selected={name === tool} onPress={() => setTool(name)} />)}</View>
        <Copy>Preview only · Live chats aren’t connected.</Copy>
      </> : <>
        <Choices label="Find tools" value={mode} options={[{ value: 'manual', label: 'Select tool' }, { value: 'auto', label: 'Auto detect' }]} onChange={setMode} />
        {mode === 'auto' ? <>
          <Copy>Auto-detection isn’t available on this controller.</Copy>
          <Action label={control.loading ? 'Refreshing…' : 'Refresh registered tools'} disabled={control.loading || control.busy} onPress={control.refresh} />
          <Copy>{control.connections ? `${rows.length} registered on this device` : 'No current inventory'}</Copy>
        </> : <View style={{ gap: t.space.sm }}>
          {previewTools.map(name => name === 'Hermes' && rows.length ? rows.map(row => <AiRow key={row.id} title={rows.length > 1 ? `Hermes · ${row.id}` : 'Hermes'} leading={<ToolLogo tool="Hermes" />} detail="Registered" onPress={() => finish(() => onConnection(row))} />) : <AiRow key={name} title={name} leading={<ToolLogo tool={name} />}
            detail={name === 'Herdr' ? 'Activity source' : 'Connector required'}
            onPress={() => {
              if (name === 'Herdr') finish(onHerdr);
              else { setTool(name); setPage('conversation'); }
            }} />)}
          <AiRow title="CLI terminal" detail="SSH" leading={<UiIcon name="terminal" color={theme.accent} />} onPress={() => finish(onTerminal)} />
        </View>}
        {control.error ? <Copy error>{control.error}</Copy> : null}
      </>}
    </ConfirmationDialog>
  </>;
}
