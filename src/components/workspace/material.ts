import { tokens as designTokens } from '@/theme/tokens';
import { Platform, type ViewStyle } from 'react-native';
import type { PowerTheme } from '@/theme/themes';

type WebMaterial = ViewStyle & {
  backdropFilter?: string;
  WebkitBackdropFilter?: string;
  backgroundImage?: string;
  '--glass-solid'?: string;
  '--glass-edge'?: string;
};

export function material(theme: PowerTheme, weight: 'control' | 'chrome' | 'sheet' | 'row' = 'control'): WebMaterial {
  const floating = weight === 'chrome' || weight === 'sheet';
  return {
    backgroundColor: floating && Platform.OS === 'web' ? `${theme.surface}${weight === 'sheet' ? 'F2' : 'D9'}` : theme.surface,
    borderColor: theme.border,
    ...(Platform.OS === 'web' ? {
      '--glass-solid': theme.surface,
      '--glass-edge': theme.text,
      backgroundImage: `linear-gradient(125deg, ${theme.accent}${weight === 'row' ? '10' : '18'}, transparent 55%), linear-gradient(165deg, ${theme.text}08, transparent 65%)`,
      boxShadow: designTokens.shadow.surface(theme.text, floating),
      ...(floating ? { backdropFilter: designTokens.effect.glassFilter, WebkitBackdropFilter: designTokens.effect.glassFilter } : {}),
    } : {}),
  };
}
