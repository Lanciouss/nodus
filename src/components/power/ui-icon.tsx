import Svg, { Path } from 'react-native-svg';
import { Platform } from 'react-native';
import { tokens as t } from '@/theme/tokens';

const paths = {
  pause: 'M8 5v14 M16 5v14',
  waves: 'M2 6q3-3 6 0t6 0t6 0 M2 12q3-3 6 0t6 0t6 0 M2 18q3-3 6 0t6 0t6 0',
  info: 'M12 11v6 M12 7h.01 M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0',
  refresh: 'M20 4v5h-5 M4 20v-5h5 M5 8a8 8 0 0 1 13-3l2 4 M4 15l2 4a8 8 0 0 0 13-3',
  appearance: 'M12 3a9 9 0 1 0 0 18V3 M12 3a9 9 0 0 1 0 18 M12 8v8',
  phone: 'M8 3h8a1 1 0 0 1 1 1v16a1 1 0 0 1-1 1H8a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1 M11 18h2',
  server: 'M4 3h16v7H4z M4 14h16v7H4z M7 6h1 M7 17h1 M12 6h5 M12 17h5',
  wake: 'M12 2v3 M12 19v3 M2 12h3 M19 12h3 M5 5l2 2 M17 17l2 2 M5 19l2-2 M17 7l2-2 M16 12a4 4 0 1 1-8 0 4 4 0 0 1 8 0',
  terminal: 'M5 7l5 5-5 5 M13 17h6',
  chat: 'M5 4h14a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H9l-6 4V6a2 2 0 0 1 2-2 M7 9h10 M7 13h6',
  plus: 'M12 5v14 M5 12h14',
  close: 'M6 6l12 12 M6 18L18 6',
  expand: 'M8 3H3v5 M16 3h5v5 M3 16v5h5 M21 16v5h-5',
  settings: 'M4 7h16 M4 17h16 M8 4v6 M16 14v6',
  power: 'M12 3v9 M7 5a8 8 0 1 0 10 0',

  next: 'M9 6l6 6-6 6',
  back: 'M15 6l-6 6 6 6',
  down: 'M6 9l6 6 6-6',
  up: 'M6 15l6-6 6 6',
  check: 'M5 12l4 4L19 6',
  devices: 'M3 4h18v12H3z M8 20h8 M12 16v4',
  schedule: 'M12 8v4l3 2 M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0',
};
export function UiIcon({ name, color, size = t.size.icon }: { name: keyof typeof paths; color: string; size?: number }) {
  return <Svg width={size} height={size} viewBox="0 0 24 24" aria-hidden accessible={Platform.OS === 'web' ? undefined : false}>
    <Path d={paths[name]} fill="none" stroke={color} strokeWidth={t.size.stroke} strokeLinecap="round" strokeLinejoin="round" />
  </Svg>;
}
