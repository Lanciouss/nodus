import { useEffect, useRef } from 'react';
import { useOwnerAccount } from '@/data/owner-context';
import { usePowerTheme } from '@/theme/theme-context';
import { useUIPreferences } from '@/theme/ui-preferences';
import type { Presentation } from '@/data/owner-api';

function presentationKey(value?: Presentation) {
  return JSON.stringify(value ? { themeName: value.themeName, contrast: value.contrast, reduceMotion: value.reduceMotion, fluidBackground: value.fluidBackground } : null);
}

export function AccountPresentationBridge() {
  const owner = useOwnerAccount(), { themeName, themeReady, setThemeName } = usePowerTheme(), { preferences, update } = useUIPreferences();
  const tracked = useRef<{ token: string; remote: string; applied: string } | null>(null);
  const value: Presentation = { themeName, contrast: preferences.contrast, reduceMotion: preferences.reduceMotion, fluidBackground: preferences.fluidBackground };
  const local = presentationKey(value), remote = presentationKey(owner.document?.workspace.presentation);
  useEffect(() => {
    if (!owner.session || !owner.document || !themeReady) return;
    const token = owner.session.tokenId, presentation = owner.document.workspace.presentation;
    if (tracked.current?.token !== token) {
      tracked.current = { token, remote, applied: remote };
      if (local !== remote) { setThemeName(presentation.themeName); update({ contrast: presentation.contrast, reduceMotion: presentation.reduceMotion, fluidBackground: presentation.fluidBackground }); }
      return;
    }
    if (owner.syncing) return;
    if (tracked.current.applied !== local) {
      tracked.current.applied = local;
      void owner.savePresentation(JSON.parse(local)).catch(() => {});
      return;
    }
    if (tracked.current.remote !== remote) {
      tracked.current.remote = remote; tracked.current.applied = remote;
      if (local !== remote) { setThemeName(presentation.themeName); update({ contrast: presentation.contrast, reduceMotion: presentation.reduceMotion, fluidBackground: presentation.fluidBackground }); }
    }
  }, [owner, themeReady, local, remote, setThemeName, update]);
  return null;
}
