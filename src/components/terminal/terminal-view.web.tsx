import { useEffect, useRef, useState } from 'react';
import { View } from 'react-native';
import { Action, Copy } from '@/components/devices/settings-ui';
import { usePowerTheme } from '@/theme/theme-context';
import type { TerminalViewProps } from './terminal-view';
import type { Terminal } from '@xterm/xterm';
import '@xterm/xterm/css/xterm.css';
import { tokens as t } from '@/theme/tokens';

export default function TerminalView({ pairing, target, active = true, onClosed }: TerminalViewProps) {
  const host = useRef<HTMLDivElement>(null);
  const terminal = useRef<Terminal | null>(null);
  const socket = useRef<WebSocket | null>(null);
  const [connected, setConnected] = useState(false);
  const [message, setMessage] = useState('Connecting to the SSH session…');
  const { theme } = usePowerTheme();
  const initialTheme = useRef(theme);
  const activeNow = useRef(active);
  const resize = useRef<(() => void) | null>(null);
  useEffect(() => { activeNow.current = active; if (terminal.current) terminal.current.options.disableStdin = !active; if (active) { resize.current?.(); terminal.current?.focus(); } }, [active]);
  useEffect(() => {
    if (terminal.current) terminal.current.options.theme = { background: theme.background, foreground: theme.text, cursor: theme.accent };
  }, [theme]);
  useEffect(() => {
    let disposed = false;
    let cleanup = () => {};
    void (async () => {
      const [{ Terminal }, { FitAddon }] = await Promise.all([import('@xterm/xterm'), import('@xterm/addon-fit')]);
      if (disposed || !host.current) return;
      const colors = initialTheme.current;
      const term = new Terminal({ fontFamily: `${t.type.mono.fontFamily}, ui-monospace, monospace`, fontSize: t.type.mono.fontSize, lineHeight: t.type.mono.lineHeight / t.type.mono.fontSize, cursorBlink: false, scrollback: 1000, screenReaderMode: true,
        theme: { background: colors.background, foreground: colors.text, cursor: colors.accent } });
      terminal.current = term;
      const fit = new FitAddon(); term.loadAddon(fit); term.open(host.current); if (host.current.clientWidth && host.current.clientHeight) fit.fit();
      const url = new URL(`/terminal/${encodeURIComponent(target)}/socket`, pairing.baseUrl);
      url.protocol = 'wss:';
      const ws = new WebSocket(url); socket.current = ws; ws.binaryType = 'arraybuffer';
      let ready = false, failure = '';
      const sendSize = () => { if (!host.current?.clientWidth || !host.current.clientHeight) return; fit.fit(); if (ready && ws.readyState === WebSocket.OPEN) ws.send(JSON.stringify({ type: 'resize', cols: term.cols, rows: term.rows })); };
      resize.current = sendSize;
      const observer = new ResizeObserver(sendSize); observer.observe(host.current);
      const input = term.onData(data => { if (ready && ws.readyState === WebSocket.OPEN) ws.send(JSON.stringify({ type: 'input', data })); });
      ws.onopen = () => ws.send(JSON.stringify({ token: pairing.token, cols: term.cols, rows: term.rows }));
      ws.onmessage = event => {
        if (disposed) return;
        if (event.data instanceof ArrayBuffer) { term.write(new Uint8Array(event.data)); return; }
        try {
          const value = JSON.parse(event.data);
          if (value.type === 'started') { ready = true; setConnected(true); setMessage('Session opened. Check the shell output for the login result.'); if (activeNow.current) term.focus(); }
          if (value.type === 'error') { failure = value.message; setMessage(failure); }
        } catch { failure = 'Unexpected terminal response. Disconnect and try again.'; ws.close(); }
      };
      ws.onerror = () => { failure = 'Could not connect. Check Tailscale, pairing, and the terminal service.'; };
      ws.onclose = () => { if (!disposed) { setConnected(false); onClosed(failure || 'Session ended. Reconnect to open a new shell.'); } };
      cleanup = () => { observer.disconnect(); input.dispose(); ws.close(); term.dispose(); terminal.current = null; socket.current = null; resize.current = null; };
    })().catch(() => { if (!disposed) onClosed('Terminal could not load. Reload the app and try again.'); });
    return () => { disposed = true; cleanup(); };
  }, [pairing, target, onClosed]);
  function key(data: string) {
    if (socket.current?.readyState === WebSocket.OPEN && connected) socket.current.send(JSON.stringify({ type: 'input', data }));
    terminal.current?.focus();
  }
  return <View style={{ flex: 1, minHeight: 0, padding: t.space.lg, gap: t.space.md }}>
    <Copy status>{message}</Copy>
    <div ref={host} aria-label="Remote terminal" style={{ flex: 1, minHeight: 100, width: '100%', overflow: 'hidden', background: theme.background }} />
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: t.space.sm, borderTopWidth: 1, borderColor: theme.border, paddingTop: t.space.md }}>
      {([['Ctrl+C', '\u0003'], ['Esc', '\u001b'], ['Tab', '\t'], ['Up', '\u001b[A'], ['Down', '\u001b[B']] as const).map(([label, value]) =>
        <Action key={label} label={label} disabled={!connected} onPress={() => key(value)} />)}
    </View>
    <Copy>Switching terminal tabs keeps this shell open. Leaving the workspace disconnects it.</Copy>
  </View>;
}
