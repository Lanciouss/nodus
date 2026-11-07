"""Private, bounded CONNECT egress; never inspect TLS or log request content."""
from contextlib import contextmanager, suppress
import ipaddress
import json
import os
import re
import select
import socket
import stat
import struct
import subprocess
import sys
import threading
import time

ALLOWED = frozenset(("agentrouter.org", "chatgpt.com", "api.openai.com"))
HEADER_LIMIT = 8192


def _target(raw):
    if len(raw) > HEADER_LIMIT or not raw.endswith(b"\r\n\r\n"):
        raise ValueError("denied")
    lines = raw[:-4].split(b"\r\n")
    match = re.fullmatch(rb"CONNECT ([a-z.]+):443 HTTP/1\.1", lines[0])
    if not match or (host := match[1].decode()) not in ALLOWED:
        raise ValueError("denied")
    seen = set()
    for line in lines[1:]:
        header = re.fullmatch(rb"([!#$%&'*+.^_`|~0-9A-Za-z-]+):([\x20-\x7e\t]*)", line)
        if not header:
            raise ValueError("denied")
        name, value = header[1].lower(), header[2].strip()
        if name in seen or name in (b"content-length", b"transfer-encoding"):
            raise ValueError("denied")
        if name == b"host" and value != (host + ":443").encode():
            raise ValueError("denied")
        seen.add(name)
    return host


def _public(value):
    try:
        ip = ipaddress.ip_address(value)
        return ("%" not in value and ip.is_global and not ip.is_multicast
                and not ip.is_reserved and not getattr(ip, "ipv4_mapped", None)
                and not getattr(ip, "sixtofour", None) and not getattr(ip, "teredo", None))
    except ValueError:
        return False


LIFETIME = 75
MAX_CONNECTIONS = 8
UNIX_PATH = "/run/egress.sock"
DENIED = b"HTTP/1.1 403 Forbidden\r\nContent-Length: 0\r\n\r\n"


def _remaining(deadline, cap=2.0):
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise TimeoutError
    return min(remaining, cap)


def _request(client, deadline):
    raw = b""
    while b"\r\n\r\n" not in raw:
        client.settimeout(_remaining(deadline, LIFETIME))
        chunk = client.recv(HEADER_LIMIT - len(raw))
        if not chunk:
            raise ValueError("denied")
        raw += chunk
    _no_pending(client)
    return _target(raw)


def _no_pending(client):
    if select.select([client], [], [], 0)[0]:
        raise ValueError("unsolicited data or closed client")


def _resolve(host, deadline):
    # A killable child avoids leaving an uncancellable getaddrinfo thread behind.
    code = ("import socket,json,sys; a=sorted({x[4][0] for x in "
            "socket.getaddrinfo(sys.argv[1],443,type=socket.SOCK_STREAM)}); "
            "assert len(a)<=64; print(json.dumps(a))")
    result = subprocess.run([sys.executable, "-I", "-S", "-c", code, host],
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                            text=True, check=True, timeout=_remaining(deadline), env={}, cwd="/")
    addresses = json.loads(result.stdout)
    if not addresses or not all(_public(ip) for ip in addresses):
        raise ValueError("denied")
    return sorted(addresses, key=lambda ip: ipaddress.ip_address(ip).version)


def _connect(host, deadline, stop):
    for ip in _resolve(host, deadline):
        if stop.is_set():
            raise OSError("closed")
        peer = socket.socket(socket.AF_INET6 if ":" in ip else socket.AF_INET, socket.SOCK_STREAM)
        try:
            peer.settimeout(_remaining(deadline))
            peer.connect((ip, 443))  # Validated numeric IP: never resolve again.
            return peer
        except OSError:
            peer.close()
    raise OSError("unreachable")


def _relay(left, right, deadline, stop):
    other, pending, live = {left: right, right: left}, {left: b"", right: b""}, [left, right]
    left.setblocking(False)
    right.setblocking(False)
    while (live or any(pending.values())) and not stop.is_set():
        readable, writable, _ = select.select(
            [s for s in live if not pending[other[s]]],
            [s for s in pending if pending[s]], [], _remaining(deadline, 0.1))
        for dest in writable:
            with suppress(BlockingIOError):
                pending[dest] = pending[dest][dest.send(pending[dest]):]
        for source in readable:
            with suppress(BlockingIOError):
                data = source.recv(16384)
                if data:
                    pending[other[source]] = data
                else:
                    live.remove(source)
                    other[source].shutdown(socket.SHUT_WR)


class _Server:
    def __init__(self, listener):
        self.listener, self.counts, self.workers = listener, {}, {}
        self.connection_attempts = 0
        self.port = listener.getsockname()[1] if listener.family == socket.AF_INET else None
        self.stop, self.lock = threading.Event(), threading.Lock()
        self.slots = threading.BoundedSemaphore(MAX_CONNECTIONS)
        listener.listen(MAX_CONNECTIONS)
        listener.settimeout(0.1)
        self.thread = threading.Thread(target=self._accept, name="egress-accept")
        self.thread.start()

    def _accept(self):
        while not self.stop.is_set():
            with self.lock:
                for worker in list(self.workers):
                    if not worker.is_alive():
                        worker.join()
                        self.workers.pop(worker)
            try:
                client, _ = self.listener.accept()
            except OSError:
                continue
            with self.lock:
                self.connection_attempts += 1
            uid = os.getuid()
            if self.listener.family == socket.AF_UNIX:
                uid = struct.unpack("3i", client.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))[1]
            if uid != os.getuid() or not self.slots.acquire(False):
                client.close()
                continue
            worker = threading.Thread(target=self._serve, args=(client, time.monotonic() + LIFETIME), name="egress-client")
            with self.lock:
                self.workers[worker] = client
            worker.start()

    def _serve(self, client, deadline):
        established = self.port is not None
        try:
            with client:
                try:
                    if self.port is not None:
                        with socket.socket(socket.AF_UNIX) as peer:
                            peer.settimeout(_remaining(deadline))
                            peer.connect(UNIX_PATH)
                            _relay(client, peer, deadline, self.stop)
                        return
                    host = _request(client, deadline)
                    with _connect(host, deadline, self.stop) as peer:
                        _no_pending(client)
                        with self.lock:
                            self.counts[host] = self.counts.get(host, 0) + 1
                        client.settimeout(_remaining(deadline))
                        client.sendall(b"HTTP/1.1 200 Connection Established\r\n\r\n")
                        established = True
                        _relay(client, peer, deadline, self.stop)
                except (OSError, ValueError, subprocess.SubprocessError):
                    if not established:
                        with suppress(OSError):
                            client.settimeout(_remaining(deadline))
                            client.sendall(DENIED)
        finally:
            self.slots.release()

    def close(self):
        self.stop.set()
        self.listener.close()
        self.thread.join(1)
        with self.lock:
            workers = list(self.workers.items())
        for _, client in workers:
            with suppress(OSError):
                client.shutdown(socket.SHUT_RDWR)
        end = time.monotonic() + 5
        for worker, _ in workers:
            worker.join(max(0, end - time.monotonic()))
        if self.thread.is_alive() or any(worker.is_alive() for worker, _ in workers):
            raise RuntimeError("egress shutdown deadline exceeded")
        with self.lock:
            self.workers.clear()


@contextmanager
def unix_proxy(path: str):
    """Require an existing same-UID 0700 directory; yield hostname counts."""
    if os.getuid() == 0 or os.geteuid() != os.getuid():
        raise PermissionError("non-root matching UID required")
    directory, name = os.path.split(os.path.abspath(path))
    fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    bound = False
    try:
        info = os.fstat(fd)
        if info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) != 0o700:
            raise PermissionError("same-UID 0700 directory required")
        with socket.socket(socket.AF_UNIX) as listener:
            listener.bind(f"/proc/self/fd/{fd}/{name}")
            bound = True
            os.chmod(name, 0o600, dir_fd=fd)
            server = _Server(listener)
            try:
                yield server
            finally:
                server.close()
    finally:
        try:
            if bound:
                with suppress(FileNotFoundError):
                    os.unlink(name, dir_fd=fd)
        finally:
            os.close(fd)


def bridge():
    """Call only INSIDE the sandbox netns; forward loopback to /run/egress.sock."""
    if os.getuid() == 0 or os.geteuid() != os.getuid():
        raise PermissionError("non-root matching UID required")
    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        listener.bind(("127.0.0.1", 0))
        return _Server(listener)
    except BaseException:
        listener.close()
        raise
