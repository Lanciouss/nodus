import { Copy } from '@/components/devices/settings-ui';
import type { StoredPairing } from '@/data/credential-store';
export type TerminalViewProps = { pairing: StoredPairing; target: string; active?: boolean; onClosed: (message: string) => void };
export default function TerminalView(_props: TerminalViewProps) {
  return <Copy>Terminal access is available in the private Safari Home Screen app.</Copy>;
}
