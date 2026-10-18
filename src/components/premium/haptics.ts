import * as Haptics from 'expo-haptics';

export const haptics = {
  selection: () => { void Haptics.selectionAsync().catch(() => {}); },
  press: () => { void Haptics.impactAsync(Haptics.ImpactFeedbackStyle.Light).catch(() => {}); },
  success: () => { void Haptics.notificationAsync(Haptics.NotificationFeedbackType.Success).catch(() => {}); },
  failure: () => { void Haptics.notificationAsync(Haptics.NotificationFeedbackType.Error).catch(() => {}); },
};
