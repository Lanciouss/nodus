import { ControllerError } from './controller-api';

export function controllerErrorMessage(cause: unknown, fallback: string): string {
  if (cause instanceof ControllerError) {
    if (cause.code === 'invalid_code') return 'That code is incorrect or has expired. Generate a new code on the controller and try again.';
    if (cause.code === 'pairing_unavailable') return 'No pairing code is active. Generate a new code on the controller and try again.';
    if (cause.code === 'not_paired' || cause.status === 401) return 'This phone is no longer paired. Pair the controller again.';
    if (cause.code === 'confirmation_expired') return 'This confirmation expired. Review the action again before sending it.';
    if (cause.status >= 500) return 'The controller had a problem. Check that its service is running, then refresh.';
    return cause.message;
  }
  if (cause instanceof Error && (cause.message === 'Pair the controller to use this device.' || cause.message === 'Pair the controller first.' || cause.message === 'This phone is not paired.')) return 'Pair this phone with the controller, then refresh the device.';
  if (cause instanceof Error && cause.name === 'AbortError') return 'The controller took too long to respond. Check Tailscale and the controller, then try again.';
  if (cause instanceof TypeError) return 'Could not reach the controller. Check Tailscale and the controller address, then try again.';
  return fallback;
}
