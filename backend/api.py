#!/usr/bin/env python3
"""Private, paired HTTP API for the existing Linux power controller."""

from __future__ import annotations

import argparse
from contextlib import contextmanager
import fcntl
import hashlib
import hmac
import json
import mimetypes
import os
import re
import secrets
import socket
import subprocess
import tempfile
import threading
import time
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit

from http_security import SECURITY_HEADERS, open_web_file


STATE_PATH = Path(os.environ.get("POWER_CONTROL_API_STATE", "/var/lib/power-control-api/state.json"))
WEB_ROOT = Path(os.environ.get("POWER_CONTROL_WEB_ROOT", "/usr/local/share/power-control-web"))
ID_RE = re.compile(r"^[a-zA-Z0-9_-]{1,80}$")
ACTIONS = {"wake", "shutdown", "cancel", "keep", "skip", "applySchedule"}


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str):
        super().__init__(message)
        self.status = status
        self.code = code


def atomic_json(path: Path, value: dict) -> None:
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=".state-", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(value, handle, separators=(",", ":"), sort_keys=True)
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(temporary, 0o600)
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


class ApiState:
    def __init__(self, path: Path):
        self.path = path
        self.lock = threading.RLock()
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with self.transaction(create=True):
            pass

    @contextmanager
    def transaction(self, create: bool = False):
        with self.lock:
            with (self.path.parent / "state.lock").open("a") as handle:
                fcntl.flock(handle, fcntl.LOCK_EX)
                try:
                    if self.path.exists():
                        self.value = json.loads(self.path.read_text(encoding="utf-8"))
                        if self.value.get("version") != 1:
                            raise RuntimeError("Unsupported API state version")
                    elif create:
                        self.value = {
                            "version": 1, "controllerId": secrets.token_hex(12),
                            "tokens": {}, "pairCode": None, "confirmations": {}, "operations": {},
                        }
                        self.save()
                    else:
                        raise RuntimeError("API state is missing")
                    yield
                finally:
                    fcntl.flock(handle, fcntl.LOCK_UN)

    def save(self) -> None:
        atomic_json(self.path, self.value)

    def prune(self) -> None:
        now = time.time()
        self.value["confirmations"] = {
            key: item for key, item in self.value["confirmations"].items()
            if item["expiresAt"] > now
        }
        self.value["operations"] = {
            key: item for key, item in self.value["operations"].items()
            if item["createdAt"] > now - 86400
        }

    def issue_pair_code(self) -> str:
        with self.transaction():
            code = f"{secrets.randbelow(100_000_000):08d}"
            self.value["pairCode"] = {
                "hash": hashlib.sha256(code.encode()).hexdigest(),
                "expiresAt": time.time() + 120,
                "attempts": 0,
            }
            self.save()
            return code

    def pair(self, code: str) -> dict:
        with self.transaction():
            pending = self.value["pairCode"]
            if not pending or pending["expiresAt"] <= time.time():
                raise ApiError(403, "pairing_unavailable", "Generate a new pairing code on the controller.")
            pending["attempts"] += 1
            valid = bool(re.fullmatch(r"\d{8}", code)) and hmac.compare_digest(
                pending["hash"], hashlib.sha256(code.encode()).hexdigest()
            )
            if not valid:
                if pending["attempts"] >= 5:
                    self.value["pairCode"] = None
                self.save()
                raise ApiError(403, "invalid_code", "The pairing code is incorrect or expired.")
            token_id = secrets.token_hex(8)
            token = secrets.token_urlsafe(32)
            self.value["tokens"][token_id] = hashlib.sha256(token.encode()).hexdigest()
            self.value["pairCode"] = None
            self.save()
            return {"controllerId": self.value["controllerId"], "tokenId": token_id, "token": token}

    def authenticate(self, header: str) -> str:
        if not header.startswith("Bearer "):
            raise ApiError(401, "not_paired", "Pair this app with the controller first.")
        digest = hashlib.sha256(header[7:].encode()).hexdigest()
        for token_id, saved in self.value["tokens"].items():
            if hmac.compare_digest(digest, saved):
                return token_id
        raise ApiError(401, "not_paired", "This pairing is no longer valid. Pair again.")


def clean_id(value: str) -> str:
    if not isinstance(value, str) or not ID_RE.fullmatch(value):
        raise ApiError(400, "invalid_id", "Invalid device or operation identifier.")
    return value


def utc_time(epoch: float) -> str:
    return datetime.fromtimestamp(epoch, timezone.utc).isoformat()


class NotificationRelay:
    """Reuse the administrator's ntfy publisher; never accept destinations or credentials over HTTP."""
    manager = Path("/usr/local/sbin/server-power-manager")
    config = Path("/etc/n8n-power.conf")

    def __init__(self, state, adapter):
        self.state, self.adapter = state, adapter
        self.sent = set()
        self.snapshots = {}
        self.last_error = None
        self.last_enabled = False

    def available(self):
        return all(p.is_file() and p.stat().st_uid == 0 and not p.stat().st_mode & 0o022
                   for p in (self.manager, self.config))

    def settings(self, token_id):
        value = self.state.value
        return {"mode": value.get("notificationModes", {}).get(token_id, "normal"),
                "ntfyAvailable": self.available(), "deliveryError": self.last_error,
                "events": value.get("notices", [])[-40:]}

    def add(self, kind, device_id="server", request_id=None):
        events = self.state.value.setdefault("notices", [])
        identifier = request_id or secrets.token_hex(12)
        if any(e["id"] == identifier for e in events):
            return None
        notice = {"id": identifier, "kind": kind, "device": "Controller" if device_id == "server" else "Managed device", "at": utc_time(time.time())}
        events.append(notice)
        self.state.value["notices"] = events[-80:]
        return notice

    def publish(self, notice):
        titles = {
            "command-accepted": "Command accepted", "command-rejected": "Command rejected",
            "command-unconfirmed": "Command result unconfirmed", "schedule-saved": "Schedule saved",
            "shutdown-pending": "Shutdown pending", "shutdown-cleared": "Shutdown no longer pending",
            "device-unavailable": "Device unavailable", "device-reachable": "Device reachable again",
            "scheduled-boot": "Auto boot is coming up", "scheduled-shutdown": "Auto shutdown is coming up",
            "terminal-disconnected": "Terminal disconnected", "test": "Notification test",
        }
        title = titles.get(notice["kind"], "Device update")
        body = "Nodus notification delivery is working." if notice["kind"] == "test" else notice["device"] + ": " + title + ". Open Nodus to check its status."
        subprocess.run([str(self.manager), "alert", title, body, "4"], check=True, timeout=10,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def sample(self, device_id, status):
        current = {"reachability": status.get("reachability"), "pending": (status.get("pending") or {}).get("key")}
        previous = self.snapshots.get(device_id)
        self.snapshots[device_id] = current
        if previous:
            if previous["reachability"] != current["reachability"]:
                self.add("device-reachable" if current["reachability"] == "reachable" else "device-unavailable", device_id)
            if current["reachability"] == "reachable" and previous["pending"] != current["pending"]:
                self.add("shutdown-pending" if current["pending"] else "shutdown-cleared", device_id)
        for kind in ("boot", "shutdown"):
            schedule = (status.get("schedules") or {}).get(kind) or {}
            when = schedule.get("next")
            if when:
                try:
                    seconds = datetime.fromisoformat(when).timestamp() - time.time()
                    if 0 < seconds <= 300:
                        key = hashlib.sha256(f"{device_id}:{kind}:{when}".encode()).hexdigest()
                        self.add("scheduled-" + kind, device_id, "reminder-" + key)
                except (TypeError, ValueError):
                    pass

    def tick(self):
        for device in self.adapter.list_devices()[:16]:
            try:
                status = self.adapter.get_device(device["id"])
                with self.state.transaction():
                    self.sample(device["id"], status)
                    self.state.save()
            except Exception:
                continue
        with self.state.transaction():
            modes = self.state.value.get("notificationModes", {})
            enabled_tokens = [token for token in self.state.value["tokens"] if modes.get(token) == "ntfy"]
            enabled = bool(enabled_tokens)
            enabled_at = min((self.state.value.get("notificationSince", {}).get(token, time.time()) for token in enabled_tokens), default=time.time())
            self.sent.update(self.state.value.get("ntfyDelivered", []))
            notices = list(self.state.value.get("notices", []))
        if not enabled:
            self.sent = {e["id"] for e in notices if e["kind"] != "test"}
            self.last_enabled = False
            return
        if not self.last_enabled:
            # Enabling delivery must not replay old commands or reminders.
            self.sent.update(e["id"] for e in notices if datetime.fromisoformat(e["at"]).timestamp() < enabled_at)
        self.last_enabled = True
        for notice in notices:
            if notice["id"] in self.sent:
                continue
            try:
                self.publish(notice)
                self.last_error = None
                self.sent.add(notice["id"])
                with self.state.transaction():
                    delivered = self.state.value.setdefault("ntfyDelivered", [])
                    delivered.append(notice["id"])
                    self.state.value["ntfyDelivered"] = delivered[-128:]
                    self.state.save()
            except (OSError, subprocess.SubprocessError):
                self.last_error = "ntfy could not deliver an alert. Check the existing publisher configuration on the controller."
                break
        self.sent.intersection_update(e["id"] for e in notices)

    def run(self, stop):
        while not stop.is_set():
            try:
                self.tick()
            except Exception:
                self.last_error = "Notification monitoring could not refresh. Check the controller service."
            stop.wait(30)


class ApiHandler(BaseHTTPRequestHandler):
    server: "ApiServer"

    def setup(self) -> None:
        super().setup()
        self.connection.settimeout(self.server.request_timeout)
        self._receive_deadline = time.monotonic() + self.server.request_timeout
        self._receive_finished = threading.Event()
        self._receive_expired = threading.Event()
        def expire() -> None:
            if not self._receive_finished.is_set():
                self._receive_expired.set()
                try:
                    self.connection.shutdown(socket.SHUT_RD)
                except OSError:
                    pass
        self._receive_timer = threading.Timer(self.server.request_timeout, expire)
        self._receive_timer.daemon = True
        self._receive_timer.start()

    def finish_receiving(self) -> None:
        self._receive_finished.set()
        self._receive_timer.cancel()
        if self._receive_expired.is_set() or time.monotonic() >= self._receive_deadline:
            raise ApiError(408, "request_timeout", "The request timed out. Send the complete request again.")

    def finish(self) -> None:
        self._receive_finished.set()
        self._receive_timer.cancel()
        super().finish()

    def end_headers(self) -> None:
        for name, value in SECURITY_HEADERS:
            self.send_header(name, value)
        super().end_headers()

    def log_message(self, format: str, *args: object) -> None:
        print("power-control-api:", format % args, flush=True)

    def send_json(self, status: int, value: dict) -> None:
        body = json.dumps(value, separators=(",", ":")).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def read_json(self) -> dict:
        if self.headers.get("Content-Type", "").split(";", 1)[0] != "application/json":
            raise ApiError(415, "json_required", "Send a JSON request.")
        try:
            size = int(self.headers.get("Content-Length", ""))
        except ValueError as exc:
            raise ApiError(400, "invalid_body", "Invalid request size.") from exc
        if size < 2 or size > 16384:
            raise ApiError(413, "invalid_body", "Request is too large or empty.")
        try:
            raw = self.rfile.read(size)
            self.finish_receiving()
            if len(raw) != size:
                raise ApiError(400, "invalid_body", "The request body is incomplete.")
            value = json.loads(raw)
        except TimeoutError as exc:
            raise ApiError(408, "request_timeout", "The request timed out. Send the complete request again.") from exc
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ApiError(400, "invalid_body", "Invalid JSON request.") from exc
        if not isinstance(value, dict):
            raise ApiError(400, "invalid_body", "Request must be an object.")
        return value

    def handle_request(self, method: str) -> None:
        try:
            if self._receive_expired.is_set() or time.monotonic() >= self._receive_deadline:
                raise ApiError(408, "request_timeout", "The request timed out. Send the complete request again.")
            path = unquote(urlsplit(self.path).path)
            if path == "/v1/health" and method == "GET":
                self.send_json(200, {"apiVersion": 1})
                return
            if path == "/v1/pair" and method == "POST":
                body = self.read_json()
                if set(body) != {"code"} or not isinstance(body["code"], str):
                    raise ApiError(400, "invalid_body", "Enter the controller pairing code.")
                self.send_json(200, self.server.state.pair(body["code"]))
                return
            # Receive caller-controlled bytes before acquiring shared state locks.
            body = self.read_json() if method == "POST" else None
            with self.server.state.transaction():
                token_id = self.server.state.authenticate(self.headers.get("Authorization", ""))
                if path == "/v1/notifications" and method in {"GET", "POST"}:
                    if method == "POST":
                        if set(body) != {"mode"} or body["mode"] not in ("off", "normal", "ntfy"):
                            raise ApiError(400, "invalid_input", "Choose Normal, ntfy, or Off.")
                        if body["mode"] == "ntfy" and not self.server.notifications.available():
                            raise ApiError(409, "not_configured", "The existing ntfy publisher is not configured on this controller.")
                        self.server.state.value.setdefault("notificationModes", {})[token_id] = body["mode"]
                        if body["mode"] == "ntfy":
                            self.server.state.value.setdefault("notificationSince", {})[token_id] = time.time()
                        self.server.state.save()
                    self.send_json(200, self.server.notifications.settings(token_id))
                    return
                if path == "/v1/notifications/test" and method == "POST":
                    if body:
                        raise ApiError(400, "invalid_input", "The notification test takes no extra settings.")
                    tests = self.server.state.value.setdefault("notificationTests", {})
                    if time.time() - tests.get(token_id, 0) < 60:
                        raise ApiError(429, "rate_limited", "Wait a minute before sending another test.")
                    tests[token_id] = time.time()
                    self.server.notifications.add("test")
                    self.server.state.save()
                    self.send_json(200, self.server.notifications.settings(token_id))
                    return
                if path == "/v1/notifications/terminal" and method == "POST":
                    if set(body) != {"deviceId"}:
                        raise ApiError(400, "invalid_input", "Choose the disconnected terminal device.")
                    device_id = clean_id(body["deviceId"])
                    if not any(d["id"] == device_id for d in self.server.adapter.list_devices()):
                        raise ApiError(404, "not_found", "Device not found.")
                    key = hashlib.sha256(f"terminal:{token_id}:{device_id}:{int(time.time() // 60)}".encode()).hexdigest()
                    self.server.notifications.add("terminal-disconnected", device_id, key)
                    self.server.state.save()
                    self.send_json(200, {"recorded": True})
                    return
                if path == "/v1/devices" and method == "GET":
                    self.send_json(200, {"controllerId": self.server.state.value["controllerId"], "devices": self.server.adapter.list_devices()})
                    return
                if path == "/v1/unpair" and method == "POST":
                    if body:
                        raise ApiError(400, "invalid_body", "Unpair takes no extra settings.")
                    del self.server.state.value["tokens"][token_id]
                    self.server.state.save()
                    self.send_json(200, {"unpaired": True})
                    return
                if path.startswith("/v1/devices/") and method == "GET":
                    device_id = clean_id(path.removeprefix("/v1/devices/"))
                    self.send_json(200, self.server.adapter.get_device(device_id))
                    return
                if path == "/v1/operations/prepare" and method == "POST":
                    self.prepare(token_id, body)
                    return
                if path == "/v1/operations/execute" and method == "POST":
                    self.execute(token_id, body)
                    return
                if path.startswith("/v1/operations/") and method == "GET":
                    request_id = clean_id(path.removeprefix("/v1/operations/"))
                    record = self.server.state.value["operations"].get(request_id)
                    if not record or record["tokenId"] != token_id:
                        raise ApiError(404, "not_found", "Operation not found.")
                    self.send_json(200, self.operation_response(record))
                    return
            raise ApiError(404, "not_found", "Endpoint not found.")
        except ApiError as exc:
            self.send_json(exc.status, {"error": {"code": exc.code, "message": str(exc)}})
        except ValueError as exc:
            self.send_json(400, {"error": {"code": "invalid_input", "message": str(exc)}})
        except Exception as exc:
            self.log_error("Internal failure: %s", type(exc).__name__)
            self.send_json(500, {"error": {"code": "internal", "message": "Controller error. Refresh before retrying."}})

    def prepare(self, token_id: str, body: dict) -> None:
        if set(body) != {"deviceId", "action", "params"} or not isinstance(body["params"], dict):
            raise ApiError(400, "invalid_body", "Invalid operation request.")
        device_id = clean_id(body["deviceId"])
        action = body["action"]
        if not isinstance(action, str) or action not in ACTIONS:
            raise ApiError(400, "invalid_action", "Unsupported operation.")
        details = self.server.adapter.prepare(device_id, action, body["params"])
        if isinstance(details, str):
            details = {"summary": details}
        self.server.state.prune()
        confirmation_id = secrets.token_urlsafe(24)
        expires = time.time() + 120
        self.server.state.value["confirmations"][confirmation_id] = {
            "tokenId": token_id, "deviceId": device_id, "action": action,
            "params": body["params"], "expiresAt": expires,
        }
        self.server.state.save()
        self.send_json(200, {"confirmationId": confirmation_id, "expiresAt": utc_time(expires), **details})

    def execute(self, token_id: str, body: dict) -> None:
        if set(body) != {"confirmationId", "requestId"} or not isinstance(body["confirmationId"], str):
            raise ApiError(400, "invalid_body", "Invalid confirmation request.")
        request_id = clean_id(body["requestId"])
        state = self.server.state
        previous = state.value["operations"].get(request_id)
        if previous:
            if previous["tokenId"] != token_id:
                raise ApiError(409, "request_id_used", "This request ID belongs to another pairing.")
            self.send_json(200, self.operation_response(previous))
            return
        confirmation = state.value["confirmations"].get(body["confirmationId"])
        if not confirmation or confirmation["tokenId"] != token_id or confirmation["expiresAt"] <= time.time():
            raise ApiError(409, "confirmation_expired", "Confirmation expired. Review the action again.")
        del state.value["confirmations"][body["confirmationId"]]
        record = {"tokenId": token_id, "createdAt": time.time(), "state": "unconfirmed", "result": None}
        state.value["operations"][request_id] = record
        state.save()
        try:
            result = self.server.adapter.execute(confirmation["deviceId"], confirmation["action"], confirmation["params"])
        except ApiError as exc:
            record.update(state="rejected", result={"code": exc.code, "message": str(exc)})
        except Exception as exc:
            self.log_error("Operation failure: %s", type(exc).__name__)
            record.update(state="unconfirmed", result={"message": "Outcome unknown. Refresh before repeating."})
        else:
            record.update(state="acknowledged", result=result)
        kind = "schedule-saved" if record["state"] == "acknowledged" and confirmation["action"] == "applySchedule" else "command-" + ("accepted" if record["state"] == "acknowledged" else record["state"])
        self.server.notifications.add(kind, confirmation["deviceId"], request_id)
        state.save()
        self.send_json(200, self.operation_response(record))

    @staticmethod
    def operation_response(record: dict) -> dict:
        return {"state": record["state"], "result": record["result"]}

    def do_GET(self) -> None:
        try:
            self.finish_receiving()
        except ApiError as exc:
            self.send_json(exc.status, {"error": {"code": exc.code, "message": str(exc)}})
            return
        if not urlsplit(self.path).path.startswith("/v1/"):
            self.serve_static()
            return
        self.handle_request("GET")

    def serve_static(self) -> None:
        relative = unquote(urlsplit(self.path).path).lstrip("/") or "index.html"
        try:
            handle, name = open_web_file(WEB_ROOT, relative)
        except (OSError, ValueError):
            self.send_error(404)
            return
        with handle:
            size = os.fstat(handle.fileno()).st_size
            content_type = mimetypes.guess_type(name)[0] or "application/octet-stream"
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(size))
            self.send_header("X-Content-Type-Options", "nosniff")
            no_cache = Path(name).suffix == ".html" or name == "manifest.json"
            self.send_header("Cache-Control", "no-cache" if no_cache else "public, max-age=3600")
            self.end_headers()
            while chunk := handle.read(64 * 1024):
                self.wfile.write(chunk)

    def do_POST(self) -> None:
        self.handle_request("POST")


class ApiServer(ThreadingHTTPServer):
    def __init__(self, address: tuple[str, int], adapter, state: ApiState, *, max_workers: int = 32, request_timeout: float = 10):
        self._request_slots = threading.BoundedSemaphore(max_workers)
        self.request_timeout = request_timeout
        super().__init__(address, ApiHandler)
        self.adapter = adapter
        self.state = state
        self.notifications = NotificationRelay(state, adapter)

    def process_request(self, request, client_address) -> None:
        if not self._request_slots.acquire(blocking=False):
            body = b'{"error":{"code":"busy","message":"Controller is busy. Try again shortly."}}'
            protection = b"".join((name + ": " + value + "\r\n").encode() for name, value in SECURITY_HEADERS)
            try:
                request.settimeout(1)
                request.sendall(b"HTTP/1.0 503 Service Unavailable\r\nContent-Type: application/json\r\n"
                                b"Connection: close\r\nRetry-After: 1\r\nCache-Control: no-store\r\nX-Content-Type-Options: nosniff\r\n" + protection + b"Content-Length: " + str(len(body)).encode() + b"\r\n\r\n" + body)
            except OSError:
                pass
            finally:
                self.shutdown_request(request)
            return
        try:
            super().process_request(request, client_address)
        except BaseException:
            self._request_slots.release()
            raise

    def process_request_thread(self, request, client_address) -> None:
        try:
            super().process_request_thread(request, client_address)
        finally:
            self._request_slots.release()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["serve", "pair", "list-pairings", "revoke"])
    parser.add_argument("value", nargs="?")
    parser.add_argument("--port", type=int, default=8766)
    args = parser.parse_args()
    os.umask(0o077)
    state = ApiState(STATE_PATH)
    if args.command == "pair":
        print("Pairing code (valid for 2 minutes):", state.issue_pair_code())
    elif args.command == "list-pairings":
        with state.transaction():
            print("\n".join(state.value["tokens"]) or "No paired apps")
    elif args.command == "revoke":
        with state.transaction():
            if not args.value or args.value not in state.value["tokens"]:
                parser.error("Provide a pairing ID from list-pairings")
            del state.value["tokens"][args.value]
            state.save()
    else:
        from legacy_v4 import LegacyV4Adapter
        server = ApiServer(("127.0.0.1", args.port), LegacyV4Adapter(), state)
        stop = threading.Event()
        threading.Thread(target=server.notifications.run, args=(stop,), daemon=True).start()
        try:
            server.serve_forever()
        finally:
            stop.set()
            server.server_close()


if __name__ == "__main__":
    main()
