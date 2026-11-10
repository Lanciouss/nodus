import type { ComponentProps, RefObject } from 'react';
import type { View } from 'react-native';
import type { UiIcon } from '@/components/power/ui-icon';

type ItemBase = { id: string; label: string; icon?: ComponentProps<typeof UiIcon>['name']; hint?: string; group?: string; disabled?: boolean };
export type MenuItem = ItemBase & (
  { children: readonly MenuItem[]; onSelect?: never; checked?: never; closeOnSelect?: never }
  | { children?: never; onSelect: () => void; checked?: boolean; closeOnSelect?: boolean }
);
export type MenuConfig = readonly MenuItem[];
export type MenuAnchor = RefObject<View | null>;
export type Rect = { x: number; y: number; width: number; height: number };
export type Bounds = { left: number; top: number; right: number; bottom: number };

export function menuHeight(items: MenuConfig, hasBack: boolean) {
  const groups = items.reduce((n, item, i) => n + Number(i > 0 && item.group !== items[i - 1].group), 0);
  return 12 + items.length * 44 + (hasBack ? 44 : 0) + groups * 13;
}

export function placeMenu(anchor: Rect, bounds: Bounds, contentHeight: number, preferred: 'auto' | 'above' = 'auto') {
  const width = Math.max(0, Math.min(280, bounds.right - bounds.left));
  const maxHeight = Math.max(0, (bounds.bottom - bounds.top) * .7);
  const above = Math.max(0, Math.min(anchor.y - 8, bounds.bottom) - bounds.top);
  const below = Math.max(0, bounds.bottom - Math.max(anchor.y + anchor.height + 8, bounds.top));
  const desired = Math.min(contentHeight, maxHeight);
  const useAbove = preferred === 'above' && above >= desired || below < desired && above >= below;
  const height = Math.min(desired, useAbove ? above : below);
  const clamp = (n: number, a: number, b: number) => Math.max(a, Math.min(n, b));
  return {
    width, height,
    left: clamp(anchor.x, bounds.left, bounds.right - width),
    top: clamp(useAbove ? anchor.y - 8 - height : anchor.y + anchor.height + 8, bounds.top, bounds.bottom - height),
    placement: useAbove ? 'above' as const : 'below' as const,
  };
}

let active: string | null = null;
const listeners = new Set<() => void>();
export const overlayRegistry = {
  get: () => active,
  subscribe: (fn: () => void) => { listeners.add(fn); return () => { listeners.delete(fn); }; },
  claim: (id: string) => { if (active !== id) { active = id; listeners.forEach(fn => fn()); } },
  release: (id: string) => { if (active === id) { active = null; listeners.forEach(fn => fn()); } },
};
