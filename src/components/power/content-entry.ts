import { useRef } from 'react';
import type { View } from 'react-native';

export function useContentEntry(_key: string, _active = true, _options: { kind?: 'page' | 'panel'; animateOnActivation?: boolean } = {}) {
  return useRef<View>(null);
}
