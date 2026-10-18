import { forwardRef } from 'react';
import { Text as NativeText, type TextProps } from 'react-native';
import { tokens as t } from '@/theme/tokens';

export const Text = forwardRef<NativeText, TextProps>(function Text({ style, ...props }, ref) {
  return <NativeText {...props} ref={ref} style={[t.type.body, { color: t.color.text1, letterSpacing: 0 }, style]} />;
});
