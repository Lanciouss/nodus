export type PreviewTool = 'Hermes' | 'Claude' | 'Codex' | 'Herdr';
export const previewTools: PreviewTool[] = ['Hermes', 'Claude', 'Codex', 'Herdr'];
export type PreviewImage = 'screen' | 'layout';
export type PreviewMessage = { id: number; role: 'user' | 'assistant'; text: string; image?: PreviewImage; seconds?: number; updates?: string[] };
export const previewUpdates = ['Reading the image', 'Reviewing the layout', 'Preparing the response'];
export const initialPreviewMessages: PreviewMessage[] = [
  { id: 1, role: 'user', text: 'Can you simplify this device screen?', image: 'screen' },
  { id: 2, role: 'assistant', text: 'Keep the map fixed and swipe the device card below it. Put connection details in a popover so the main view stays quiet.', image: 'layout', seconds: 18, updates: previewUpdates },
  { id: 3, role: 'user', text: 'Show me the progress as well.' },
];
export function previewPhase(seconds: number) { return seconds >= 14 ? 3 : seconds >= 9 ? 2 : seconds >= 4 ? 1 : 0; }
export function elapsedLabel(seconds: number) {
  const safe = Number.isFinite(seconds) ? Math.max(0, Math.floor(seconds)) : 0;
  return `${Math.floor(safe / 60)}:${String(safe % 60).padStart(2, '0')}`;
}
export function previewReply(id: number): PreviewMessage {
  return { id, role: 'assistant', text: 'Here’s the compact version: a quiet progress timer, expandable updates and images you can open without leaving the conversation.', seconds: 14, updates: previewUpdates };
}
