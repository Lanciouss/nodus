import { usePowerTheme } from '@/theme/theme-context';

export function SkipToContent() {
  const { theme } = usePowerTheme();
  return <a className="skip-content" href="#workspace-scene" onClick={event => {
    event.preventDefault(); document.getElementById('workspace-scene')?.focus();
  }} style={{ color: theme.text, background: theme.backgroundElevated, borderColor: theme.text }}>Skip to content</a>;
}
