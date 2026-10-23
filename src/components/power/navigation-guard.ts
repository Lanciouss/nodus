type Guard = (proceed: () => void) => void;
let guard: Guard | undefined;

export function registerNavigationGuard(next: Guard) {
  guard = next;
  return () => { if (guard === next) guard = undefined; };
}

export function requestNavigation(proceed: () => void) {
  if (guard) guard(proceed);
  else proceed();
}
