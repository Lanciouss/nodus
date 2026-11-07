"""Linux-only, bounded output for disposable probe children."""
from dataclasses import dataclass
import os
import selectors
import signal
import subprocess
import time

CAPTURE_LIMIT = 65536
FILE_LIMIT = 8 * 1024 * 1024
JSON_LIMIT = 262144


@dataclass
class Capture:
    returncode: int
    stdout: str
    stderr: str
    pid: int
    timed_out: bool = False
    truncated: bool = False


def bounded_run(command, *, timeout, limit=CAPTURE_LIMIT, env=None, pass_fds=()):
    """Discard incomplete capture; kill/reap only this newly owned process group."""
    if limit < 1 or timeout <= 0:
        raise ValueError('positive capture limit and timeout required')
    proc = subprocess.Popen(command, stdin=subprocess.DEVNULL,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            start_new_session=True, env=env, pass_fds=pass_fds)
    assert proc.stdout is not None and proc.stderr is not None
    stdout, stderr = proc.stdout, proc.stderr
    buffers = [bytearray(), bytearray()]
    size = 0
    timed_out = truncated = False
    deadline = time.monotonic() + timeout
    try:
        with selectors.DefaultSelector() as selector:
            for index, stream in enumerate((stdout, stderr)):
                os.set_blocking(stream.fileno(), False)
                selector.register(stream, selectors.EVENT_READ, index)
            while True:
                # WNOWAIT retains the leader PID until cleanup, preventing PID reuse.
                exited = os.waitid(os.P_PID, proc.pid, os.WEXITED | os.WNOHANG | os.WNOWAIT)
                if exited is not None and not selector.get_map():
                    break
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    timed_out = True
                    break
                for key, _ in selector.select(min(remaining, 0.05)):
                    chunk = os.read(key.fd, min(8192, limit - size + 1))
                    if not chunk:
                        selector.unregister(key.fileobj)
                        continue
                    size += len(chunk)
                    if size > limit:
                        truncated = True
                        break
                    buffers[key.data].extend(chunk)
                if truncated:
                    break
    finally:
        # Includes descendants that retained a pipe after the leader exited.
        # The leader has not been reaped, so this cannot target a reused PGID.
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        stdout.close()
        stderr.close()
        returncode = proc.wait(timeout=2)
    if timed_out or truncated:
        # A collection boundary might split a credential: never export fragments.
        buffers = [bytearray(), bytearray()]
    return Capture(returncode, buffers[0].decode('utf-8', 'replace'), buffers[1].decode('utf-8', 'replace'),
                   proc.pid, timed_out=timed_out, truncated=truncated)


def read_bounded(path, *, limit=CAPTURE_LIMIT):
    """Read at most limit+1 bytes; omit content if a credential might be split."""
    if limit < 1:
        raise ValueError('positive file read limit required')
    with path.open('rb') as stream:
        data = stream.read(limit + 1)
    truncated = len(data) > limit
    return ('' if truncated else data.decode('utf-8', 'replace'), truncated)


def checked_stdout(command, *, timeout, limit=CAPTURE_LIMIT):
    result = bounded_run(command, timeout=timeout, limit=limit)
    if result.returncode or result.timed_out or result.truncated:
        raise RuntimeError(f'bounded command failed: exit={result.returncode}, '
                           f'timeout={result.timed_out}, output_truncated={result.truncated}')
    return result.stdout


def apply_file_limit(limit=FILE_LIMIT):
    """Call only in the disposable namespace (or a newly owned test child)."""
    import resource
    if limit < 1:
        raise ValueError('positive storage limit required')
    _, hard = resource.getrlimit(resource.RLIMIT_FSIZE)
    if hard != resource.RLIM_INFINITY:
        limit = min(limit, hard)
    resource.setrlimit(resource.RLIMIT_FSIZE, (limit, limit))
    return limit
