import AsyncStorage from '@react-native-async-storage/async-storage';
import { createContext, PropsWithChildren, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react';
import { PowerTheme, ThemeName, themeOrder, themes } from '@/theme/themes';
import { themeTokens } from './tokens';
import { useUIPreferences } from './ui-preferences';

const themeStorageKey = 'power-control.appearance.v1';
type ThemeContextValue = {
  themeName: ThemeName; theme: PowerTheme; themeReady: boolean; storageError: string | null;
  setThemeName: (name: ThemeName) => void;
  tokens: ReturnType<typeof themeTokens>;
};
const ThemeContext = createContext<ThemeContextValue | null>(null);

export function PowerThemeProvider({ children }: PropsWithChildren) {
  const { preferences } = useUIPreferences();
  const [themeName, updateThemeName] = useState<ThemeName>('obsidian');
  const [themeReady, setThemeReady] = useState(false);
  const [storageError, setStorageError] = useState<string | null>(null);
  const writes = useRef(Promise.resolve());
  useEffect(() => {
    let active = true;
    // Storage failure must not leave the app stuck behind its splash.
    const timeout = setTimeout(() => {
      if (!active) return;
      active = false;
      setStorageError('Appearance could not be restored.');
      setThemeReady(true);
    }, 1500);
    AsyncStorage.getItem(themeStorageKey)
      .then((saved) => {
        if (active && themeOrder.includes(saved as ThemeName)) updateThemeName(saved as ThemeName);
      })
      .catch(() => { if (active) setStorageError('Appearance could not be restored.'); })
      .finally(() => { clearTimeout(timeout); if (active) setThemeReady(true); });
    return () => { active = false; clearTimeout(timeout); };
  }, []);
  const setThemeName = useCallback((name: ThemeName) => {
    updateThemeName(name);
    // Preserve selection order when themes are changed quickly.
    writes.current = writes.current.then(() => AsyncStorage.setItem(themeStorageKey, name))
      .then(() => setStorageError(null))
      .catch(() => setStorageError('This theme is applied, but could not be saved.'));
  }, []);
  const darkenSurface = (hex: string, amount: number) => `#${hex.slice(1).match(/.{2}/g)!.map(channel => {
    const value = parseInt(channel, 16);
    return Math.round(value * (1 - amount)).toString(16).padStart(2, '0');
  }).join('')}`;
  const value = useMemo(
    () => {
      const base = themes[themeName];
      const theme = preferences.contrast === 'high' ? { ...base,
        background: { obsidian: '#020507', midnight: '#03040B', graphite: '#030405', ember: '#080402', aurora: '#020806' }[themeName],
        surface: darkenSurface(base.surface, .22), surfaceLow: darkenSurface(base.surfaceLow, .3),
        backgroundElevated: darkenSurface(base.backgroundElevated, .2),
        surfaceHigh: darkenSurface(base.surfaceHigh, .18), surfaceHighest: darkenSurface(base.surfaceHighest, .15),
        textSecondary: '#D4DEE8', textMuted: '#D4DEE8', accentSoft: `${base.accent}1F`,
      } : base;
      return { themeName, theme, tokens: themeTokens(themeName), themeReady, storageError, setThemeName };
    },
    [themeName, themeReady, storageError, setThemeName, preferences.contrast],
  );
  return <ThemeContext.Provider value={value}>{children}</ThemeContext.Provider>;
}
export function usePowerTheme() {
  const value = useContext(ThemeContext);
  if (!value) throw new Error('usePowerTheme must be used inside PowerThemeProvider');
  return value;
}
