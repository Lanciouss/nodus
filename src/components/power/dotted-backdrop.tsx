import { Platform, StyleSheet, View } from 'react-native';
import Svg, { Circle, Defs, Pattern, Rect } from 'react-native-svg';

import { usePowerTheme } from '@/theme/theme-context';

export function DottedBackdrop() {
  const { theme } = usePowerTheme();

  return (
    <View pointerEvents="none" style={StyleSheet.absoluteFill}>
      <Svg width="100%" height="100%" aria-hidden accessible={Platform.OS === 'web' ? undefined : false}>
        <Defs>
          <Pattern id="dot-grid" width="18" height="18" patternUnits="userSpaceOnUse">
            <Circle cx="2" cy="2" r="1.05" fill={theme.textMuted} opacity={0.27} />
          </Pattern>
        </Defs>
        <Rect width="100%" height="100%" fill="url(#dot-grid)" />
      </Svg>
    </View>
  );
}
