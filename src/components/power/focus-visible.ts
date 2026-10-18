import { Platform } from 'react-native';

export function keyboardFocusVisible() {
  return Platform.OS !== 'web' || !!document.activeElement?.matches(':focus-visible');
}

export function focusSceneIfUnclaimed() {
  if (Platform.OS !== 'web') return;
  const scene = document.getElementById('workspace-scene');
  if (!scene || document.querySelector('[role="dialog"]')) return;
  const current = document.activeElement;
  if (current && current !== document.body && current.isConnected && !current.closest('[aria-hidden="true"]')) return;
  scene.focus();
}
