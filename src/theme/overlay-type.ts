import { useFonts } from 'expo-font';
import type { TextStyle } from 'react-native';
import type { PowerTheme } from './themes';

const body = { fontFamily: 'Nodus-Medium', fontWeight: '500', fontSize: 16, lineHeight: 24 } satisfies TextStyle;
export const overlayType = {
  body: { regular: body, hint: { ...body, fontSize: 14, lineHeight: 20 } },
  label: { fontFamily: 'Nodus-Semibold', fontWeight: '600', fontSize: 16, lineHeight: 22 },
  title: { fontFamily: 'Nodus-Bold', fontWeight: '700', fontSize: 20, lineHeight: 26 },
} satisfies { body: { regular: TextStyle; hint: TextStyle }; label: TextStyle; title: TextStyle };

export function useOverlayFonts() {
  return useFonts({
    'Nodus-Medium': require('../../assets/fonts/Geist-Medium.ttf'),
    'Nodus-Semibold': require('../../assets/fonts/Geist-SemiBold.ttf'),
    'Nodus-Bold': require('../../assets/fonts/Geist-Bold.ttf'),
  });
}

function luminance(hex: string) {
  const channels = hex.slice(1, 7).match(/../g)?.map(v => parseInt(v, 16) / 255);
  if (!channels || channels.length !== 3 || channels.some(Number.isNaN)) return NaN;
  const linear = channels.map(v => v <= .04045 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4);
  return .2126 * linear[0] + .7152 * linear[1] + .0722 * linear[2];
}
export function contrastRatio(a: string, b: string) {
  const x = luminance(a), y = luminance(b);
  return (Math.max(x, y) + .05) / (Math.min(x, y) + .05);
}
export function overlayInk(theme: PowerTheme) {
  return {
    primary: theme.text,
    secondary: [theme.surface, theme.surfaceHigh].every(surface => contrastRatio(theme.textSecondary, surface) >= 4.5) ? theme.textSecondary : theme.text,
    action: contrastRatio(theme.background, theme.accent) >= 4.5 ? theme.background : '#07090C',
  };
}
