import { useEffect, useLayoutEffect, useState, type PropsWithChildren, type MouseEvent, type CSSProperties } from 'react';
import { createPortal } from 'react-dom';
import { usePowerTheme } from '@/theme/theme-context';
import './morphing-page-transition.css';

type Box = { x: number; y: number; width: number; height: number };
type Origin = { box: Box; radius: number; label: string; from: string; width: number; height: number; at: number };
type Morph = { origin: Origin; target: Box; reverse: boolean; id: number };
let pending: Origin | null = null, previous: (Origin & { destination: string }) | null = null, sequence = 0;
const listeners = new Set<(value: Morph | null) => void>();
const reduced = () => document.documentElement.dataset.reduceMotion === 'true' || window.matchMedia('(prefers-reduced-motion: reduce)').matches;
export function morphTransform(source: Box, target: Box) {
  return `translate(${source.x - target.x}px, ${source.y - target.y}px) scale(${source.width / target.width}, ${source.height / target.height})`;
}
export function MorphingPageTransition({ children }: PropsWithChildren) {
  function arm(event: MouseEvent<HTMLDivElement>) {
    if (event.metaKey || event.ctrlKey || event.altKey || event.shiftKey || event.button > 0 || reduced()) return;
    const element = (event.target as HTMLElement).closest<HTMLElement>('[role="button"],button,a');
    if (!element || element.getAttribute('aria-disabled') === 'true') return;
    const bounds = element.getBoundingClientRect();
    if (bounds.width < 1 || bounds.height < 1) return;
    pending = { box: { x: bounds.x, y: bounds.y, width: bounds.width, height: bounds.height }, radius: parseFloat(getComputedStyle(element).borderRadius) || 16,
      label: element.textContent?.trim() ?? '', from: window.location.pathname, width: window.innerWidth, height: window.innerHeight, at: Date.now() };
  }
  return <div style={{ display: 'contents' }} onClickCapture={arm}>{children}</div>;
}
export function runMorphNavigation(change: () => void, reverse = false, destination?: string) {
  if (typeof window === 'undefined') { change(); return; }
  const origin = !reverse && pending && Date.now() - pending.at < 1000 && pending.from === window.location.pathname ? pending
    : reverse && previous?.destination === window.location.pathname && (!destination || destination === previous.from) && previous.width === window.innerWidth && previous.height === window.innerHeight ? previous : null;
  pending = null;
  if (!origin || reduced() || !listeners.size) {
    previous = null; delete document.documentElement.dataset.morphing; listeners.forEach(listener => listener(null)); change(); return;
  }
  const node = document.getElementById('workspace-scene');
  const rect = node?.getBoundingClientRect();
  if (!rect?.width || !rect.height) { change(); return; }
  const target = { x: rect.x, y: rect.y, width: rect.width, height: rect.height };
  if (origin.box.x < 0 || origin.box.y < 0 || origin.box.x + origin.box.width > window.innerWidth + 1 || origin.box.y + origin.box.height > window.innerHeight + 1) { change(); return; }
  const value = { origin, target, reverse, id: ++sequence };
  document.documentElement.dataset.morphing = 'true';
  listeners.forEach(listener => listener(value));
  if (reverse) previous = null;
  else if (destination) previous = { ...origin, destination };
  change();
}
export function MorphingPageTransitionHost() {
  const [morph, setMorph] = useState<Morph | null>(null), [expanded, setExpanded] = useState(false), [fading, setFading] = useState(false);
  const { theme } = usePowerTheme();
  useEffect(() => {
    const receive = (value: Morph | null) => { setExpanded(value?.reverse ?? false); setFading(false); setMorph(value); };
    listeners.add(receive);
    return () => { listeners.delete(receive); delete document.documentElement.dataset.morphing; };
  }, []);
  useLayoutEffect(() => {
    if (!morph) return;
    let second = 0;
    const first = requestAnimationFrame(() => { second = requestAnimationFrame(() => setExpanded(!morph.reverse)); });
    const fade = setTimeout(() => setFading(true), morph.reverse ? 220 : 300);
    const finish = setTimeout(() => { document.documentElement.dataset.morphing = 'complete'; setMorph(current => current?.id === morph.id ? null : current); }, morph.reverse ? 310 : 390);
    const cancel = () => { delete document.documentElement.dataset.morphing; setMorph(null); };
    window.addEventListener('resize', cancel);
    return () => { cancelAnimationFrame(first); cancelAnimationFrame(second); clearTimeout(fade); clearTimeout(finish); window.removeEventListener('resize', cancel); };
  }, [morph]);
  if (!morph || typeof document === 'undefined') return null;
  const { origin, target, reverse } = morph;
  const shape: CSSProperties = { left: target.x, top: target.y, width: target.width, height: target.height, background: theme.surface,
    transform: expanded ? 'translate(0px, 0px) scale(1, 1)' : morphTransform(origin.box, target),
    borderRadius: expanded ? '22px' : `${origin.radius * target.width / origin.box.width}px / ${origin.radius * target.height / origin.box.height}px`,
    transitionDuration: `${reverse ? 220 : 300}ms, ${reverse ? 220 : 300}ms, 80ms`, opacity: fading ? 0 : 1 };
  return createPortal(<div className="nodus-morph-overlay" aria-hidden="true" data-testid="page-morph" data-direction={reverse ? 'back' : 'forward'}>
    <div className="nodus-morph-shape" style={shape} />
    {!reverse ? <span className="nodus-morph-label" style={{ left: origin.box.x, top: origin.box.y, width: origin.box.width, height: origin.box.height, color: theme.text, opacity: expanded ? 0 : 1 }}>{origin.label}</span> : null}
  </div>, document.body);
}
