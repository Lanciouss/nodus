import type { PowerTheme, ThemeName } from './themes';
import { premiumPalette } from './tokens';

export function referencePalette(name: ThemeName): Partial<PowerTheme> {
  return premiumPalette(name);
}
