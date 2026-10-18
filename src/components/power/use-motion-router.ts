export { useRouter } from 'expo-router';
export function transitionScene(change: () => void, _back = false) { change(); }
