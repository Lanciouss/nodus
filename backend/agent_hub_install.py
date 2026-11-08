#!/usr/bin/env python3
"""Optional Agent Hub file staging, deliberately separate from release/install.py."""

import hashlib
import json
import os
from pathlib import Path
import tempfile

BASELINE_API = '3d03aadb98258d2ee623a2061f1102d698c819bbbe578a5e91ee93dd27a78041'
API = 'usr/local/lib/power-control-api/api.py'
READER = 'usr/local/lib/power-control-api/agent_hub.py'
HOME = 'opt/nodus-agent-hub'
UNIT = 'etc/systemd/system/nodus-agent-hub-worker.service'
BACKUP = 'var/lib/nodus-agent-hub-install'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2) + '\n').encode()


NOTICE = ('API activation is not automated. Configuration is preserved and cached by the API; '
          'no route-disabled claim is made without a separately approved API restart. '
          'No Herdr, gateway or power-bridge service action is permitted.')


class Refused(ValueError):
    """The requested operation is not safe under the bounded lifecycle contract."""


class FixtureRunner:
    """Non-executing runner for disposable tests; never invokes a subprocess."""
    def __init__(self):
        self.actions = []


class Lifecycle:
    def __init__(self, root, bundle, manifest_sha256, *, fixture=False, runner=None):
        self.root = root
        self.bundle = bundle
        self.pin = manifest_sha256
        self.fixture = fixture
        self.runner = runner

    def run(self, action='plan', *, apply=False):
        return {'action': action, 'applied': False, 'notice': NOTICE}
