#!/usr/bin/env python3
"""Private, paired HTTP API for the existing Linux power controller."""

from __future__ import annotations

import argparse
from contextlib import contextmanager
import fcntl
import hashlib
import hmac
import http.client
import ipaddress
import json
import mimetypes
import os
import re
import secrets
import socket
import ssl
import subprocess
import tempfile
import threading
import time
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit

from http_security import SECURITY_HEADERS, open_web_file
from owner_accounts import AccountError, account_request, reset_owner_password, retire_owner_sessions, sync_owner_notifications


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
                session = self.value.get("ownerSessions", {}).get(token_id)
                if session and session["expiresAt"] <= time.time():
                    raise ApiError(401, "session_expired", "Your sign-in expired. Sign in again.")
                return token_id
        raise ApiError(401, "not_paired", "This pairing is no longer valid. Pair again.")


def clean_id(value: str) -> str:
    if not isinstance(value, str) or not ID_RE.fullmatch(value):
        raise ApiError(400, "invalid_id", "Invalid device or operation identifier.")
    return value


def utc_time(epoch: float) -> str:
    return datetime.fromtimestamp(epoch, timezone.utc).isoformat()


def ntfy_destination(data, previous=None):
    if not isinstance(data, dict) or set(data) - {"server", "topic", "token"} or not {"server", "topic"} <= set(data):
        raise ApiError(400, "invalid_input", "Enter an ntfy HTTPS server and topic.")
    server, topic = data["server"], data["topic"]
    try:
        if not isinstance(server, str) or len(server) > 256 or re.search(r"[\s\\]", server):
            raise ValueError()
        url = urlsplit(server)
        host = (url.hostname or "").encode("idna").decode().lower().rstrip(".")
        if url.scheme != "https" or not host or url.username is not None or url.password is not None or url.query or url.fragment or url.path not in ("", "/") or url.port is not None and not 1 <= url.port <= 65535:
            raise ValueError()
        try:
            address = ipaddress.ip_address(host)
        except ValueError:
            address = None
            if ":" in host or not re.fullmatch(r"[a-z0-9](?:[a-z0-9.-]*[a-z0-9])?", host) or "." not in host or host.endswith((".local", ".localhost")):
                raise ValueError()
        if address is not None and (not address.is_global or address.is_multicast):
            raise ValueError()
        server = "https://" + ("[" + host + "]" if ":" in host else host) + (":" + str(url.port) if url.port and url.port != 443 else "")
    except (ValueError, UnicodeError):
        raise ApiError(400, "invalid_input", "Use an HTTPS server address without a topic path, sign-in details, or query.") from None
    if not isinstance(topic, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", topic):
        raise ApiError(400, "invalid_input", "Use a topic of 1–64 letters, numbers, dashes, or underscores.")
    token = data.get("token", "")
    if not isinstance(token, str) or token and not re.fullmatch(r"[A-Za-z0-9._~+/-]{1,512}", token):
        raise ApiError(400, "invalid_input", "Enter a valid ntfy access token without spaces or line breaks.")
    if "token" not in data and previous and previous["server"] == server and previous["topic"] == topic:
        token = previous.get("token", "")
    return {"server": server, "topic": topic, "token": token}


def publish_ntfy(destination, title, message):
    url = urlsplit(destination["server"])
    host, port = url.hostname, url.port or 443
    addresses = {item[4][0] for item in socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)}
    if not addresses:
        raise OSError("No ntfy address")
    for value in addresses:
        address = ipaddress.ip_address(value)
        tailnet = host.endswith(".ts.net") and (address in ipaddress.ip_network("100.64.0.0/10") or address in ipaddress.ip_network("fd7a:115c:a1e0::/48")) and str(address) != "100.100.100.100"
        if not tailnet and (not address.is_global or address.is_multicast):
            raise OSError("ntfy destination is not a public or Tailscale address")
    # Pin the checked address while retaining hostname verification and TLS SNI.
    connection = http.client.HTTPSConnection(host, port, timeout=8)
    raw = socket.create_connection((sorted(addresses)[0], port), timeout=8)
    try:
        connection.sock = ssl.create_default_context().wrap_socket(raw, server_hostname=host)
        body = json.dumps({"topic": destination["topic"], "title": title, "message": message, "priority": 4}).encode()
        headers = {"Content-Type": "application/json"}
        if destination.get("token"):
            headers["Authorization"] = "Bearer " + destination["token"]
        connection.request("POST", "/", body=body, headers=headers)
        response = connection.getresponse()
        if not 200 <= response.status < 300:
            raise OSError("ntfy rejected the message")
    finally:
        connection.close()
        raw.close()


class NotificationRelay:
    """Pairing-scoped ntfy destinations, with the existing administrator publisher as fallback."""
    manager = Path("/usr/local/sbin/server-power-manager")
    config = Path("/etc/n8n-power.conf")

    def __init__(self, state, adapter):
        self.state, self.adapter = state, adapter
        self.sent = set()
        self.snapshots = {}
        self.last_error = None
        self.last_enabled = False
        self.custom_errors = {}

    def available(self):
        return all(p.is_file() and p.stat().st_uid == 0 and not p.stat().st_mode & 0o022
                   for p in (self.manager, self.config))

    def settings(self, token_id):
        value = self.state.value
        destination = value.get("notificationDestinations", {}).get(token_id)
        return {"mode": value.get("notificationModes", {}).get(token_id, "normal"),
                "ntfyAvailable": bool(destination) or self.available(), "serverPublisherAvailable": self.available(),
                "ntfy": {"server": destination["server"], "topic": destination["topic"], "hasToken": bool(destination.get("token"))} if destination else None,
                "deliveryError": self.custom_errors.get(token_id) if destination else self.last_error,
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

    def publish(self, notice, destination=None):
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
        if destination:
            publish_ntfy(destination, title, body)
            return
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

    def publish_custom(self):
        failed_groups = set()
        with self.state.transaction():
            value = self.state.value
            destinations = {token: config for token, config in value.get("notificationDestinations", {}).items() if token in value["tokens"] and value.get("notificationModes", {}).get(token) == "ntfy"}
            notices = list(value.get("notices", []))
        for token, destination in destinations.items():
            for notice in notices:
                with self.state.transaction():
                    value = self.state.value
                    if token not in value["tokens"] or value.get("notificationModes", {}).get(token) != "ntfy" or value.get("notificationDestinations", {}).get(token) != destination:
                        break
                    peers = {key for key in value.get("ownerSessions", {}) if key in value["tokens"] and value.get("notificationModes", {}).get(key) == "ntfy" and value.get("notificationDestinations", {}).get(key) == destination} if token in value.get("ownerSessions", {}) else {token}
                    group = ('owner', json.dumps(destination, sort_keys=True)) if token in value.get('ownerSessions', {}) else ('pairing', token)
                    if group in failed_groups:
                        break
                    delivered = {item for key in peers for item in value.get("ntfyCustomDelivered", {}).get(key, [])}
                    if notice["id"] in delivered or datetime.fromisoformat(notice["at"]).timestamp() < value.get("notificationSince", {}).get(token, time.time()):
                        continue
                try:
                    self.publish(notice, destination)
                    with self.state.transaction():
                        for key in peers:
                            self.custom_errors.pop(key, None)
                            if self.state.value.get("notificationDestinations", {}).get(key) == destination and key in self.state.value["tokens"]:
                                receipts = self.state.value.setdefault("ntfyCustomDelivered", {}).setdefault(key, [])
                                receipts.append(notice["id"])
                                self.state.value["ntfyCustomDelivered"][key] = receipts[-128:]
                        self.state.save()
                except (OSError, http.client.HTTPException):
                    failed_groups.add(group)
                    for key in peers:
                        self.custom_errors[key] = "ntfy could not publish. Check your HTTPS server, topic, access token, and the controller’s network connection."
                    break

    def tick(self):
        self.publish_custom()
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
            enabled_tokens = [token for token in self.state.value["tokens"] if modes.get(token) == "ntfy" and token not in self.state.value.get("notificationDestinations", {})]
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

    def send_error(self, code, message=None, explain=None):
        # Parser errors can precede self.path and echo the entire request line.
        words = getattr(self, 'raw_requestline', b'').decode('iso-8859-1').split(None, 2)
        target = words[1] if len(words) > 1 else getattr(self, 'path', '')
        if target.startswith('//'):
            target = '/' + target.lstrip('/')
        try:
            private = unquote(urlsplit(target).path).startswith('/v1/ai-review-queue')
        except ValueError:
            private = True  # An unparseable target is not safe to echo.
        if private:
            message = explain = None
        super().send_error(code, message, explain)

    def log_request(self, code='-', size='-'):
        try:
            path = unquote(urlsplit(self.path).path)
        except (AttributeError, ValueError):
            self.log_message('Invalid request target %s', code)
            return
        if path.startswith(('/v1/agent-hub', '/v1/ai-connections', '/v1/ai-review-queue')):
            self.log_message('Private AI request %s', code)
        else:
            super().log_request(code, size)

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
        if self.command != 'HEAD':
            self.wfile.write(body)

    def read_json(self, limit: int = 16384) -> dict:
        if self.headers.get("Content-Type", "").split(";", 1)[0] != "application/json":
            raise ApiError(415, "json_required", "Send a JSON request.")
        try:
            size = int(self.headers.get("Content-Length", ""))
        except ValueError as exc:
            raise ApiError(400, "invalid_body", "Invalid request size.") from exc
        if size < 2 or size > limit:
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
            try:
                path = unquote(urlsplit(self.path).path)
            except ValueError:
                raise ApiError(400, "invalid_input", "Invalid request target.") from None
            if path == "/v1/ai-review-queue" or path.startswith("/v1/ai-review-queue/"):
                from ai_review_queue import handle_review_queue
                handle_review_queue(self, path, method)
                return
            if path == "/v1/ai-connections" or path.startswith("/v1/ai-connections/"):
                from ai_connections_http import handle_connections
                handle_connections(self, path, method)
                return
            if path == "/v1/agent-hub" or path.startswith("/v1/agent-hub/"):
                self.agent_hub_request(path, method)
                return
            if path == "/v1/account" or path.startswith("/v1/account/"):
                body = self.read_json(65536) if method == "POST" else None
                self.send_json(200, account_request(self.server.state, path, method, body, self.headers.get("Authorization", "")))
                return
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
                        if set(body) == {"ntfy"}:
                            destinations = self.server.state.value.setdefault("notificationDestinations", {})
                            if body["ntfy"] is None:
                                destinations.pop(token_id, None)
                                if self.server.state.value.get("notificationModes", {}).get(token_id) == "ntfy" and not self.server.notifications.available():
                                    self.server.state.value["notificationModes"][token_id] = "normal"
                            else:
                                destinations[token_id] = ntfy_destination(body["ntfy"], destinations.get(token_id))
                                self.server.state.value.setdefault("notificationModes", {})[token_id] = "ntfy"
                            self.server.state.value.setdefault("ntfyCustomDelivered", {}).pop(token_id, None)
                            self.server.notifications.custom_errors.pop(token_id, None)
                            self.server.state.value.setdefault("notificationSince", {})[token_id] = time.time()
                            self.server.state.save()
                        elif set(body) != {"mode"} or body["mode"] not in ("off", "normal", "ntfy"):
                            raise ApiError(400, "invalid_input", "Choose Normal, ntfy, or Off.")
                        elif body["mode"] == "ntfy" and not self.server.notifications.settings(token_id)["ntfyAvailable"]:
                            raise ApiError(409, "not_configured", "The existing ntfy publisher is not configured on this controller.")
                        else:
                            self.server.state.value.setdefault("notificationModes", {})[token_id] = body["mode"]
                            if body["mode"] == "ntfy":
                                self.server.state.value.setdefault("notificationSince", {})[token_id] = time.time()
                            self.server.state.save()
                    if method == "POST":
                        sync_owner_notifications(self.server.state, token_id)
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
                    for key in ("notificationModes", "notificationSince", "notificationTests", "notificationDestinations", "ntfyCustomDelivered"):
                        self.server.state.value.get(key, {}).pop(token_id, None)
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
        except (ApiError, AccountError) as exc:
            self.send_json(exc.status, {"error": {"code": exc.code, "message": str(exc)}})
        except ValueError as exc:
            self.send_json(400, {"error": {"code": "invalid_input", "message": str(exc)}})
        except Exception as exc:
            self.log_error("Internal failure: %s", type(exc).__name__)
            self.send_json(500, {"error": {"code": "internal", "message": "Controller error. Refresh before retrying."}})

    def agent_hub_request(self, path, method):
        # No file I/O while holding the controller lock; authorize again before reply.
        def authorize():
            identifier = self.server.state.authenticate(self.headers.get("Authorization", ""))
            if identifier not in self.server.state.value.get("ownerSessions", {}):
                raise ApiError(403, "owner_required", "Sign in to the owner account.")
        with self.server.state.transaction():
            authorize()
        if path not in ("/v1/agent-hub", "/v1/agent-hub/events"):
            raise ApiError(404, "not_found", "Endpoint not found.")
        if method != "GET":
            raise ApiError(405, "read_only", "Agent Hub is read-only.")
        try:
            from agent_hub import SnapshotReader
        except ImportError:
            raise ApiError(503, "module_unavailable", "Agent Hub module is unavailable.") from None
        reader = getattr(self.server, 'agent_hub', None) or SnapshotReader(None, 0)
        events = path.endswith('/events')
        try:
            prepared = reader.prepare_response(events=events, query=urlsplit(self.path).query)
        except ValueError:
            raise ApiError(400, "invalid_input", "Invalid Agent Hub query.") from None
        with self.server.state.transaction():
            authorize()
            self.send_json(200, reader.project_response(prepared, events=events))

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

    def __getattr__(self, name):
        # BaseHTTPRequestHandler otherwise sends 501 before the private route's
        # owner/target guards for unknown methods (including TRACE).
        if name.startswith('do_'):
            try:
                path = unquote(urlsplit(self.path).path)
            except (AttributeError, ValueError):
                pass
            else:
                if path == '/v1/ai-review-queue' or path.startswith('/v1/ai-review-queue/'):
                    return self.do_unsupported
        raise AttributeError(name)

    def do_unsupported(self):
        try:
            path = unquote(urlsplit(self.path).path)
        except ValueError:
            self.send_json(400, {'error': {'code': 'invalid_input', 'message': 'Invalid request target.'}})
            return
        if path == "/v1/ai-review-queue" or path.startswith("/v1/ai-review-queue/"):
            self.handle_request(self.command)
            return
        if path.startswith(('/v1/agent-hub', '/v1/ai-connections')):
            self.handle_request(self.command)
        else:
            self.send_error(501, "Unsupported method")

    do_HEAD = do_PUT = do_PATCH = do_DELETE = do_OPTIONS = do_unsupported

    def do_POST(self) -> None:
        self.handle_request("POST")


class ApiServer(ThreadingHTTPServer):
    def __init__(self, address: tuple[str, int], adapter, state: ApiState, *, max_workers: int = 32, request_timeout: float = 10, agent_hub_config=None, ai_connections=None):
        self._request_slots = threading.BoundedSemaphore(max_workers)
        self.request_timeout = request_timeout
        super().__init__(address, ApiHandler)
        self.adapter = adapter
        self.state = state
        self.notifications = NotificationRelay(state, adapter)
        self.agent_hub = None
        self.ai_connections = ai_connections  # Explicit server provisioning only; default off.
        if agent_hub_config is not None:
            try:
                from agent_hub import load_api_config
                self.agent_hub = load_api_config(agent_hub_config)
            except ImportError:
                pass  # Optional code absence must not break device controls.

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
    parser.add_argument("command", choices=["serve", "pair", "list-pairings", "revoke", "reset-owner-password", "retire-owner-sessions"])
    parser.add_argument("value", nargs="?")
    parser.add_argument("--port", type=int, default=8766)
    args = parser.parse_args()
    os.umask(0o077)
    state = ApiState(STATE_PATH)
    if args.command == "retire-owner-sessions":
        if os.geteuid() != 0:
            parser.error("Run session retirement locally with sudo.")
        retire_owner_sessions(state)
        print("Account sessions revoked. Owner settings and legacy pairings were preserved.")
    elif args.command == "reset-owner-password":
        if os.geteuid() != 0:
            parser.error("Run password recovery locally with sudo. Never send a password in chat.")
        import getpass
        password = getpass.getpass("New owner password (15–128 characters): ")
        if password != getpass.getpass("Repeat password: "):
            parser.error("Passwords did not match; no changes made.")
        reset_owner_password(state, password)
        print("Password updated and account sessions revoked. Existing legacy pairings remain valid until revoked separately.")
    elif args.command == "pair":
        print("Pairing code (valid for 2 minutes):", state.issue_pair_code())
    elif args.command == "list-pairings":
        with state.transaction():
            print("\n".join(state.value["tokens"]) or "No paired apps")
    elif args.command == "revoke":
        with state.transaction():
            if not args.value or args.value not in state.value["tokens"]:
                parser.error("Provide a pairing ID from list-pairings")
            del state.value["tokens"][args.value]
            for key in ("notificationModes", "notificationSince", "notificationTests", "notificationDestinations", "ntfyCustomDelivered"):
                state.value.get(key, {}).pop(args.value, None)
            state.save()
    else:
        from legacy_v4 import LegacyV4Adapter
        server = ApiServer(("127.0.0.1", args.port), LegacyV4Adapter(), state,
                           agent_hub_config=os.environ.get("NODUS_AGENT_HUB_CONFIG"))
        stop = threading.Event()
        threading.Thread(target=server.notifications.run, args=(stop,), daemon=True).start()
        try:
            server.serve_forever()
        finally:
            stop.set()
            server.server_close()


if __name__ == "__main__":
    main()
