import { Link, type Href } from 'expo-router';
import { PropsWithChildren } from 'react';
import { Platform } from 'react-native';
import { useRouter } from './use-motion-router';

export function MotionLink({ href, current = false, children }: PropsWithChildren<{ href: Href; current?: boolean }>) {
  // Expo's Slot requires flattened, non-callback styles on its child.
  const router = useRouter();
  return <Link href={href} asChild onPress={event => {
    const mouse = event.nativeEvent as unknown as MouseEvent;
    if (Platform.OS === 'web' && (mouse.metaKey || mouse.ctrlKey || mouse.shiftKey || mouse.altKey || mouse.button > 0)) return;
    event.preventDefault();
    if (!current) router.push(href);
  }}>{children}</Link>;
}
