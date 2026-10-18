import copy
import hashlib
import json
import tempfile
import unittest
from contextlib import nullcontext
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from api import ApiError
from legacy_v4 import LegacyV4Adapter


def rule(enabled=True):
    return {"version": 1, "enabled": enabled, "mode": "daily", "time": "08:50",
            "timezone": "Asia/Manila", "start_date": "2026-09-01", "end_date": None,
            "days": list(range(7)), "skip_occurrence": None, "updated_at": "2026-09-01T00:00:00+08:00"}


class FakeCore:
    LOCAL_TZ = "Asia/Manila"
    ZoneInfo = ZoneInfo

    def __init__(self, root):
        self.STATE_DIR = Path(root)
        self.MANUAL_FILE = self.STATE_DIR / "manual.json"
        self.shutdown = rule()
        self.boot = rule(False)
        self.shutdown_calls = 0

    def now_local(self):
        return datetime(2026, 9, 25, 12, 0, tzinfo=ZoneInfo(self.LOCAL_TZ))

    def load_runtime(self):
        return {"completed": [], "active_occurrence": None}

    def read_json(self, path, default):
        return default

    def rtc_alarm_epoch(self):
        return 0

    def load_schedule(self):
        return copy.deepcopy(self.shutdown)

    def load_boot_schedule(self):
        return copy.deepcopy(self.boot)

    def schedule_fingerprint(self, value):
        return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()

    def next_occurrence(self, value, boot=False, completed=None):
        if not value["enabled"] or value.get("skip_occurrence") == "20260926T0850":
            return None
        return {"key": "20260926T0850", "target": (self.now_local() + timedelta(days=1)).isoformat()}

    def validate_schedule(self, value):
        if value.get("timezone") != self.LOCAL_TZ:
            raise ValueError("Wrong timezone")
        return copy.deepcopy(value)

    def state_lock(self):
        return nullcontext()

    def save_schedule(self, value):
        self.shutdown = copy.deepcopy(value)
        return copy.deepcopy(value)

    def save_boot_schedule(self, value):
        self.boot = copy.deepcopy(value)
        return copy.deepcopy(value)

    def request_manual_shutdown(self, wait_for_idle):
        self.shutdown_calls += 1
        return {"key": "manual-fake"}


class FakeLaptop:
    def __init__(self):
        self.unavailable = False
        self.shutdown = rule()

    def config(self):
        return {"mac": "AA:BB:CC:DD:EE:02", "source_cidr": "192.168.100.201/24"}

    def boot_load(self):
        return rule(False)

    def runtime_read(self):
        return {"seen": []}

    def remote(self, op, **kwargs):
        if self.unavailable:
            raise RuntimeError("Laptop connection unavailable. No result was confirmed; refresh before retrying.")
        if op == "status":
            return {"schedule": self.shutdown, "completed": [], "pending": None,
                    "keep_date": None, "events": [], "scheduler_ready": True,
                    "hostname": "arch-machine", "os": {"id": "arch", "idLike": [], "name": "Arch Linux"}}
        if op == "apply":
            self.shutdown = copy.deepcopy(kwargs["schedule"])
            return self.shutdown
        return {"pending": {"key": "manual-fake"}, "cancelled": True}


class LegacyAdapterTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.adapter = LegacyV4Adapter.__new__(LegacyV4Adapter)
        self.adapter.core = FakeCore(self.tmp.name)
        self.adapter.laptop = FakeLaptop()

    def tearDown(self):
        self.tmp.cleanup()

    def test_server_status_keeps_rtc_distinct_and_has_no_wake_now(self):
        status = self.adapter.get_device("server")
        self.assertEqual(status["reachability"], "reachable")
        self.assertFalse(status["capabilities"]["wakeNow"])
        self.assertEqual(status["rtcAlarm"]["state"], "clear")
        with self.assertRaises(ApiError):
            self.adapter.prepare("server", "wake", {})

    def test_unavailable_laptop_keeps_controller_held_boot_only(self):
        self.adapter.laptop.unavailable = True
        status = self.adapter.get_device("laptop")
        self.assertEqual(status["reachability"], "unavailable")
        self.assertIsNotNone(status["schedules"]["boot"])
        self.assertIsNone(status["schedules"]["shutdown"])
        self.assertIsNone(status["os"])
        self.assertEqual(status["wakeConfiguration"], {
            "mac": "AA:BB:CC:DD:EE:02", "broadcast": "192.168.100.255", "port": 9,
        })

    def test_laptop_shutdown_preflight_rejects_unavailable_agent(self):
        self.adapter.laptop.unavailable = True
        with self.assertRaises(ApiError) as caught:
            self.adapter.prepare("laptop", "shutdown", {})
        self.assertEqual(caught.exception.code, "device_unavailable")
        self.assertEqual(self.adapter.core.shutdown_calls, 0)

    def test_stale_schedule_is_rejected_without_writing(self):
        proposed = rule(False)
        with self.assertRaises(ApiError) as caught:
            self.adapter.prepare("server", "applySchedule", {"kind": "shutdown", "expectedRevision": "old", "schedule": proposed})
        self.assertEqual(caught.exception.code, "stale_schedule")
        self.assertTrue(self.adapter.core.shutdown["enabled"])

    def test_shutdown_requires_execution_after_preparation(self):
        self.adapter.prepare("server", "shutdown", {})
        self.assertEqual(self.adapter.core.shutdown_calls, 0)
        result = self.adapter.execute("server", "shutdown", {})
        self.assertEqual(result["outcome"], "requested")
        self.assertEqual(self.adapter.core.shutdown_calls, 1)


if __name__ == "__main__":
    unittest.main()
