import type { PowerTheme, ThemeName } from './themes';
import { typography } from './typography';

export const palette = {
  obsidian: { bg0: '#07090C', bg1: '#0E1318', bg2: '#151B22', bg3: '#1C242D', accent: '#35D4E0', accentDeep: '#0F4C5C' },
  midnight: { bg0: '#070914', bg1: '#0E1220', bg2: '#151A2C', bg3: '#1C2238', accent: '#8A95FF', accentDeep: '#232A6B' },
  graphite: { bg0: '#0B0C0E', bg1: '#131518', bg2: '#1B1D21', bg3: '#23262B', accent: '#E6E8EB', accentDeep: '#3A3F47' },
  ember: { bg0: '#0D0907', bg1: '#16100D', bg2: '#1F1713', bg3: '#281E19', accent: '#F2A33A', accentDeep: '#6B3A0E' },
  aurora: { bg0: '#06100E', bg1: '#0C1916', bg2: '#12231F', bg3: '#182E29', accent: '#43E0BF', accentDeep: '#0C5A4A' },
} as const;

export const tokens = {
  color: { text1: '#F2F5F7', text2: '#AFBDCA', text3: '#81909F', champagne: '#E8D3A2',
    online: '#4ADE80', asleep: '#6F86A8', waking: '#F5B94A', shutdown: '#FB923C', restarting: '#A78BFA',
    unavailable: '#7A8594', destructive: '#F0524D', errorText: '#FF8A84', white: '#FFFFFF', black: '#000000',
    rimTop: '#FFFFFF0D', rimBottom: '#FFFFFF08', divider: '#FFFFFF08', shadow: '#00000073', scrim: '#00000080',
    terminal: '#05070A', transparent: 'transparent' },
  space: { none: 0, xxs: 2, xs: 4, sm: 8, md: 12, lg: 16, xl: 20, xxl: 24, section: 28, xxxl: 32, huge: 40, giant: 56 },
  radius: { chip: 8, input: 12, button: 16, card: 20, sheet: 28, pill: 999 },
  size: { stroke: 1.75, rim: 1, controlBorder: 1, hit: 44, icon: 24, iconChip: 40, button: 52, row: 64, deviceRow: 76, dock: 64,
    appNode: 48, deviceNode: 64, hubNode: 80, heroNode: 88, actionNode: 52, labelWidth: 128, sheetMax: 460, pageMax: 760 },
  type: {
    display: { fontFamily: typography.emphasis, fontSize: 40, lineHeight: 44, letterSpacing: -1 },
    largeTitle: { fontFamily: typography.emphasis, fontSize: 34, lineHeight: 38, letterSpacing: -.8 },
    title1: { fontFamily: typography.emphasis, fontSize: 28, lineHeight: 32, letterSpacing: -.5 },
    title2: { fontFamily: typography.emphasis, fontSize: 22, lineHeight: 28, letterSpacing: -.3 },
    headline: { fontFamily: typography.emphasis, fontSize: 17, lineHeight: 22, letterSpacing: -.1 },
    body: { fontFamily: typography.body, fontSize: 16, lineHeight: 24 },
    callout: { fontFamily: typography.emphasis, fontSize: 14, lineHeight: 20 },
    subhead: { fontFamily: typography.body, fontSize: 14, lineHeight: 20 },
    caption: { fontFamily: typography.body, fontSize: 13, lineHeight: 18, letterSpacing: 0 },
    overline: { fontFamily: typography.emphasis, fontSize: 11, lineHeight: 14, letterSpacing: 1.2 },
    mono: { fontFamily: typography.mono, fontSize: 13, lineHeight: 20, fontVariant: ['tabular-nums'] as ('tabular-nums')[] },
  },
  motion: { duration: { off: 0, instant: 90, fast: 160, base: 240, slow: 380, ambient: 2400, ambientNear: 7200, ambientMid: 8800, ambientFar: 9800, pending: 1250, orbit: 120000, logoDraw: 850, logoArrival: 420, flow: 1800, intro: 600, ripple: 1100 },
    easing: { standard: [.2, 0, 0, 1], emphasized: [.16, 1, .3, 1] },
    spring: { snappy: { damping: 20, stiffness: 300, mass: .8 }, smooth: { damping: 22, stiffness: 180, mass: 1 }, bouncy: { damping: 14, stiffness: 220, mass: .9 } } },
  paint: {
  "c101113": "#101113",
  "c3c9ffe": "#3C9FFE",
  "c0274df": "#0274DF",
  "c208aef": "#208AEF",
  "c000000b3": "#000000B3",
  "ctransparent": "transparent",
  "c3c87f7": "#3c87f7",
  "c000000": "#000000",
  "cffffff": "#ffffff",
  "cf0f0f3": "#F0F0F3",
  "ce0e1e6": "#E0E1E6",
  "c60646c": "#60646C",
  "c212225": "#212225",
  "c2e3135": "#2E3135",
  "cb0b4ba": "#B0B4BA"
},
  shadowValues: {
  "n0_8": 0.8,
  "n14": 14,
  "n7": 7,
  "n0_9": 0.9
},
  shadow: {
    surface: (text: string, floating: boolean) => `inset 0 1px 0 ${text}03, ${floating ? '0 16px 40px #0000008C' : '0 4px 14px #00000024'}`,
    lens: (ink: string) => `0 6px 18px #00000038, 0 0 22px ${ink}0C`,
    ring: (color: string) => `inset 0 0 0 1px ${color}`,
  },
  effect: { blur: 40, fontScaleMax: 1.3, pressScale: .97, glassFilter: 'var(--material-blur, blur(16px) saturate(1.12))' },
} as const;

export function themeTokens(name: ThemeName) {
  const colors = palette[name];
  return { ...tokens, colors: { ...colors, accentSoft: `${colors.accent}1F`, accentLine: `${colors.accent}B3`, accentGlow: `${colors.accent}59` } };
}

export function premiumPalette(name: ThemeName): Partial<PowerTheme> {
  const c = palette[name];
  return { background: c.bg0, backgroundElevated: c.bg2, surface: c.bg1, surfaceLow: c.bg1, surfaceHigh: c.bg3, surfaceHighest: c.bg3,
    border: tokens.color.rimBottom, borderStrong: tokens.color.rimTop, text: tokens.color.text1, textSecondary: tokens.color.text2,
    textMuted: tokens.color.text2, accent: c.accent, accentSecondary: c.accentDeep, accentSoft: `${c.accent}1F`,
    success: tokens.color.online, warning: tokens.color.waking, warningStrong: tokens.color.shutdown,
    danger: tokens.color.errorText, stale: tokens.color.unavailable, fluidA: c.accent, fluidB: c.accentDeep, fluidC: c.accent };
}
