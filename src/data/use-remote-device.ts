import { useCallback, useEffect, useRef, useState } from 'react';
import { activePairing, controllerFor, readRemoteStatus, RemoteStatus } from './controller-api';
import { Configuration, Device } from '@/domain/devices';
import { controllerErrorMessage } from './controller-error';

export function useRemoteDevice(config: Configuration | null, device: Device | undefined) {
  const version = useRef(0);
  const [status, setStatus] = useState<RemoteStatus | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const connection = config && device ? controllerFor(config, device) : null;
  const controllerId = connection?.controller.id;
  const baseUrl = connection?.baseUrl;
  const remoteId = connection?.remoteId;
  const refresh = useCallback(async () => {
    if (!controllerId || !baseUrl || !remoteId) return false;
    const attempt = ++version.current;
    setLoading(true);
    try {
      const pairing = await activePairing(controllerId, baseUrl);
      if (attempt !== version.current) return false;
      if (!pairing) throw new Error('Pair the controller to use this device.');
      const next = await readRemoteStatus(pairing, remoteId);
      if (attempt !== version.current) return false;
      setStatus((previous) => next.reachability === 'unavailable' && previous?.id === next.id ? {
        ...next,
        lastKnownAt: previous.reachability === 'reachable' ? previous.observedAt : previous.lastKnownAt,
        os: next.os ?? previous.os,
        hostname: next.hostname ?? previous.hostname,
        schedules: { boot: next.schedules.boot ?? previous.schedules.boot, shutdown: next.schedules.shutdown ?? previous.schedules.shutdown },
        events: next.events.length ? next.events : previous.events,
      } : next);
      setError(null);
      return true;
    } catch (cause) {
      if (attempt !== version.current) return false;
      setError(controllerErrorMessage(cause, 'Could not check this device. Refresh to try again.'));
      return false;
    } finally { if (attempt === version.current) setLoading(false); }
  }, [controllerId, baseUrl, remoteId]);
  useEffect(() => { setStatus(null); setError(null); setLoading(false); void refresh(); return () => { version.current++; }; }, [refresh]);
  return { status, loading, error, refresh, connection };
}
