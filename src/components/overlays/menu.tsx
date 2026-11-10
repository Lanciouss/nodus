import { useEffect, useLayoutEffect, useRef, useState } from 'react';
import { Animated, Easing, Modal as NativeModal, PanResponder, Platform, Pressable, ScrollView, Text, View } from 'react-native';
import { UiIcon } from '@/components/power/ui-icon';
import { keyboardFocusVisible } from '@/components/power/focus-visible';
import { usePowerTheme } from '@/theme/theme-context';
import { overlayInk, overlayType, useOverlayFonts } from '@/theme/overlay-type';
import { menuHeight, placeMenu, type MenuAnchor, type MenuConfig, type Rect } from './overlay-model';
import { useOverlay, useOverlayBounds } from './overlay-runtime';

export function Menu({ visible, anchor, items, label, onClose, onClosed, placement = 'auto' }: {
  visible: boolean; anchor: MenuAnchor; items: MenuConfig; label: string; onClose: () => void; onClosed?: () => void; placement?: 'auto' | 'above';
}) {
  const { theme } = usePowerTheme(), ink = overlayInk(theme), [fonts, fontError] = useOverlayFonts();
  const bounds = useOverlayBounds(16), [rect, setRect] = useState<Rect | null>(null), [path, setPath] = useState<string[]>([]), [direction, setDirection] = useState(1), [focused, setFocused] = useState<string | null>(null);
  const pending = useRef<(() => void) | null>(null), alive = useRef(false), scrollTop = useRef(0), frame = useRef<number | null>(null);
  const [pageProgress] = useState(() => new Animated.Value(1));
  const overlay = useOverlay({ visible, onClose, duration: 150, onClosed: () => { const action = pending.current; pending.current = null; if (alive.current) setPath([]); onClosed?.(); if (alive.current) action?.(); } });
  const close = () => { pending.current = null; overlay.close(); };
  const closeRef = useRef(close); useLayoutEffect(() => { closeRef.current = close; });
  useEffect(() => { alive.current = true; return () => { alive.current = false; pending.current = null; }; }, []);
  useLayoutEffect(() => {
    if (!visible) return;
    let live = true;
    const measure = () => anchor.current?.measureInWindow((x, y, width, height) => {
      if (!live) return;
      if (width <= 0 || height <= 0) { closeRef.current(); return; }
      setRect({ x, y, width, height });
    });
    const schedule = () => { if (frame.current !== null) cancelAnimationFrame(frame.current); frame.current = requestAnimationFrame(measure); };
    if (!anchor.current) closeRef.current(); else measure();
    if (Platform.OS === 'web') window.addEventListener('scroll', schedule, true);
    return () => { live = false; if (Platform.OS === 'web') window.removeEventListener('scroll', schedule, true); if (frame.current !== null) cancelAnimationFrame(frame.current); };
  }, [visible, anchor, bounds.left, bounds.top, bounds.right, bounds.bottom]);
  let rows = items, parent = '';
  for (const id of path) { const item = rows.find(row => row.id === id); if (!item?.children) break; parent = item.label; rows = item.children; }
  const pageKey = path.join('/');
  useEffect(() => {
    pageProgress.setValue(overlay.reduced ? 1 : 0);
    const motion = Animated.timing(pageProgress, { toValue: 1, duration: overlay.reduced ? 0 : 150, easing: Easing.bezier(.4, 0, .2, 1), useNativeDriver: Platform.OS !== 'web' });
    motion.start(); return () => motion.stop();
  }, [pageKey, path.length, pageProgress, overlay.reduced]);
  const [pan] = useState(() => PanResponder.create({ onMoveShouldSetPanResponder: (_, gesture) => scrollTop.current <= 0 && gesture.dy > 12 && gesture.dy > Math.abs(gesture.dx), onPanResponderRelease: (_, gesture) => { if (gesture.dy > 48) closeRef.current(); } }));
  if (!overlay.present || !rect || !fonts && !fontError) return null;
  const box = placeMenu(rect, bounds, menuHeight(rows, path.length > 0), placement);
  const focusRows = (key: string) => {
    if (Platform.OS !== 'web' || !['ArrowDown', 'ArrowUp', 'Home', 'End'].includes(key)) return false;
    const nodes = [...(document.getElementById(overlay.id)?.querySelectorAll<HTMLElement>('[role^="menuitem"]') ?? [])].filter(node => node.getAttribute('aria-disabled') !== 'true');
    if (!nodes.length) return true;
    const current = nodes.indexOf(document.activeElement as HTMLElement), next = key === 'Home' ? 0 : key === 'End' ? nodes.length - 1 : key === 'ArrowDown' ? (current + 1) % nodes.length : (current <= 0 ? nodes.length : current) - 1;
    nodes[next]?.focus(); return true;
  };
  const fallback = fontError ? { fontFamily: Platform.OS === 'ios' ? 'System' : Platform.OS === 'android' ? 'sans-serif' : 'system-ui' } : undefined;
  return <NativeModal visible transparent animationType="none" onRequestClose={close} onShow={overlay.focus}>
    <Animated.View style={{ position: 'absolute', inset: 0, opacity: overlay.progress }}><Pressable accessibilityRole="button" accessibilityLabel={`Close ${label}`} onPress={close} style={{ flex: 1, backgroundColor: '#00000073' }} /></Animated.View>
    <Animated.View nativeID={overlay.id} accessibilityRole="menu" accessibilityLabel={parent || label} accessibilityViewIsModal tabIndex={-1} pointerEvents={overlay.interactive ? 'auto' : 'none'} {...pan.panHandlers}
      {...(Platform.OS === 'web' ? { onKeyDown: (event: KeyboardEvent) => { if (focusRows(event.key)) event.preventDefault(); } } : {})}
      style={{ position: 'absolute', left: box.left, top: box.top, width: box.width, height: box.height, borderRadius: 16, padding: 6, overflow: 'hidden', backgroundColor: theme.surface, borderColor: theme.border, borderWidth: 1, boxShadow: '0 12px 36px #00000066', opacity: overlay.progress, transform: [{ scale: overlay.reduced ? 1 : overlay.progress.interpolate({ inputRange: [0, 1], outputRange: [.98, 1] }) }] }}>
      <ScrollView keyboardShouldPersistTaps="handled" onScroll={event => { scrollTop.current = event.nativeEvent.contentOffset.y; }} scrollEventThrottle={32} showsVerticalScrollIndicator={false}>
        <Animated.View style={{ opacity: pageProgress, transform: [{ translateX: overlay.reduced ? 0 : pageProgress.interpolate({ inputRange: [0, 1], outputRange: [8 * direction, 0] }) }] }}>
          {path.length ? <Pressable accessibilityRole="menuitem" accessibilityLabel={`Back to ${parent}`} onFocus={() => setFocused(keyboardFocusVisible() ? '$back' : null)} onBlur={() => setFocused(null)} onPress={() => { setDirection(-1); setPath(path.slice(0, -1)); }} style={({ pressed, hovered }) => ({ height: 44, paddingHorizontal: 12, borderRadius: 10, borderWidth: 1, borderColor: focused === '$back' ? theme.text : 'transparent', flexDirection: 'row', alignItems: 'center', gap: 12, backgroundColor: pressed || hovered ? theme.surfaceHigh : 'transparent', cursor: 'pointer' })}><UiIcon name="back" size={18} color={ink.primary} /><Text numberOfLines={1} style={[overlayType.label, fallback, { color: ink.primary, flex: 1 }]}>{parent}</Text></Pressable> : null}
          {rows.map((item, index) => <View key={item.id}>
            {index > 0 && item.group !== rows[index - 1].group ? <View style={{ height: 1, marginVertical: 6, marginHorizontal: 8, backgroundColor: theme.border }} /> : null}
            <Pressable accessibilityRole={item.checked !== undefined ? 'checkbox' : 'menuitem'}
              // Native's Role union omits this valid web ARIA role.
              {...(Platform.OS === 'web' ? { role: (item.checked !== undefined ? 'menuitemcheckbox' : 'menuitem') as 'menuitem' } : {})}
              accessibilityLabel={item.label} accessibilityState={{ disabled: !!item.disabled, ...(item.checked !== undefined ? { checked: item.checked } : {}) }} aria-haspopup={item.children ? 'menu' : undefined} onFocus={() => setFocused(keyboardFocusVisible() ? item.id : null)} onBlur={() => setFocused(null)}
              disabled={item.disabled} onPress={() => {
                if (item.children) { setDirection(1); setPath([...path, item.id]); }
                else if (item.closeOnSelect === false || item.checked !== undefined && item.closeOnSelect !== true) item.onSelect();
                else { pending.current = item.onSelect; onClose(); }
              }} style={({ pressed, hovered }) => ({ height: 44, borderRadius: 10, borderWidth: 1, borderColor: focused === item.id ? theme.text : 'transparent', paddingHorizontal: 12, flexDirection: 'row', alignItems: 'center', gap: 12, backgroundColor: !item.disabled && (pressed || hovered) ? theme.surfaceHigh : 'transparent', cursor: item.disabled ? 'auto' : 'pointer' })}>
              {item.icon ? <UiIcon name={item.icon} size={20} color={ink.secondary} /> : null}
              <Text numberOfLines={1} style={[overlayType.body.regular, fallback, { color: item.disabled ? ink.secondary : ink.primary, flex: 1, minWidth: 0 }]}>{item.label}</Text>
              {item.hint ? <Text numberOfLines={1} style={[overlayType.body.hint, fallback, { color: ink.secondary, maxWidth: 64 }]}>{item.hint}</Text> : null}
              {item.children ? <UiIcon name="next" size={16} color={ink.secondary} /> : item.checked ? <UiIcon name="check" size={18} color={theme.accent} /> : null}
            </Pressable>
          </View>)}
        </Animated.View>
      </ScrollView>
    </Animated.View>
  </NativeModal>;
}
