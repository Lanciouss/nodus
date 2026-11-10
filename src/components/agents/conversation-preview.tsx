import { useCallback, useEffect, useRef, useState } from 'react';
import { AppState, Platform, Pressable, ScrollView, StyleSheet, TextInput, View, useWindowDimensions } from 'react-native';
import { Image } from 'expo-image';
import Svg, { Path } from 'react-native-svg';
import { useFocusEffect } from 'expo-router';
import { Text } from '@/components/premium/text';
import { Action, Copy } from '@/components/devices/settings-ui';
import { ConfirmationDialog } from '@/components/devices/confirmation-dialog';
import { UiIcon } from '@/components/power/ui-icon';
import { IconButton } from '@/components/workspace/icon-button';
import { useReducedMotionPreference } from '@/components/power/use-reduced-motion';
import { useContentEntry } from '@/components/power/content-entry';
import { usePowerTheme } from '@/theme/theme-context';
import { tokens as t } from '@/theme/tokens';
import { elapsedLabel, initialPreviewMessages, previewPhase, previewReply, previewUpdates, type PreviewImage, type PreviewMessage, type PreviewTool } from '@/domain/ai-preview';
import { ToolLogo } from './ai-controls-ui';

const images = { screen: require('../../../assets/ai-preview/device-screen.png'), layout: require('../../../assets/ai-preview/layout.svg') };
const imageLabels = { screen: 'Device screenshot', layout: 'Layout diagram' };
type Run = { id: number; startedAt: number };

export function ConversationPreview({ tool, deviceName, onBack }: { tool: PreviewTool; deviceName: string; onBack: () => void }) {
  const { theme } = usePowerTheme(), reduced = useReducedMotionPreference(), { height } = useWindowDimensions();
  const [messages, setMessages] = useState<PreviewMessage[]>(initialPreviewMessages);
  const [initialRun] = useState<Run>(() => ({ id: 4, startedAt: Date.now() - 3000 }));
  const [run, setRun] = useState<Run | null>(initialRun), running = useRef<Run | null>(initialRun);
  const nextId = useRef(5), [elapsed, setElapsed] = useState(3), [focused, setFocused] = useState(false);
  const [draft, setDraft] = useState(''), [attached, setAttached] = useState<PreviewImage | null>(null), [image, setImage] = useState<PreviewImage | null>(null);
  const [updates, setUpdates] = useState(false), [picker, setPicker] = useState(false), [stopped, setStopped] = useState(false);
  const scroll = useRef<ScrollView>(null), follow = useRef(true);
  const scene = useContentEntry('conversation', true);
  const phase = previewPhase(elapsed), entry = useContentEntry(`${messages.length}:${run ? 'working' : 'finished'}`, true);
  const sendDisabled = !run && (messages.length > 10 || !draft.trim() && !attached || [...draft].length > 1600);
  useFocusEffect(useCallback(() => { setFocused(true); return () => setFocused(false); }, []));
  useEffect(() => {
    if (!run || !focused) return;
    let timer: ReturnType<typeof setInterval> | undefined;
    const tick = () => { if (running.current === run) setElapsed(Math.max(0, Math.floor((Date.now() - run.startedAt) / 1000))); };
    const sync = () => {
      clearInterval(timer);
      if (AppState.currentState !== 'active' || Platform.OS === 'web' && document.visibilityState === 'hidden') return;
      tick(); timer = setInterval(tick, 1000);
    };
    const activity = AppState.addEventListener('change', sync);
    if (Platform.OS === 'web') document.addEventListener('visibilitychange', sync);
    sync();
    return () => { clearInterval(timer); activity.remove(); if (Platform.OS === 'web') document.removeEventListener('visibilitychange', sync); };
  }, [run, focused]);
  useEffect(() => {
    if (!run || phase < 3 || running.current !== run) return;
    running.current = null; setRun(null);
    setMessages(old => [...old, { ...previewReply(run.id), seconds: elapsed }]);
  }, [elapsed, phase, run]);
  const start = () => {
    if (run || messages.length > 10 || !draft.trim() && !attached || [...draft].length > 1600) return;
    follow.current = true;
    setMessages(old => [...old, { id: nextId.current++, role: 'user', text: draft.trim(), ...(attached ? { image: attached } : {}) }]);
    setDraft(''); setAttached(null); setElapsed(0); setStopped(false); setUpdates(false);
    const next = { id: nextId.current++, startedAt: Date.now() }; running.current = next; setRun(next);
  };
  const replay = () => {
    const next = { id: 4, startedAt: Date.now() };
    running.current = next; nextId.current = 5; setMessages(initialPreviewMessages); setRun(next); setElapsed(0); setStopped(false); setUpdates(false); setDraft(''); setAttached(null); follow.current = true;
  };
  return <View ref={scene} style={{ flex: 1, minHeight: 0 }}>
    <View style={[styles.header, { borderColor: theme.border, backgroundColor: `${theme.surfaceLow}55` }]}>
      <IconButton label="Back to AI" icon="back" minimal onPress={onBack} />
      <ToolLogo tool={tool} />
      <View style={{ flex: 1, minWidth: 0 }}><Text accessibilityRole="header" aria-level={1} numberOfLines={1} style={[t.type.callout, { color: theme.text }]}>Layout review</Text><Text numberOfLines={1} style={[t.type.caption, { color: theme.textSecondary }]}>{tool} · {deviceName}</Text></View>
      <View style={[styles.tag, { backgroundColor: theme.accentSoft }]}><Text style={[t.type.caption, { color: theme.accent }]}>Preview</Text></View>
      <IconButton label="Replay conversation preview" icon="refresh" minimal onPress={replay} />
    </View>
    <ScrollView ref={scroll} style={{ flex: 1, minHeight: 0 }} showsVerticalScrollIndicator={false} keyboardShouldPersistTaps="handled" scrollEventThrottle={100}
      onScroll={e => { const { contentOffset, contentSize, layoutMeasurement } = e.nativeEvent; follow.current = contentSize.height - contentOffset.y - layoutMeasurement.height < 80; }}
      onContentSizeChange={() => { if (follow.current) scroll.current?.scrollToEnd({ animated: !reduced }); }} contentContainerStyle={styles.messages}>
      <View ref={entry} style={{ gap: t.space.xxl }}>
        {messages.map(message => <Message key={message.id} message={message} onImage={setImage} />)}
        {run ? <View style={{ gap: t.space.sm }}>
          <View style={{ flexDirection: 'row', alignItems: 'center', gap: t.space.sm }}>
            <View style={{ width: 6, height: 6, borderRadius: 3, backgroundColor: theme.accent }} />
            <Text accessibilityLiveRegion="polite" style={[t.type.callout, { color: theme.text }]}>{previewUpdates[Math.min(phase, 2)]}</Text>
            <Text nativeID="preview-working-timer" accessibilityLabel="Elapsed working time" style={[t.type.mono, { color: theme.textSecondary, marginLeft: 'auto' }]}>{elapsedLabel(elapsed)}</Text>
          </View>
          <Pressable accessibilityRole="button" accessibilityLabel={updates ? 'Hide progress updates' : 'Show progress updates'} aria-expanded={updates} onPress={() => setUpdates(!updates)} style={({ pressed }) => ({ minHeight: 44, borderRadius: t.radius.input, paddingHorizontal: t.space.sm, alignSelf: 'flex-start', flexDirection: 'row', alignItems: 'center', gap: t.space.sm, opacity: pressed ? .6 : 1, cursor: 'pointer' })}>
            <UiIcon name={updates ? 'up' : 'down'} size={16} color={theme.textSecondary} /><Text style={[t.type.caption, { color: theme.textSecondary }]}>Updates</Text>
          </Pressable>
          {updates ? previewUpdates.slice(0, Math.min(phase + 1, 3)).map((label, index) => <View key={label} style={{ flexDirection: 'row', alignItems: 'center', gap: t.space.sm }}><UiIcon name={index < phase ? 'check' : 'schedule'} size={16} color={theme.textSecondary} /><Text style={[t.type.caption, { color: theme.textSecondary }]}>{label}</Text></View>) : null}
        </View> : stopped ? <Copy>Stopped · {elapsedLabel(elapsed)}</Copy> : null}
      </View>
    </ScrollView>
    <View style={styles.composer}>
      <View style={[styles.inputPanel, { backgroundColor: theme.surface, borderColor: theme.border, boxShadow: '0 4px 18px #00000030' }]}>
      {attached ? <View style={{ flexDirection: 'row', alignItems: 'center', gap: t.space.sm }}><Image source={images[attached]} accessibilityLabel={imageLabels[attached]} style={{ width: 40, height: 40, borderRadius: t.radius.chip }} contentFit="cover" /><Text style={[t.type.caption, { color: theme.text, flex: 1 }]}>{imageLabels[attached]}</Text><IconButton label="Remove sample attachment" icon="close" minimal onPress={() => setAttached(null)} /></View> : null}
      <View style={{ flexDirection: 'row', alignItems: 'center', gap: t.space.sm }}>
        <IconButton label="Attach sample image" icon="plus" minimal onPress={() => setPicker(true)} />
        <TextInput accessibilityLabel="Preview message" placeholder={`Message ${tool}…`} placeholderTextColor={theme.textSecondary} value={draft} onChangeText={setDraft} multiline numberOfLines={1} maxLength={3200}
          style={[t.type.body, { color: theme.text, flex: 1, minWidth: 0, minHeight: 48, maxHeight: 104, paddingVertical: 12, paddingHorizontal: t.space.xs }]} />
        <Pressable accessibilityRole="button" accessibilityLabel={run ? 'Stop preview response' : 'Send preview message'} accessibilityState={{ disabled: sendDisabled }} disabled={sendDisabled}
          onPress={() => { if (run) { running.current = null; setRun(null); setStopped(true); } else start(); }}
          style={({ pressed }) => ({ width: 48, height: 48, flexShrink: 0, borderRadius: t.radius.pill, backgroundColor: run ? theme.accentSoft : theme.accent, alignItems: 'center', justifyContent: 'center', cursor: 'pointer', opacity: sendDisabled ? .35 : pressed ? .6 : 1 })}>
          {run ? <View style={{ width: 12, height: 12, borderRadius: 3, backgroundColor: theme.accent }} /> : <Svg width={20} height={20} viewBox="0 0 24 24" aria-hidden><Path d="M12 19V5M6 11l6-6 6 6" fill="none" stroke={theme.background} strokeWidth={2} strokeLinecap="round" strokeLinejoin="round" /></Svg>}
        </Pressable>
      </View>
      </View>
      <Text style={[t.type.caption, { color: theme.textSecondary, textAlign: 'center' }]}>{messages.length > 10 ? 'Replay to restart' : [...draft].length > 1600 ? 'Message too long · 1,600 max' : 'Local preview'}</Text>
    </View>
    <ConfirmationDialog visible={picker} title="Sample images" onClose={() => setPicker(false)}>
      {(['screen', 'layout'] as const).map(key => <Action key={key} label={imageLabels[key]} onPress={() => { setAttached(key); setPicker(false); }} />)}
    </ConfirmationDialog>
    <ConfirmationDialog visible={image !== null} title={image ? imageLabels[image] : 'Image'} subtitle="Sample image" onClose={() => setImage(null)}>
      {image ? <Image source={images[image]} accessibilityLabel={imageLabels[image]} style={{ width: '100%', height: Math.min(520, height * .62) }} contentFit="contain" /> : null}
    </ConfirmationDialog>
  </View>;
}
function Message({ message, onImage }: { message: PreviewMessage; onImage: (image: PreviewImage) => void }) {
  const { theme } = usePowerTheme();
  const [expanded, setExpanded] = useState(false);
  const user = message.role === 'user';
  return <View style={{ alignSelf: user ? 'flex-end' : 'stretch', maxWidth: user ? '90%' : '100%', minWidth: 0, gap: t.space.sm }}>
    <Text style={[t.type.caption, { color: theme.textSecondary, textAlign: user ? 'right' : 'left' }]}>{user ? 'You' : 'Assistant'}</Text>
    <View style={{ backgroundColor: user ? theme.accentSoft : 'transparent', borderRadius: t.radius.card, padding: user ? t.space.md : 0, gap: t.space.md }}>
      {message.image ? <Pressable accessibilityRole="button" accessibilityLabel={`Open ${imageLabels[message.image]}`} onPress={() => onImage(message.image!)} style={({ pressed }) => ({ opacity: pressed ? .75 : 1, cursor: 'pointer', overflow: 'hidden', borderRadius: t.radius.input })}>
        <Image source={images[message.image]} accessibilityLabel={imageLabels[message.image]} style={{ width: message.image === 'screen' ? 144 : '100%', height: message.image === 'screen' ? 160 : 150, minWidth: message.image === 'screen' ? 144 : 240, borderRadius: t.radius.input }} contentFit={message.image === 'screen' ? 'cover' : 'contain'} />
      </Pressable> : null}
      {message.text ? <Text selectable style={[t.type.body, { color: theme.text }]}>{message.text}</Text> : null}
    </View>
    {message.seconds !== undefined ? <Text style={[t.type.caption, { color: theme.textSecondary }]}>Completed · {elapsedLabel(message.seconds)}</Text> : null}
    {message.updates ? <><Pressable accessibilityRole="button" accessibilityLabel={`${expanded ? 'Hide' : 'Show'} updates for response ${message.id}`} aria-expanded={expanded} onPress={() => setExpanded(!expanded)} style={({ pressed }) => ({ minHeight: 44, borderRadius: t.radius.input, paddingHorizontal: t.space.sm, flexDirection: 'row', alignItems: 'center', gap: t.space.sm, alignSelf: 'flex-start', cursor: 'pointer', opacity: pressed ? .6 : 1 })}><UiIcon name={expanded ? 'up' : 'down'} color={theme.textSecondary} size={16} /><Text style={[t.type.caption, { color: theme.textSecondary }]}>Updates</Text></Pressable>
      {expanded ? message.updates.map(label => <View key={label} style={{ flexDirection: 'row', gap: t.space.sm, alignItems: 'center' }}><UiIcon name="check" size={16} color={theme.textSecondary} /><Text style={[t.type.caption, { color: theme.textSecondary }]}>{label}</Text></View>) : null}</> : null}
  </View>;
}
const styles = StyleSheet.create({
  header: { flexDirection: 'row', alignItems: 'center', gap: t.space.sm, paddingHorizontal: t.space.sm, paddingVertical: t.space.sm, borderBottomWidth: 1, flexShrink: 0 },
  tag: { paddingHorizontal: t.space.sm, paddingVertical: t.space.xs, borderRadius: t.radius.chip },
  messages: { width: '100%', maxWidth: 860, alignSelf: 'center', padding: t.space.lg, paddingBottom: t.space.xxl },
  composer: { width: '100%', maxWidth: 860, alignSelf: 'center', paddingHorizontal: t.space.md, paddingTop: t.space.sm, paddingBottom: t.space.xs, flexShrink: 0, gap: t.space.xs },
  inputPanel: { borderRadius: t.radius.card, borderWidth: 1, padding: t.space.xs, gap: t.space.xs },
});
