import { useCallback, useEffect, useId, useLayoutEffect, useRef, useState, useSyncExternalStore } from 'react';
import { Animated, Easing, Keyboard, Platform, useWindowDimensions } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { useReducedMotionPreference } from '@/components/power/use-reduced-motion';
import { overlayRegistry, type Bounds } from './overlay-model';

export function useOverlayBounds(margin: number): Bounds {
  const { width, height } = useWindowDimensions(), safe = useSafeAreaInsets();
  const [keyboardTop, setKeyboardTop] = useState<number | null>(null);
  const [visual, setVisual] = useState<{ x: number; y: number; width: number; height: number } | null>(null);
  useEffect(() => {
    const show = Keyboard.addListener('keyboardDidShow', e => setKeyboardTop(e.endCoordinates.screenY));
    const hide = Keyboard.addListener('keyboardDidHide', () => setKeyboardTop(null));
    const viewport = Platform.OS === 'web' ? window.visualViewport : null;
    const update = () => setVisual(viewport ? { x: viewport.offsetLeft, y: viewport.offsetTop, width: viewport.width, height: viewport.height } : null);
    update(); viewport?.addEventListener('resize', update); viewport?.addEventListener('scroll', update);
    return () => { show.remove(); hide.remove(); viewport?.removeEventListener('resize', update); viewport?.removeEventListener('scroll', update); };
  }, []);
  return {
    left: Math.max(safe.left, visual?.x ?? 0) + margin,
    top: Math.max(safe.top, visual?.y ?? 0) + margin,
    right: Math.min(width - safe.right, (visual?.x ?? 0) + (visual?.width ?? width)) - margin,
    bottom: Math.min(height - safe.bottom, keyboardTop ?? height, (visual?.y ?? 0) + (visual?.height ?? height)) - margin,
  };
}

const focusable = 'button, a[href], input, textarea, select, [tabindex]:not([tabindex="-1"])';
export function useOverlay({ visible, onClose, onClosed, busy = false, duration = 180 }: { visible: boolean; onClose: () => void; onClosed?: () => void; busy?: boolean; duration?: number }) {
  const id = useId(), active = useSyncExternalStore(overlayRegistry.subscribe, overlayRegistry.get, () => null);
  const reduced = useReducedMotionPreference();
  const [progress] = useState(() => new Animated.Value(0)), [present, setPresent] = useState(false);
  const callbacks = useRef({ onClose, onClosed, busy }), previousFocus = useRef<HTMLElement | null>(null), wasOwner = useRef(false);
  useLayoutEffect(() => { callbacks.current = { onClose, onClosed, busy }; });
  useLayoutEffect(() => {
    if (visible) {
      if (Platform.OS === 'web') previousFocus.current = document.activeElement instanceof HTMLElement ? document.activeElement : null;
      overlayRegistry.claim(id);
    } else overlayRegistry.release(id);
    return () => overlayRegistry.release(id);
  }, [id, visible]);
  const owner = active === id;
  if (visible && owner && !present) setPresent(true);
  useEffect(() => {
    if (visible && overlayRegistry.get() !== null && overlayRegistry.get() !== id) callbacks.current.onClose();
  }, [visible, active, owner]);
  useEffect(() => {
    const open = visible && owner;
    if (open) wasOwner.current = true;
    const animation = Animated.timing(progress, { toValue: open ? 1 : 0, duration: reduced ? 0 : duration, easing: Easing.bezier(.4, 0, .2, 1), useNativeDriver: Platform.OS !== 'web' });
    animation.start(({ finished }) => {
      if (!finished || open || !wasOwner.current) return;
      wasOwner.current = false; setPresent(false);
      if (Platform.OS === 'web' && overlayRegistry.get() === null && previousFocus.current?.isConnected) previousFocus.current.focus();
      callbacks.current.onClosed?.();
    });
    return () => animation.stop();
  }, [visible, owner, progress, reduced, duration]);
  const close = useCallback(() => { if (!callbacks.current.busy) callbacks.current.onClose(); }, []);
  const focus = useCallback(() => { if (Platform.OS === 'web') document.getElementById(id)?.focus(); }, [id]);
  useEffect(() => {
    if (!present || !owner || Platform.OS !== 'web') return;
    const key = (event: KeyboardEvent) => {
      const panel = document.getElementById(id); if (!panel) return;
      if (event.key === 'Escape') { event.preventDefault(); event.stopPropagation(); close(); }
      if (event.key !== 'Tab') return;
      const nodes = [...panel.querySelectorAll<HTMLElement>(focusable)].filter(n => !n.hasAttribute('disabled') && n.getAttribute('aria-disabled') !== 'true' && n.getClientRects().length);
      if (!nodes.length) { event.preventDefault(); panel.focus(); return; }
      const first = nodes[0], last = nodes[nodes.length - 1], current = document.activeElement;
      if (event.shiftKey && (current === first || current === panel) || !event.shiftKey && (current === last || current === panel)) { event.preventDefault(); (event.shiftKey ? last : first).focus(); }
    };
    document.addEventListener('keydown', key, true); return () => document.removeEventListener('keydown', key, true);
  }, [present, owner, id, close]);
  return { id, close, focus, progress, reduced, present: present && (owner || active === null), interactive: visible && owner };
}
