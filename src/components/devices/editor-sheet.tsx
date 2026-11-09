import { createContext, PropsWithChildren, useContext, useEffect, useMemo, useRef, useState } from 'react';
import { Platform, View, useWindowDimensions } from 'react-native';
import { ScreenShell } from '@/components/power/screen-shell';
import { useRouter } from '@/components/power/use-motion-router';
import { ConfirmationDialog } from './confirmation-dialog';
import { Action, Copy, settingsStyles } from './settings-ui';

type Guard = { dirty: boolean; busy: boolean; leave: () => void };
const Context = createContext<{ register: (guard: Guard) => void; close: () => void } | null>(null);

export function EditorSheet({ children, busy = false, title = 'Device settings', subtitle }: PropsWithChildren<{ busy?: boolean; title?: string; subtitle?: string }>) {
  const router = useRouter();
  const { width } = useWindowDimensions();
  const desktop = Platform.OS === 'web' && width >= 768;
  const guard = useRef<Guard | null>(null);
  const [blocked, setBlocked] = useState(false);
  const [discarding, setDiscarding] = useState(false);
  const [closing, setClosing] = useState(false);
  const fallback = () => { if (router.canGoBack()) router.back(); else router.replace('/'); };
  const leave = () => guard.current?.leave ? guard.current.leave() : fallback();
  const context = useMemo(() => ({
    register: (value: Guard) => { guard.current = value; setBlocked(value.busy); },
    close: () => { if (guard.current?.busy) return; if (guard.current?.dirty) setDiscarding(true); else setClosing(true); },
  }), []);
  return <ScreenShell showHeader={false} showBottomNav={false}>
    <ConfirmationDialog editor compact={discarding} visible={!closing} onClosed={leave} title={discarding ? 'Discard changes?' : title} subtitle={discarding ? undefined : subtitle} busy={busy || blocked} onClose={() => discarding ? setDiscarding(false) : context.close()} footer={discarding ? <>
      <Action label="Keep editing" primary onPress={() => setDiscarding(false)} />
      <Action label="Discard changes" danger onPress={() => setClosing(true)} />
    </> : undefined}>
      <Context.Provider value={context}>
        <View style={{ flex: desktop ? undefined : 1, flexShrink: 1, minHeight: 0, display: discarding ? 'none' : 'flex' }}>{children}</View>
        {discarding ? <View style={settingsStyles.editorBody}>
          <Copy>Your edits have not been saved. Discarding them does not change the device or its saved schedules.</Copy>
        </View> : null}
      </Context.Provider>
    </ConfirmationDialog>
  </ScreenShell>;
}

export function useEditorGuard({ dirty, busy, leave }: Guard) {
  const context = useContext(Context);
  useEffect(() => { context?.register({ dirty, busy, leave }); }, [context, dirty, busy, leave]);
  return context?.close ?? leave;
}
