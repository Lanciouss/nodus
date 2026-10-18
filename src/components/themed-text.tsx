import { Text } from '@/components/premium/text';
import { tokens as designTokens } from '@/theme/tokens';
import { Platform, StyleSheet, type TextProps } from 'react-native';

import { Fonts, ThemeColor } from '@/constants/theme';
import { useTheme } from '@/hooks/use-theme';

export type ThemedTextProps = TextProps & {
  type?: 'default' | 'title' | 'small' | 'smallBold' | 'subtitle' | 'link' | 'linkPrimary' | 'code';
  themeColor?: ThemeColor;
};

export function ThemedText({ style, type = 'default', themeColor, ...rest }: ThemedTextProps) {
  const theme = useTheme();

  return (
    <Text
      style={[
        { color: theme[themeColor ?? 'text'] },
        type === 'default' && styles.default,
        type === 'title' && styles.title,
        type === 'small' && styles.small,
        type === 'smallBold' && styles.smallBold,
        type === 'subtitle' && styles.subtitle,
        type === 'link' && styles.link,
        type === 'linkPrimary' && styles.linkPrimary,
        type === 'code' && styles.code,
        style,
      ]}
      {...rest}
    />
  );
}

const styles = StyleSheet.create({
  small: {
    fontSize: designTokens.type.callout.fontSize,
    lineHeight: designTokens.type.callout.lineHeight,
    fontWeight: 500,
  },
  smallBold: {
    fontSize: designTokens.type.callout.fontSize,
    lineHeight: designTokens.type.callout.lineHeight,
    fontWeight: 700,
  },
  default: {
    fontSize: designTokens.type.body.fontSize,
    lineHeight: designTokens.type.body.lineHeight,
    fontWeight: 500,
  },
  title: {
    fontSize: designTokens.type.display.fontSize,
    fontWeight: 600,
    lineHeight: designTokens.type.display.lineHeight,
  },
  subtitle: {
    fontSize: designTokens.type.largeTitle.fontSize,
    lineHeight: designTokens.type.display.lineHeight,
    fontWeight: 600,
  },
  link: {
    lineHeight: designTokens.type.title2.lineHeight,
    fontSize: designTokens.type.callout.fontSize,
  },
  linkPrimary: {
    lineHeight: designTokens.type.title2.lineHeight,
    fontSize: designTokens.type.callout.fontSize,
    color: designTokens.paint.c3c87f7,
  },
  code: {
    fontFamily: Fonts.mono,
    fontWeight: Platform.select({ android: 700 }) ?? 500,
    fontSize: designTokens.type.caption.fontSize,
  },
});
