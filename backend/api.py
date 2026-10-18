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
        server.serve_forever()


if __name__ == "__main__":
    main()
