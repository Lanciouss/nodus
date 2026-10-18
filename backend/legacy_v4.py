"""Adapter for the existing Debian controller and restricted laptop agent."""

from __future__ import annotations

import copy
import ipaddress
import json
import os
import socket
import sys
from datetime import datetime
from pathlib import Path

from api import ApiError


def read_os_release(path: Path = Path("/etc/os-release")) -> dict | None:
    try:
        values = {}
        for line in path.read_text(encoding="utf-8").splitlines():
            if "=" not in line or line.startswith("#"):
                continue
            key, value = line.split("=", 1)
            values[key] = value.strip().strip('"')
        return {
            "id": values.get("ID", ""),
            "idLike": values.get("ID_LIKE", "").split(),
            "name": values.get("PRETTY_NAME", ""),
        }
    except OSError:
        return None


class LegacyV4Adapter:
    def __init__(self, core_path: Path = Path("/usr/local/sbin/server-power-control")):
        sys.path.insert(0, str(core_path.parent))
        from power_loader import load_core
        from laptop_controls import Backend
        self.core = load_core(core_path)
        self.laptop = Backend(self.core)

    def list_devices(self) -> list[dict]:
        devices = [{"id": "server", "hostname": socket.gethostname(), "kind": "controller"}]
        try:
            self.laptop.config()
        except (OSError, RuntimeError, ValueError, json.JSONDecodeError):
            pass
        else:
            devices.append({"id": "laptop", "hostname": None, "kind": "managed"})
        return devices

    def require_device(self, device_id: str) -> None:
        if device_id == "server":
            return
        if device_id == "laptop":
            try:
                self.laptop.config()
            except (OSError, RuntimeError, ValueError, json.JSONDecodeError) as exc:
                raise ApiError(404, "not_configured", "The laptop bridge is not installed on this controller.") from exc
            return
        raise ApiError(404, "unknown_device", "This controller does not manage that device.")

    def schedule(self, device_id: str, kind: str, remote_state: dict | None = None) -> dict:
        c = self.core
        if not isinstance(kind, str) or kind not in {"boot", "shutdown"}:
            raise ApiError(400, "invalid_schedule", "Choose boot or shutdown.")
        if device_id == "server":
            rule = c.load_boot_schedule() if kind == "boot" else c.load_schedule()
            completed = [] if kind == "boot" else c.load_runtime()["completed"]
            owner = "controller"
        elif kind == "boot":
            rule = self.laptop.boot_load()
            completed = self.laptop.runtime_read()["seen"]
            owner = "controller"
        else:
            if remote_state is None:
                remote_state = self.laptop.remote("status")
            rule = remote_state["schedule"]
            completed = remote_state["completed"]
            owner = "device"
        next_item = c.next_occurrence(rule, boot=kind == "boot", completed=completed)
        return {
            "kind": kind,
            "rule": rule,
            "revision": c.schedule_fingerprint(rule),
            "next": next_item["target"] if next_item else None,
            "nextKey": next_item["key"] if next_item else None,
            "owner": owner,
        }

    def completed_occurrences(self, device_id: str, kind: str) -> list:
        if device_id == "server":
            return [] if kind == "boot" else self.core.load_runtime()["completed"]
        if kind == "boot":
            return self.laptop.runtime_read()["seen"]
        return self.laptop.remote("status")["completed"]

    def get_device(self, device_id: str) -> dict:
        self.require_device(device_id)
        c = self.core
        observed_at = c.now_local().isoformat()
        if device_id == "server":
            runtime = c.load_runtime()
            manual = c.read_json(c.MANUAL_FILE, None)
            pending = manual if isinstance(manual, dict) else runtime.get("active_occurrence")
            if isinstance(pending, dict) and isinstance(pending.get("key"), str):
                decision = c.read_json(c.STATE_DIR / "decisions" / f"{pending['key']}.json", {})
                if isinstance(decision, dict) and decision.get("action") == "KEEP_ON":
                    pending = None
            try:
                alarm = c.rtc_alarm_epoch()
                rtc = {"state": "armed", "at": datetime.fromtimestamp(alarm, c.ZoneInfo(c.LOCAL_TZ)).isoformat()} if alarm else {"state": "clear", "at": None}
            except (OSError, ValueError):
                rtc = {"state": "unavailable", "at": None}
            uptime = None
            try:
                uptime = int(float(Path("/proc/uptime").read_text().split()[0]))
            except (OSError, ValueError, IndexError):
                pass
            return {
                "id": device_id, "observedAt": observed_at, "reachability": "reachable",
                "hostname": socket.gethostname(), "os": read_os_release(),
                "capabilities": {"wakeNow": False, "autoBoot": True, "autoShutdown": True,
                                 "shutdownNow": True, "cancelShutdown": True, "keepOnToday": True},
                "pending": {"key": pending.get("key"), "source": "manual" if pending is manual else "schedule",
                            "started": pending.get("started", False)} if pending else None,
                "uptimeSeconds": uptime, "rtcAlarm": rtc,
                "schedules": {"boot": self.schedule(device_id, "boot"), "shutdown": self.schedule(device_id, "shutdown")},
                "events": [],
            }
        boot = self.schedule(device_id, "boot")
        bridge = self.laptop.config()
        source = ipaddress.ip_interface(bridge["source_cidr"])
        wake_configuration = {
            "mac": bridge["mac"].upper(),
            "broadcast": str(source.network.broadcast_address),
            "port": 9,
        }
        try:
            remote = self.laptop.remote("status")
        except RuntimeError as exc:
            return {
                "id": device_id, "observedAt": observed_at, "reachability": "unavailable",
                "statusError": str(exc), "hostname": None, "os": None,
                "capabilities": {"wakeNow": True, "autoBoot": True, "autoShutdown": None,
                                 "shutdownNow": None, "cancelShutdown": None, "keepOnToday": None},
                "pending": None, "uptimeSeconds": None, "rtcAlarm": None,
                "wakeConfiguration": wake_configuration,
                "schedules": {"boot": boot, "shutdown": None}, "events": [],
            }
        return {
            "id": device_id, "observedAt": observed_at, "reachability": "reachable",
            "hostname": remote.get("hostname"), "os": remote.get("os"),
            "capabilities": {"wakeNow": True, "autoBoot": True, "autoShutdown": True,
                             "shutdownNow": bool(remote.get("scheduler_ready")),
                             "cancelShutdown": True, "keepOnToday": True},
            "schedulerReady": bool(remote.get("scheduler_ready")),
            "pending": remote.get("pending"), "uptimeSeconds": None, "rtcAlarm": None,
            "wakeConfiguration": wake_configuration,
            "schedules": {"boot": boot, "shutdown": self.schedule(device_id, "shutdown", remote)},
            "events": remote.get("events", []),
        }

    def prepare(self, device_id: str, action: str, params: dict) -> str:
        self.require_device(device_id)
        if action in {"wake", "shutdown", "keep"}:
            if params:
                raise ApiError(400, "invalid_body", "This action takes no extra settings.")
            if action == "wake" and device_id != "laptop":
                raise ApiError(400, "unsupported", "This controller cannot wake itself on demand.")
            if action == "shutdown" and device_id == "laptop":
                try:
                    status = self.laptop.remote("status")
                except RuntimeError as exc:
                    raise ApiError(503, "device_unavailable", "Laptop did not respond. Check its connection before requesting shutdown.") from exc
                if not status.get("scheduler_ready"):
                    raise ApiError(409, "scheduler_unavailable", "Laptop shutdown scheduler is unavailable.")
            if action == "shutdown" and device_id == "server" and self.core.MANUAL_FILE.exists() and self.core.read_json(self.core.MANUAL_FILE, None) is None:
                raise ApiError(503, "state_unavailable", "The existing shutdown request cannot be read. Check the controller before trying again.")
            return {"wake": "Send a wake packet? Wake is confirmed only after a later status check.",
                    "shutdown": f"Shut down {device_id} after its cancellation window? Save any open work first.",
                    "keep": f"Keep {device_id} on for the rest of today?"}[action]
        if action == "cancel":
            if set(params) != {"key"} or not isinstance(params["key"], str):
                raise ApiError(400, "invalid_body", "Select the current shutdown request.")
            current = self.get_device(device_id)["pending"]
            if not current or current.get("key") != params["key"]:
                raise ApiError(409, "stale_request", "That shutdown request is no longer active.")
            return f"Cancel the current {device_id} shutdown request?"
        if action in {"skip", "applySchedule"}:
            required = {"kind", "expectedRevision"} if action == "skip" else {"kind", "expectedRevision", "schedule"}
            if set(params) != required or not isinstance(params["expectedRevision"], str):
                raise ApiError(400, "invalid_body", "Invalid schedule change.")
            try:
                current = self.schedule(device_id, params["kind"])
            except RuntimeError as exc:
                raise ApiError(503, "device_unavailable", "The schedule owner did not respond. Check its connection and retry.") from exc
            if current["revision"] != params["expectedRevision"]:
                raise ApiError(409, "stale_schedule", "The saved schedule changed. Reopen it before applying.")
            if action == "skip":
                if not current["next"]:
                    raise ApiError(409, "no_occurrence", "There is no upcoming occurrence to skip.")
                return f"Skip the next {params['kind']} on {device_id}?"
            if not isinstance(params["schedule"], dict) or set(params["schedule"]) != {
                "version", "enabled", "mode", "time", "timezone", "start_date", "end_date",
                "days", "skip_occurrence", "updated_at",
            }:
                raise ApiError(400, "invalid_schedule", "Schedule fields are incomplete or unsupported.")
            proposed = self.core.validate_schedule(params["schedule"])
            try:
                completed = self.completed_occurrences(device_id, params["kind"])
            except RuntimeError as exc:
                raise ApiError(503, "device_unavailable", "The schedule owner did not respond. Check its connection and retry.") from exc
            next_item = self.core.next_occurrence(proposed, boot=params["kind"] == "boot", completed=completed)
            if proposed["enabled"] and not next_item:
                raise ApiError(400, "no_occurrence", "Choose a future date and time before enabling.")
            return {"summary": f"Apply the reviewed {params['kind']} schedule to {device_id}?",
                    "previewNext": next_item["target"] if next_item else None}
        raise ApiError(400, "unsupported", "This action is unavailable.")

    def execute(self, device_id: str, action: str, params: dict) -> dict:
        self.prepare(device_id, action, params)
        c = self.core
        if action == "wake":
            self.laptop.wake()
            return {"outcome": "packet_sent", "message": "Wake packet sent. Refresh to check reachability."}
        if action == "shutdown":
            if device_id == "server":
                request = c.request_manual_shutdown(False)
                return {"outcome": "requested", "key": request["key"], "message": "Shutdown requested. It can still be cancelled during the warning."}
            result = self.laptop.remote("shutdown", nonce=os.urandom(12).hex())
            return {"outcome": "requested", "key": result["pending"]["key"], "message": "Laptop shutdown requested. The local warning allows 60 seconds to cancel."}
        if action == "cancel":
            if device_id == "server":
                key = params["key"]
                if key.startswith("manual-"):
                    cancelled = c.cancel_manual_shutdown(key)
                else:
                    with c.state_lock():
                        current = c.load_runtime().get("active_occurrence")
                        cancelled = bool(current and current.get("key") == key)
                        if cancelled:
                            c.record_decision("KEEP_ON", key)
                            c.mark_occurrence_complete(key)
                return {"outcome": "cancelled" if cancelled else "not_active"}
            result = self.laptop.remote("cancel", key=params["key"])
            return {"outcome": "cancelled" if result["cancelled"] else "not_active"}
        if action == "keep":
            if device_id == "server":
                with c.state_lock():
                    occurrence = c.occurrence_on(c.load_schedule(), c.now_local().date())
                    if not occurrence:
                        return {"outcome": "no_occurrence"}
                    c.record_decision("KEEP_ON", occurrence["key"])
                    c.mark_occurrence_complete(occurrence["key"])
                return {"outcome": "kept_on_today"}
            self.laptop.remote("keep")
            return {"outcome": "kept_on_today"}
        if action in {"skip", "applySchedule"}:
            kind = params["kind"]
            with c.state_lock():
                current = self.schedule(device_id, kind)
                if current["revision"] != params["expectedRevision"]:
                    raise ApiError(409, "stale_schedule", "The schedule changed. Reopen it before applying.")
                if action == "skip":
                    if not current["nextKey"]:
                        raise ApiError(409, "no_occurrence", "There is no next occurrence to skip.")
                    rule = copy.deepcopy(current["rule"])
                    rule["skip_occurrence"] = current["nextKey"]
                    if kind == "boot" and not c.next_occurrence(rule, boot=True):
                        rule["enabled"] = False
                else:
                    rule = params["schedule"]
                if device_id == "server":
                    saved = c.save_boot_schedule(rule) if kind == "boot" else c.save_schedule(rule)
                elif kind == "boot":
                    saved = self.laptop.boot_save(rule)
                else:
                    saved = self.laptop.remote("apply", schedule=rule, base=current["revision"])
            return {"outcome": "saved", "revision": c.schedule_fingerprint(saved)}
        raise ApiError(400, "unsupported", "This action is unavailable.")
