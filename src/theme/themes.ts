import { referencePalette } from './reference-palette';
export type ThemeName = 'obsidian' | 'midnight' | 'graphite' | 'ember' | 'aurora';

export type PowerTheme = {
  name: ThemeName;
  label: string;
  background: string;
  backgroundElevated: string;
  surface: string;
  surfaceLow: string;
  surfaceHigh: string;
  surfaceHighest: string;
  border: string;
  borderStrong: string;
  text: string;
  textSecondary: string;
  textMuted: string;
  accent: string;
  accentSecondary: string;
  accentSoft: string;
  success: string;
  warning: string;
  warningStrong: string;
  danger: string;
  stale: string;
  fluidA: string;
  fluidB: string;
  fluidC: string;
};

export const themeOrder: ThemeName[] = ['obsidian', 'midnight', 'graphite', 'ember', 'aurora'];
const labels: Record<ThemeName, string> = { obsidian: 'Obsidian', midnight: 'Midnight', graphite: 'Graphite', ember: 'Ember', aurora: 'Aurora' };
export const themes: Record<ThemeName, PowerTheme> = Object.fromEntries(
  themeOrder.map(name => [name, { name, label: labels[name], ...referencePalette(name) }]),
) as Record<ThemeName, PowerTheme>;
