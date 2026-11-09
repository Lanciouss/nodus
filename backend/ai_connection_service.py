"""Explicit server registrations and short-lived, capability-only check results.

No background collection, gateway autostart, transcript reads or browser-supplied
endpoints. Ticket providers are supplied by an independently authorized server
bootstrap, not discovered from the active user's Hermes profile. A production
provider MUST be a bounded cached getter: no network calls, interactive login or
unbounded lock waits. A caller deadline covers lookup and probing together. A
timed-out worker retains its sole slot until it exits; retries cannot accumulate
threads, and late results never publish capabilities.
"""
from copy import deepcopy
from dataclasses import dataclass
from queue import Empty, Queue
import threading
import time
from typing import Callable

from owner_accounts import AccountError

CHECK_TIMEOUT = 2.25


def disabled_capabilities():
    return {'messages': False, 'images': False, 'reply': False, 'approve': False}


@dataclass(frozen=True)
class GatewayConnection:
    binding: dict
    endpoint: str
    ticket_provider: Callable[[], str]
    instance_id: str
    profile_id: str


class ConnectionService:
    def __init__(self, connections, *, probe=None, clock=time.monotonic):
        if not isinstance(connections, (list, tuple)) or len(connections) > 16:
            raise ValueError('Invalid gateway registrations.')
        self._connections = {
            item.binding['id']: GatewayConnection(deepcopy(item.binding), item.endpoint,
                item.ticket_provider, item.instance_id, item.profile_id)
            for item in connections
        }
        if len(self._connections) != len(connections):
            raise ValueError('Invalid gateway registrations.')
        self._probe = probe
        self._clock = clock
        self._lock = threading.Lock()
        self._checking = threading.BoundedSemaphore(1)
        self._observations = {}

    def snapshot(self):
        with self._lock:
            now = self._clock()
            result = []
            for key, item in self._connections.items():
                observed = self._observations.get(key)
                connection, capabilities = 'unchecked', disabled_capabilities()
                if observed:
                    connection = observed['connection'] if now - observed['at'] <= 30 else 'stale'
                    if connection == 'available':
                        capabilities['messages'] = observed['messages']
                result.append({'binding': deepcopy(item.binding), 'connection': connection,
                               'capabilities': capabilities})
            return result

    def check(self, identifier):
        item = self._connections.get(identifier)
        if item is None:
            raise AccountError(404, 'not_found', 'Connection not found.')
        if not self._checking.acquire(blocking=False):
            raise AccountError(429, 'busy', 'A connection check is already running.')
        results = Queue(maxsize=1)
        cancelled = threading.Event()
        completion = threading.Lock()
        finished = set()

        def finish(side):
            with completion:
                if side in finished:
                    return
                finished.add(side)
                if len(finished) == 2:
                    self._checking.release()

        def observe():
            result = ('offline', False)
            try:
                result = self._observe(item, cancelled)
            finally:
                # Retain the slot until both execution and publication end.
                finish('worker')
                results.put_nowait(result)

        try:
            with self._lock:
                self._observations.pop(identifier, None)
            try:
                threading.Thread(target=observe, name='nodus-capability-check', daemon=True).start()
            except RuntimeError:
                finish('worker')
                connection, messages = 'offline', False
            else:
                try:
                    connection, messages = results.get(timeout=CHECK_TIMEOUT)
                except Empty:
                    cancelled.set()
                    connection, messages = 'offline', False
            with self._lock:
                self._observations[identifier] = {'at': self._clock(), 'connection': connection,
                                                 'messages': messages}
        finally:
            finish('caller')

    def _observe(self, item, cancelled):
        try:
            probe = self._probe
            if probe is None:
                from hermes_gateway_probe import probe_gateway
                probe = probe_gateway
            if cancelled.is_set():
                return 'offline', False
            ticket = item.ticket_provider()
            if cancelled.is_set():
                return 'offline', False
            result = probe(item.endpoint, ticket, item.instance_id, item.profile_id)
            connection = result.get('connection') if isinstance(result, dict) else None
            capabilities = result.get('capabilities') if isinstance(result, dict) else None
            if (connection not in ('available', 'unsupported', 'offline', 'incompatible')
                    or not isinstance(capabilities, dict)
                    or type(capabilities.get('messages')) is not bool):
                return 'incompatible', False
            messages = connection == 'available' and capabilities['messages']
            if connection == 'available' and not messages:
                connection = 'unsupported'
            return connection, messages
        except Exception:
            # Provisioning errors can contain tickets: no raw errors escape.
            return 'offline', False
