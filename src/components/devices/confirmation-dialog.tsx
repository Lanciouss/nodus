import { PropsWithChildren, useEffect, useRef, useState, type ReactNode } from 'react';
import { Animated, Easing, Platform, Modal, Pressable, ScrollView, View, useWindowDimensions } from 'react-native';
import { UiIcon } from '@/components/power/ui-icon';
import { usePowerTheme } from '@/theme/theme-context';
import { useReducedMotionPreference } from '@/components/power/use-reduced-motion';
import { Copy, Heading } from './settings-ui';
import { material } from '@/components/workspace/material';
import { tokens as t } from '@/theme/tokens';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { useContentEntry } from '@/components/power/content-entry';

export function ConfirmationDialog({ children, onClose, onClosed, busy = false, visible = true, editor = false, compact = false, title, subtitle, footer }: PropsWithChildren<{ onClose: () => void; onClosed?: () => void; busy?: boolean; visible?: boolean; editor?: boolean; compact?: boolean; title?: string; subtitle?: string; footer?: ReactNode }>) {
  const { theme } = usePowerTheme();
  const reduced = useReducedMotionPreference();
  const insets = useSafeAreaInsets();
  const { width, height } = useWindowDimensions();
  const desktop = Platform.OS === 'web' && width >= 768;
  const panelHeight = Math.max(240, height - 48);
  const [present, setPresent] = useState(visible);
  const [progress] = useState(() => new Animated.Value(0));
  const closed = useRef(onClosed);
  useEffect(() => { closed.current = onClosed; }, [onClosed]);
  const [retained, setRetained] = useState({ children, title, subtitle, footer });
  if (visible && (!present || retained.children !== children || retained.title !== title || retained.subtitle !== subtitle || retained.footer !== footer)) {
    if (!present) setPresent(true);
    setRetained({ children, title, subtitle, footer });
  }
  const content = visible ? children : retained.children;
  const panelTitle = visible ? title : retained.title;
  const panelSubtitle = visible ? subtitle : retained.subtitle;
  const actions = visible ? footer : retained.footer;
  const entry = useContentEntry(panelTitle ?? '', visible && present, { animateOnActivation: false });
  useEffect(() => {
    if (!visible || Platform.OS !== 'web') return;
    const panel = document.getElementById(editor ? 'editor-panel' : 'confirmation-panel');
    if (panel && (!panel.contains(document.activeElement) || !document.activeElement?.getClientRects().length)) panel.focus();
  }, [children, visible, editor]);
  useEffect(() => {
    const animation = Animated.timing(progress, { toValue: visible ? 1 : 0, duration: reduced ? 0 : visible ? 260 : 160, easing: visible ? Easing.bezier(.22, 1, .36, 1) : Easing.bezier(.4, 0, 1, 1), useNativeDriver: Platform.OS !== 'web' });
    animation.start(({ finished }) => { if (finished && !visible) { setPresent(false); closed.current?.(); } });
    return () => animation.stop();
  }, [visible, reduced, progress]);
  return <Modal visible={present} transparent animationType="none" onShow={() => {
      if (Platform.OS === 'web') document.getElementById(editor ? 'editor-panel' : 'confirmation-panel')?.focus();
    }} onRequestClose={() => { if (!busy) onClose(); }}>
    <View style={{ flex: 1, justifyContent: editor || desktop ? 'center' : 'flex-end', padding: desktop ? t.space.xl : t.space.md, paddingBottom: desktop ? t.space.xl : Math.max(t.space.md, insets.bottom + t.space.sm) }}>
      <Animated.View pointerEvents="none" style={{ position: 'absolute', top: 0, bottom: 0, left: 0, right: 0, backgroundColor: t.paint.c000000b3, opacity: progress }} />
      <Animated.View nativeID={editor ? 'editor-panel' : 'confirmation-panel'} tabIndex={-1} role="dialog" accessibilityLabel={panelTitle ?? (editor ? 'Edit device settings' : 'Nodus confirmation')} accessibilityViewIsModal pointerEvents={visible ? 'auto' : 'none'} style={{ width: '100%', maxWidth: desktop ? 600 : editor ? 560 : 460, height: editor && !compact && !desktop ? '92%' : undefined, maxHeight: desktop ? panelHeight : '92%', alignSelf: 'center', opacity: progress,
        transform: [{ translateY: reduced ? 0 : progress.interpolate({ inputRange: [0, 1], outputRange: [24, 0] }) }, { scale: reduced ? 1 : progress.interpolate({ inputRange: [0, 1], outputRange: [.99, 1] }) }] }}>
        <View ref={entry} style={{ ...material(theme, 'sheet'), flex: editor && !compact && !desktop ? 1 : undefined, flexShrink: 1, minHeight: 0, maxHeight: desktop ? panelHeight : '100%', borderWidth: 1, borderRadius: t.radius.sheet, overflow: 'hidden' }}>
          <DialogClose title={panelTitle} subtitle={panelSubtitle} busy={busy} onClose={onClose} />
          {editor ? content : <ScrollView showsVerticalScrollIndicator={false} style={{ minHeight: 0, flexShrink: 1 }} keyboardShouldPersistTaps="handled" contentContainerStyle={{ padding: desktop ? t.space.xl : t.space.lg, gap: t.space.xl }}>{content}</ScrollView>}
          {actions ? <View style={{ padding: t.space.lg, paddingTop: t.space.md, gap: t.space.sm, borderTopWidth: 1, borderColor: theme.border, flexShrink: 0 }}>{actions}</View> : null}
        </View>
      </Animated.View>
    </View>
  </Modal>;
}

function DialogClose({ busy, onClose, title, subtitle }: { busy: boolean; onClose: () => void; title?: string; subtitle?: string }) {
  const { theme } = usePowerTheme();
  return <View style={{ flexDirection: 'row', alignItems: 'center', padding: t.space.lg, paddingVertical: t.space.md, borderBottomWidth: 1, borderColor: theme.border, gap: t.space.md, flexShrink: 0 }}>
    <View style={{ flex: 1, minWidth: 0, gap: t.space.xs }}>{title ? <Heading small align="left">{title}</Heading> : null}{subtitle ? <Copy>{subtitle}</Copy> : null}</View>
    <Pressable accessibilityRole="button" accessibilityLabel="Close dialog" disabled={busy} accessibilityState={{ disabled: busy }} onPress={onClose}
    style={({ pressed }) => ({ ...material(theme), cursor: 'pointer', width: 44, height: 44, flexShrink: 0, borderWidth: t.size.controlBorder, borderRadius: t.radius.input, alignItems: 'center', justifyContent: 'center', opacity: busy ? .5 : 1, transform: [{ scale: pressed ? .985 : 1 }] })}>
    <UiIcon name="close" color={theme.textSecondary} />
  </Pressable></View>;
}
