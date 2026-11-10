import { type PropsWithChildren, useState } from 'react';
import { ActivityIndicator, Animated, Modal as NativeModal, Platform, Pressable, ScrollView, Text, View } from 'react-native';
import { UiIcon } from '@/components/power/ui-icon';
import { usePowerTheme } from '@/theme/theme-context';
import { overlayInk, overlayType, useOverlayFonts } from '@/theme/overlay-type';
import { useOverlay, useOverlayBounds } from './overlay-runtime';

type Action = { label: string; onPress: () => void; disabled?: boolean; loading?: boolean };
const noActions: readonly Action[] = [];
export function Modal({ visible, title, children, onClose, onClosed, busy = false, primaryAction, secondaryActions = noActions }: PropsWithChildren<{
  visible: boolean; title: string; onClose: () => void; onClosed?: () => void; busy?: boolean; primaryAction?: Action; secondaryActions?: readonly Action[];
}>) {
  const { theme } = usePowerTheme(), ink = overlayInk(theme), [fonts, fontError] = useOverlayFonts();
  const overlay = useOverlay({ visible, onClose, onClosed, busy }), bounds = useOverlayBounds(20);
  const [retained, setRetained] = useState({ title, children, primaryAction, secondaryActions });
  if (visible && (retained.title !== title || retained.children !== children || retained.primaryAction !== primaryAction || retained.secondaryActions !== secondaryActions)) setRetained({ title, children, primaryAction, secondaryActions });
  const content = visible ? { title, children, primaryAction, secondaryActions } : retained;
  if (!overlay.present || !fonts && !fontError) return null;
  const width = Math.max(0, Math.min(340, bounds.right - bounds.left)), availableHeight = Math.max(0, bounds.bottom - bounds.top);
  const fallback = fontError ? { fontFamily: Platform.OS === 'ios' ? 'System' : Platform.OS === 'android' ? 'sans-serif' : 'system-ui' } : undefined;
  return <NativeModal visible transparent animationType="none" onRequestClose={overlay.close} onShow={overlay.focus}>
    <Animated.View style={{ position: 'absolute', inset: 0, opacity: overlay.progress }}><Pressable accessibilityRole="button" accessibilityLabel={`Close ${content.title}`} disabled={busy} onPress={overlay.close} style={{ flex: 1, backgroundColor: '#00000099' }} /></Animated.View>
    <View pointerEvents="box-none" style={{ position: 'absolute', left: bounds.left, right: 0, top: bounds.top, width: bounds.right - bounds.left, height: availableHeight, alignItems: 'center', justifyContent: 'center' }}>
      <Animated.View nativeID={overlay.id} role="dialog" accessibilityLabel={content.title} accessibilityViewIsModal tabIndex={-1} pointerEvents={overlay.interactive ? 'auto' : 'none'}
        style={{ width, maxHeight: availableHeight * .8, borderRadius: 24, backgroundColor: theme.surface, overflow: 'hidden', boxShadow: '0 16px 40px #00000080', opacity: overlay.progress, transform: [{ scale: overlay.reduced ? 1 : overlay.progress.interpolate({ inputRange: [0, 1], outputRange: [.97, 1] }) }] }}>
        <View style={{ flexDirection: 'row', alignItems: 'center', gap: 12, padding: 16, paddingBottom: 12, flexShrink: 0 }}>
          <Text accessibilityRole="header" aria-level={2} style={[overlayType.title, fallback, { color: ink.primary, flex: 1 }]}>{content.title}</Text>
          <Pressable accessibilityRole="button" accessibilityLabel="Close dialog" disabled={busy} accessibilityState={{ disabled: busy }} onPress={overlay.close} style={{ width: 44, height: 44, alignItems: 'center', justifyContent: 'center', cursor: busy ? 'auto' : 'pointer' }}>
            {({ pressed, hovered }) => <View style={{ width: 36, height: 36, borderRadius: 18, alignItems: 'center', justifyContent: 'center', backgroundColor: pressed || hovered ? theme.surfaceHigh : theme.surfaceLow }}><UiIcon name="close" color={ink.secondary} size={20} /></View>}
          </Pressable>
        </View>
        <ScrollView keyboardShouldPersistTaps="handled" showsVerticalScrollIndicator={false} style={{ flexShrink: 1, minHeight: 0 }} contentContainerStyle={{ paddingHorizontal: 16, paddingBottom: 16, gap: 16 }}>{content.children}</ScrollView>
        {content.primaryAction || content.secondaryActions.length ? <View style={{ gap: 8, padding: 16, paddingTop: 0, flexShrink: 0 }}>
          {[...(content.primaryAction ? [content.primaryAction] : []), ...content.secondaryActions].map((action, index) => {
            const primary = !!content.primaryAction && index === 0, disabled = busy || action.disabled || action.loading;
            return <Pressable key={`${index}:${action.label}`} accessibilityRole="button" accessibilityLabel={action.label} accessibilityState={{ disabled: !!disabled, busy: !!action.loading }} disabled={disabled} onPress={action.onPress}
              style={({ pressed, hovered }) => ({ height: 44, borderRadius: 12, flexDirection: 'row', gap: 8, alignItems: 'center', justifyContent: 'center', backgroundColor: primary ? theme.accent : pressed || hovered ? theme.surfaceHigh : theme.surfaceLow, cursor: disabled ? 'auto' : 'pointer', transform: [{ scale: pressed ? .985 : 1 }] })}>
              {action.loading ? <ActivityIndicator color={primary ? ink.action : ink.primary} /> : null}<Text numberOfLines={1} style={[overlayType.label, fallback, { color: primary ? ink.action : ink.primary }]}>{action.label}</Text>
            </Pressable>;
          })}
        </View> : null}
      </Animated.View>
    </View>
  </NativeModal>;
}
