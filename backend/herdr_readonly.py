"""Reviewed metadata transport/projection, reused from phase-1 spike.

Only agent_hub_worker imports this module in production. Never import it into
the root API. wait_ready() adds a cancellable 30-second idle allowance before
the original five-second frame deadline; the worker owns reconnect/resnapshot.
The standalone CLI remains a bounded one-shot diagnostic, not the service.

No Nodus owner authentication or privileged-helper boundary is provided here.
Project/host display labels remain generic until an approved catalog exists.

CLI: python projection.py --socket /absolute/private/core.sock --enabled
Without the exact --enabled flag: no application I/O (including stdout), no
socket/config lookup, and no worker. Python's own import/startup I/O is excluded.
Only a one-shot inventory is implemented; --follow/--seconds are not supported.
Never starts hc/core or agents. Enabled failures print only a generic connection
state and exit 1; success prints one bounded JSON projection and exits 0.

Projection API:
    p = Projection(enabled=True, clock=time.monotonic)
    p.snapshot(seq, terminals)       # bool; authoritative new baseline/epoch
    p.consume(json_rpc_notification) # bool; accepted observation, not display event
    p.offline()                     # retain data, require a NEW snapshot
    safe_json = p.view()             # independent copies; no source strings

Snapshot/consume accept decoded JSON, not strings. Invalid records are omitted.
Only t[a-z0-9]+ records enter the view. Known remote/doc events advance the
global cursor but retain no metadata. Duplicates/out-of-order messages do not
refresh freshness. Gaps require a missed/direct snapshot; reconnections require
a direct snapshot, even if the new seq is lower. Call offline() on disconnect.
All observed_at/last_event_at values are local monotonic seconds, NOT wall time.
last_event_age covers retained safe local event kinds only; heartbeat/snapshot
refresh connection freshness. Stale is independent of offline and needs_snapshot.
First 64 distinct local sessions are retained; last 32 safe events are retained.
Truncation flags persist until the next authoritative snapshot. Counts describe
only retained sessions. No exit-code, text, title, or record-based status inference.

ReadOnlyClient API (Linux, /proc, same nonroot real/effective uid required):
    with ReadOnlyClient(path) as c:
        c.request("hello")         # MUST come first; generation 1 / 0.1.18 only
        inventory = c.request("terminal.list")
    p.snapshot(0, inventory["terminals"])
terminal.list has NO sequence in hc 0.1.18; 0 above is only a one-shot baseline,
not an event-stream cursor. For events use a separate connection, hello, then
request("events.subscribe"), p.snapshot(result["seq"], result["terminals"]),
and p.consume(c.read_notification()). A subscribed connection rejects ALL further
requests. Returned transport objects remain untrusted/raw: project immediately;
NEVER log or expose them. Only view()/CLI output is safe for display.

request permits ONLY exact fixed params (or None to insert those fixed params):
hello {generation: 1, framed: false}; terminal.list {all: true, labels: {}};
events.subscribe {labels: {}}. No exec/read/get/send/attach or arbitrary filters.
Connect/send timeout <=5s; each complete line has an absolute 5s read deadline,
including slow-drip traffic, and a 256KiB cap including newline. A quiet event
stream can therefore time out before hc's 15s heartbeat: this bounded spike is
not a durable follower. Errors close the transport; reconnect and resnapshot.
No retries, autostart, browser auth, privileged helper, routes, or deployment.
"""
import hashlib
import json
import os
import re
import secrets
import select
import socket
import stat
import struct
import sys
import time

STATES = ("idle", "working", "done", "blocked", "error", "unknown")
SAFE_EVENTS = ("created", "restarted", "status", "finished", "lost", "removed")
IGNORED_EVENTS = ("title", "labels", "foreground", "size", "turn", "keep", "doc")
MAX_FRAME = 256 * 1024  # Includes the newline; plain mode only.


def _sequence(value):
    return type(value) is int and 0 <= value < 2**64


def _status(value):
    word = value.get("state") if type(value) is dict else None
    return word if type(word) is str and word in STATES else "unknown"


class Projection:
    """Retain only a safe, ephemeral projection; never retain source records."""

    def __init__(self, enabled=True, clock=time.monotonic):
        self.enabled = enabled is True
        self._clock = clock
        self._salt = secrets.token_bytes(32) if self.enabled else b""
        self._sessions = {}
        self._seq = None
        self._events = []
        self._needs_snapshot = True
        self._offline = False
        self._observed_at = None
        self._last_event_at = None
        self._sessions_truncated = False
        self._events_truncated = False

    def _identity(self, address):
        if type(address) is not str or not re.fullmatch(r"t[a-z0-9]+", address):
            return None
        return hashlib.sha256(self._salt + address.encode()).hexdigest()

    def _session(self, terminal, now):
        if type(terminal) is not dict or terminal.get("state") not in ("live", "finished"):
            return None
        identity = self._identity(terminal.get("address"))
        if identity is None:
            return None
        return {
            "id": identity, "display_name": "Session",
            "project": "Unknown project", "host": "Local host",
            "lifecycle": terminal["state"],
            "status": _status(terminal.get("status")), "observed_at": now,
        }

    def snapshot(self, seq, terminals):
        if not self.enabled or not _sequence(seq) or type(terminals) is not list:
            return False
        now = self._clock()
        self._sessions = {}
        self._seq = seq
        self._events = []
        self._observed_at = now
        self._last_event_at = None
        self._needs_snapshot = False
        self._offline = False
        self._sessions_truncated = False
        self._events_truncated = False
        for terminal in terminals:
            session = self._session(terminal, now)
            if session is not None:
                self._retain(session)
        return True

    def _retain(self, session):
        if session["id"] in self._sessions or len(self._sessions) < 64:
            self._sessions[session["id"]] = session
        else:
            self._sessions_truncated = True

    def consume(self, notification):
        if not self.enabled:
            return False
        if (type(notification) is not dict or notification.get("jsonrpc") != "2.0"
                or "id" in notification or notification.get("method") not in
                ("event", "heartbeat", "missed")):
            return False
        params = notification.get("params")
        if type(params) is not dict:
            return False
        seq = params.get("seq")
        if self._seq is None or self._offline or not _sequence(seq):
            return False
        if notification["method"] == "heartbeat":
            if seq == self._seq and not self._needs_snapshot:
                self._observed_at = self._clock()
                return True
            if seq > self._seq:
                self._needs_snapshot = True
            return False
        if seq <= self._seq:
            return False
        if notification["method"] == "missed":
            return self.snapshot(seq, params.get("terminals"))
        if self._needs_snapshot:
            return False
        kind = params.get("type")
        if type(kind) is not str or kind not in SAFE_EVENTS + IGNORED_EVENTS:
            return False
        data = params.get("data")
        if type(data) is not dict and not (kind == "foreground" and data is None):
            return False
        data = {} if data is None else data
        address = params.get("terminal")
        identity = self._identity(address)
        if kind != "doc" and identity is None:
            if type(address) is not str or not re.fullmatch(r"(?:[a-zA-Z0-9_.-]+/)+t[a-z0-9]+", address):
                return False
        if kind == "status" and "status" not in data:
            return False
        if kind in ("created", "restarted"):
            if data.get("address") != address or data.get("state") not in ("live", "finished"):
                return False
        if seq != self._seq + 1:
            self._needs_snapshot = True
            return False
        now = self._clock()
        self._seq = seq
        self._observed_at = now
        if kind in ("created", "restarted"):
            session = self._session(data, now)
            if session is not None and session["id"] == identity:
                self._retain(session)
        elif identity in self._sessions:
            session = self._sessions[identity]
            if kind == "status":
                session["status"] = _status(data.get("status"))
            elif kind == "finished":
                session["lifecycle"] = "finished"
            elif kind == "removed":
                del self._sessions[identity]
            session["observed_at"] = now
        if identity is not None and kind in SAFE_EVENTS:
            self._last_event_at = now
            self._events.append({"seq": seq, "type": kind, "session_id": identity,
                                 "observed_at": now})
            if len(self._events) > 32:
                del self._events[0]
                self._events_truncated = True
        return True

    def offline(self):
        if not self.enabled:
            return
        self._offline = True
        self._needs_snapshot = True

    def view(self):
        now = self._clock() if self.enabled else 0
        counts = dict.fromkeys(("total", "live", "finished") + STATES, 0)
        for session in self._sessions.values():
            counts["total"] += 1
            counts[session["lifecycle"]] += 1
            counts[session["status"]] += 1
        return {"sessions": [dict(s) for s in self._sessions.values()],
                "counts": counts,
                "truncated": self._sessions_truncated or self._events_truncated,
                "sessions_truncated": self._sessions_truncated,
                "events_truncated": self._events_truncated,
                "seq": self._seq, "events": [dict(e) for e in self._events],
                "needs_snapshot": self._needs_snapshot,
                "connection": "disabled" if not self.enabled else "offline" if self._offline else
                              "online" if self._seq is not None else "unconfigured",
                "offline": self._offline,
                "observed_at": self._observed_at,
                "last_event_at": self._last_event_at,
                "last_event_age": None if self._last_event_at is None else max(0, now - self._last_event_at),
                "stale": self._observed_at is None or now - self._observed_at > 30}


class SpikeError(Exception):
    """Generic failure only; never include RPC payloads or OS error strings."""


def _json_object(pairs):
    value = {}
    for key, item in pairs:
        if key in value:
            raise ValueError()
        value[key] = item
    return value


def _reject_constant(_value):
    raise ValueError()


class ReadOnlyClient:
    """Lazy plain JSON-line connection; use as a context manager."""

    def __init__(self, socket_path):
        self._path = socket_path
        self._socket = None
        self._buffer = b""
        self._id = 0
        self._compatible = False
        self._subscribed = False

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()

    def close(self):
        self._buffer = b""
        self._compatible = False
        self._subscribed = False
        if self._socket is not None:
            self._socket.close()
            self._socket = None

    def request(self, method, params=None):
        if self._subscribed:
            raise SpikeError("unconfigured")
        if type(method) is not str or method not in ("hello", "terminal.list", "events.subscribe"):
            raise SpikeError("unconfigured")
        if method != "hello" and not self._compatible:
            raise SpikeError("unconfigured")
        fixed = {"hello": {"generation": 1, "framed": False},
                 "terminal.list": {"all": True, "labels": {}},
                 "events.subscribe": {"labels": {}}}[method]
        if params is not None:
            if (type(params) is not dict or params.keys() != fixed.keys() or
                    any(type(params[k]) is not type(v) or params[k] != v for k, v in fixed.items())):
                raise SpikeError("unconfigured")
        if self._socket is None:
            self._connect()
        assert self._socket is not None
        try:
            self._id += 1
            self._socket.sendall(json.dumps({"jsonrpc": "2.0", "id": self._id,
                                            "method": method, "params": fixed}).encode() + b"\n")
            reply = self._read_message()
            if (type(reply) is not dict or reply.get("jsonrpc") != "2.0" or
                    type(reply.get("id")) is not int or reply["id"] != self._id):
                raise ValueError()
            error = reply.get("error")
            if (method == "hello" and "result" not in reply and type(error) is dict and
                    type(error.get("data")) is dict and
                    error["data"].get("kind") == "unsupported_generation"):
                self.close()
                raise SpikeError("incompatible")
            if "error" in reply or type(reply.get("result")) is not dict:
                raise ValueError()
            result = reply["result"]
            if method == "hello":
                if (type(result.get("generation")) is not int or result["generation"] != 1 or
                        result.get("version") != "0.1.18" or result.get("framed") is not False):
                    self.close()
                    raise SpikeError("incompatible")
                self._compatible = True
            if method in ("terminal.list", "events.subscribe") and type(result.get("terminals")) is not list:
                raise ValueError()
            if method == "events.subscribe":
                if not _sequence(result.get("seq")) or result.get("channel") is not None:
                    raise ValueError()
                self._subscribed = True
            return result
        except (OSError, ValueError, RecursionError):
            self.close()
            raise SpikeError("offline") from None

    def wait_ready(self, stop, idle_timeout=30):
        """Idle allowance is distinct from the five-second complete-frame deadline."""
        deadline = time.monotonic() + idle_timeout
        while not stop.is_set():
            if self._buffer:
                return True
            if self._socket is None:
                raise SpikeError('offline')
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise SpikeError('offline')
            try:
                readable, _, _ = select.select([self._socket], [], [], min(0.25, remaining))
            except (OSError, ValueError):
                raise SpikeError('offline') from None
            if readable:
                return True
        return False

    def read_notification(self):
        if not self._subscribed:
            raise SpikeError("unconfigured")
        try:
            message = self._read_message()
            if (type(message) is not dict or message.get("jsonrpc") != "2.0" or
                    "id" in message or message.get("method") not in ("event", "heartbeat", "missed") or
                    type(message.get("params")) is not dict):
                raise ValueError()
            return message
        except (OSError, ValueError, RecursionError):
            self.close()
            raise SpikeError("offline") from None

    def _read_message(self):
        assert self._socket is not None
        deadline = time.monotonic() + 5
        while b"\n" not in self._buffer:
            remaining = deadline - time.monotonic()
            if len(self._buffer) >= MAX_FRAME or remaining <= 0:
                raise ValueError()
            self._socket.settimeout(remaining)
            chunk = self._socket.recv(min(8192, MAX_FRAME - len(self._buffer)))
            if not chunk:
                raise ValueError()
            self._buffer += chunk
        line, self._buffer = self._buffer.split(b"\n", 1)
        return json.loads(line.decode("utf-8"), object_pairs_hook=_json_object,
                          parse_constant=_reject_constant)

    def _connect(self):
        if not sys.platform.startswith("linux") or not hasattr(socket, "SO_PEERCRED"):
            raise SpikeError("unconfigured")
        uid = os.geteuid()
        if uid == 0 or os.getuid() != uid or type(self._path) is not str or not os.path.isabs(self._path):
            raise SpikeError("unconfigured")
        parent, name = os.path.split(self._path)
        directory = None
        try:
            directory = os.open(parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
            info = os.fstat(directory)
            target = os.stat(name, dir_fd=directory, follow_symlinks=False)
            if (stat.S_IMODE(info.st_mode) != 0o700 or info.st_uid != uid or
                    target.st_uid != uid or not stat.S_ISSOCK(target.st_mode)):
                raise SpikeError("unconfigured")
            self._socket = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            self._socket.settimeout(5)
            self._socket.connect("/proc/self/fd/" + str(directory) + "/" + name)
            peer = self._socket.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, struct.calcsize("3i"))
            if struct.unpack("3i", peer)[1] != uid:
                self.close()
                raise SpikeError("unconfigured")

        except (OSError, ValueError):
            self.close()
            raise SpikeError("offline") from None
        finally:
            if directory is not None:
                os.close(directory)


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    if "--enabled" not in args:
        return 0
    try:
        if len(args) != 3 or args.count("--enabled") != 1 or args.count("--socket") != 1:
            raise SpikeError("unconfigured")
        index = args.index("--socket")
        if index == 2 or args[index + 1].startswith("--"):
            raise SpikeError("unconfigured")
        with ReadOnlyClient(args[index + 1]) as client:
            client.request("hello")
            inventory = client.request("terminal.list")
        projection = Projection()
        if not projection.snapshot(0, inventory.get("terminals")):
            raise SpikeError("offline")
        print(json.dumps(projection.view(), separators=(",", ":")))
        return 0
    except SpikeError as exc:
        reason = str(exc) if str(exc) in ("offline", "unconfigured", "incompatible") else "offline"
    except (OSError, ValueError, TypeError, RecursionError):
        reason = "offline"
    print(json.dumps({"connection": reason}, separators=(",", ":")))
    return 1


if __name__ == "__main__":
    sys.exit(main())
