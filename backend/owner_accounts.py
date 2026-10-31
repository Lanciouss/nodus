"""Controller-local owner identity, independently revocable sessions and shared workspace."""
import copy
import hashlib
import hmac
import ipaddress
import json
import re
import secrets
import threading
import time
from urllib.parse import urlsplit

SESSION_SECONDS = 30 * 86400
KDF_ITERATIONS = 600_000
KDF_SLOTS = threading.BoundedSemaphore(2)
NOTIFICATION_KEYS = ('notificationModes', 'notificationSince', 'notificationTests', 'notificationDestinations', 'ntfyCustomDelivered')


class AccountError(Exception):
    def __init__(self, status, code, message):
        super().__init__(message)
        self.status, self.code = status, code


def fail(message, status=400, code='invalid_input'):
    raise AccountError(status, code, message)


def validate_password(password):
    if not isinstance(password, str) or not 15 <= len(password) <= 128 or not password.isprintable():
        fail('Use a password of 15–128 characters. Spaces and Unicode are allowed.')


def password_digest(password, salt):
    validate_password(password)
    if not KDF_SLOTS.acquire(blocking=False):
        fail('Sign-in is busy. Try again shortly.', 429, 'busy')
    try:
        return hashlib.pbkdf2_hmac('sha256', password.encode('utf-8'), bytes.fromhex(salt), KDF_ITERATIONS).hex()
    finally:
        KDF_SLOTS.release()


def username_value(value):
    if not isinstance(value, str) or not re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9_.-]{0,63}', value):
        fail('Use a username of 1–64 letters, numbers, dots, dashes or underscores.')
    return value.lower()


def label_value(value):
    if not isinstance(value, str) or not 1 <= len(value.strip()) <= 64 or not value.isprintable():
        fail('Name this sign-in using 1–64 characters, such as My iPhone.')
    return value.strip()


def require_fields(body, required, optional=()):
    if not isinstance(body, dict) or not set(required) <= set(body) or set(body) - set(required) - set(optional):
        fail('The account request is incomplete or contains unsupported fields.')


def validate_configuration(value):
    require_fields(value, ('schemaVersion', 'devices', 'connections'))
    if type(value['schemaVersion']) is not int or value['schemaVersion'] != 1:
        fail('Unsupported workspace format.')
    devices, connections = value['devices'], value['connections']
    if not isinstance(devices, list) or not isinstance(connections, list) or len(devices) > 32 or len(connections) > 16:
        fail('A workspace supports up to 32 devices and 16 controller profiles.')
    ids = {}
    for device in devices:
        require_fields(device, ('id', 'revision', 'name', 'host', 'controllerId', 'controller', 'wake', 'timezone'), ('remoteId',))
        identifier = device['id']
        if not isinstance(identifier, str) or not re.fullmatch(r'[a-zA-Z0-9_-]{1,100}', identifier) or identifier in ids:
            fail('Device identifiers must be unique.')
        ids[identifier] = device
        if type(device['revision']) is not int or not 0 <= device['revision'] <= 2**53 - 1 or not isinstance(device['name'], str) or not 1 <= len(device['name'].strip()) <= 64:
            fail('Each device needs a valid name and revision.')
        if not isinstance(device['host'], str) or len(device['host']) > 253 or re.search(r'[\s/@?#\\]', device['host']):
            fail('Use a device hostname or IP address without sign-in details.')
        if not (device['controllerId'] is None or isinstance(device['controllerId'], str)) or device['timezone'] != 'Asia/Manila':
            fail('Choose a valid controller and the supported Asia/Manila timezone.')
        if not isinstance(device.get('remoteId', ''), str) or device.get('remoteId') and not re.fullmatch(r'[a-zA-Z0-9_-]{1,80}', device['remoteId']):
            fail('Choose a valid controller target.')
        controller = device['controller']
        if controller is not None:
            require_fields(controller, ('availability', 'wakeInstructions', 'sendsWakePackets'))
            if controller['availability'] not in ('always-on', 'independent-wake', 'scheduled', 'unknown') or type(controller['sendsWakePackets']) is not bool or not isinstance(controller['wakeInstructions'], str) or len(controller['wakeInstructions']) > 300 or device['controllerId'] != identifier:
                fail('Invalid controller settings.')
            if controller['availability'] == 'independent-wake' and not controller['wakeInstructions'].strip():
                fail('Describe how this controller is woken independently.')
        wake = device['wake']
        if not isinstance(wake, dict) or wake.get('method') not in ('none', 'rtc', 'wol'):
            fail('Choose a supported wake method.')
        require_fields(wake, ('method', 'senderId', 'mac', 'broadcast', 'port') if wake['method'] == 'wol' else ('method',))
        if wake['method'] == 'wol':
            mac = wake['mac']
            if not isinstance(mac, str) or not re.fullmatch(r'(?:[0-9a-fA-F]{2}:){5}[0-9a-fA-F]{2}', mac) or mac == '00:00:00:00:00:00' or int(mac[:2], 16) & 1:
                fail('Use the wired adapter’s unicast MAC address.')
            try:
                ipaddress.IPv4Address(wake['broadcast'])
            except (ValueError, TypeError):
                fail('Use an IPv4 broadcast address.')
            if type(wake['port']) is not int or not 1 <= wake['port'] <= 65535 or not isinstance(wake['senderId'], str):
                fail('Invalid wake sender or UDP port.')
    for device in devices:
        parent = ids.get(device['controllerId'])
        if device['controllerId'] is not None and (not parent or parent['controller'] is None):
            fail('Every managed device must refer to an existing controller.')
        if device['controller'] is None and device['controllerId'] == device['id']:
            fail('A managed device cannot control itself.')
        seen, node = set(), device
        while node['wake']['method'] == 'wol':
            if node['id'] in seen:
                fail('Wake dependencies cannot form a cycle.')
            seen.add(node['id'])
            sender = ids.get(node['wake']['senderId'])
            if not sender or sender['controller'] is None or not sender['controller']['sendsWakePackets'] or sender['id'] == node['id']:
                fail('Choose an independent controller that can send wake packets.')
            node = sender
    profiles = set()
    for connection in connections:
        require_fields(connection, ('controllerId', 'baseUrl'))
        identifier, address = connection['controllerId'], connection['baseUrl']
        if not isinstance(identifier, str) or identifier in profiles or not ids.get(identifier, {}).get('controller'):
            fail('Invalid controller connection.')
        profiles.add(identifier)
        try:
            url = urlsplit(address)
            local_http = url.scheme == 'http' and url.hostname in ('localhost', '127.0.0.1', '::1')
            if not isinstance(address, str) or len(address) > 300 or re.search(r'[\s\\]', address) or not (url.scheme == 'https' or local_http) or not url.hostname or url.username is not None or url.password is not None or url.query or url.fragment or url.path not in ('', '/') or url.port is not None and not 1 <= url.port <= 65535:
                raise ValueError()
        except (ValueError, TypeError, AttributeError):
            fail('Controller addresses must use HTTPS without passwords or query parameters.')
    return copy.deepcopy(value)


def validate_presentation(value):
    require_fields(value, ('themeName', 'contrast', 'reduceMotion', 'fluidBackground'))
    if value['themeName'] not in ('obsidian', 'midnight', 'graphite', 'ember', 'aurora') or value['contrast'] not in ('low', 'high') or any(type(value[key]) is not bool for key in ('reduceMotion', 'fluidBackground')):
        fail('Choose supported appearance and motion settings.')
    return copy.deepcopy(value)


def _throttle(state):
    now = time.time()
    attempts = [at for at in state.value.get('ownerLoginAttempts', []) if at > now - 300]
    if len(attempts) >= 12:
        fail('Too many sign-in attempts. Wait five minutes before trying again.', 429, 'rate_limited')
    state.value['ownerLoginAttempts'] = [*attempts, now]
    state.save()


def _revoke(state, identifier):
    state.value['tokens'].pop(identifier, None)
    state.value.setdefault('ownerSessions', {}).pop(identifier, None)
    for key in NOTIFICATION_KEYS:
        state.value.get(key, {}).pop(identifier, None)


def _session(state, label):
    sessions = state.value.setdefault('ownerSessions', {})
    for identifier, info in list(sessions.items()):
        if info['expiresAt'] <= time.time() or identifier not in state.value['tokens']:
            _revoke(state, identifier)
    if len(sessions) >= 32:
        fail('There are 32 saved sign-ins. Revoke an old one from Account first.', 409, 'session_limit')
    identifier, token, now = secrets.token_hex(8), secrets.token_urlsafe(32), time.time()
    state.value['tokens'][identifier] = hashlib.sha256(token.encode()).hexdigest()
    sessions[identifier] = {'name': label, 'createdAt': now, 'expiresAt': now + SESSION_SECONDS}
    for key, value in state.value.get('ownerNotificationSettings', {}).items():
        state.value.setdefault(key, {})[identifier] = copy.deepcopy(value)
    state.value.setdefault('notificationSince', {})[identifier] = now
    return {'controllerId': state.value['controllerId'], 'tokenId': identifier, 'token': token, 'username': state.value['owner']['username'], 'expiresAt': now + SESSION_SECONDS}


def sync_owner_notifications(state, identifier):
    sessions = state.value.get('ownerSessions', {})
    if identifier not in sessions:
        return
    settings = {key: copy.deepcopy(state.value.get(key, {}).get(identifier)) for key in ('notificationModes', 'notificationDestinations')}
    state.value['ownerNotificationSettings'] = {key: value for key, value in settings.items() if value is not None}
    for target in sessions:
        if target not in state.value['tokens']:
            continue
        state.value.setdefault('notificationSince', {})[target] = state.value.get('notificationSince', {}).get(identifier, time.time())
        for key, value in settings.items():
            if value is None:
                state.value.get(key, {}).pop(target, None)
            else:
                state.value.setdefault(key, {})[target] = copy.deepcopy(value)
    state.save()


def account_request(state, path, method, body, authorization):
    if path == '/v1/account/status' and method == 'GET':
        with state.transaction():
            return {'configured': bool(state.value.get('owner'))}
    if path in ('/v1/account/setup', '/v1/account/login') and method == 'POST':
        setup = path.endswith('/setup')
        require_fields(body, ('username', 'password', 'deviceName', 'code', 'configuration', 'presentation') if setup else ('username', 'password', 'deviceName'))
        username, label = username_value(body['username']), label_value(body['deviceName'])
        validate_password(body['password'])
        configuration = validate_configuration(body['configuration']) if setup else None
        presentation = validate_presentation(body['presentation']) if setup else None
        with state.transaction():
            _throttle(state)
            owner = copy.deepcopy(state.value.get('owner'))
            if setup:
                if owner:
                    fail('An owner already exists. Sign in instead.', 409, 'already_configured')
                code, pending = body['code'], state.value.get('pairCode')
                if not pending or pending['expiresAt'] <= time.time():
                    fail('Generate a fresh controller pairing code to create the owner.', 403, 'invalid_code')
                pending['attempts'] += 1
                valid = isinstance(code, str) and bool(re.fullmatch(r'\d{8}', code)) and hmac.compare_digest(pending['hash'], hashlib.sha256(code.encode()).hexdigest())
                if valid or pending['attempts'] >= 5:
                    state.value['pairCode'] = None
                state.save()
                if not valid:
                    fail('The controller code is incorrect or expired.', 403, 'invalid_code')
        salt = secrets.token_hex(16) if setup or not owner else owner['salt']
        # Derive even for an unknown username; do not expose which part of a login was wrong.
        digest = password_digest(body['password'], salt)
        if not setup and (not owner or not hmac.compare_digest(username, owner['username']) or not hmac.compare_digest(digest, owner['digest'])):
            fail('The username or password is incorrect.', 401, 'invalid_login')
        with state.transaction():
            if setup:
                if state.value.get('owner'):
                    fail('An owner was created on another client. Sign in instead.', 409, 'already_configured')
                state.value['owner'] = {'username': username, 'salt': salt, 'digest': digest, 'iterations': KDF_ITERATIONS}
                state.value['ownerWorkspace'] = {'revision': 1, 'configuration': configuration, 'presentation': presentation}
            elif state.value.get('owner') != owner:
                fail('Account details changed. Sign in again.', 409, 'account_changed')
            session = _session(state, label)
            state.save()
            return session
    with state.transaction():
        identifier = state.authenticate(authorization)
        if identifier not in state.value.get('ownerSessions', {}):
            fail('Sign in to the owner account to use workspace sync.', 403, 'owner_required')
        if path == '/v1/account' and method == 'GET':
            return {'username': state.value['owner']['username'], 'workspace': copy.deepcopy(state.value['ownerWorkspace']), 'sessions': [dict(id=key, current=key == identifier, **copy.deepcopy(state.value.get('ownerSessions', {}).get(key, {'name': 'Previously paired app', 'createdAt': None, 'expiresAt': None}))) for key in state.value['tokens']]}
        if path == '/v1/account/workspace' and method == 'POST':
            require_fields(body, ('expectedRevision',), ('configuration', 'presentation'))
            if len(body) < 2 or type(body['expectedRevision']) is not int:
                fail('Choose workspace changes and its current revision.')
            workspace = copy.deepcopy(state.value['ownerWorkspace'])
            if workspace['revision'] != body['expectedRevision']:
                fail('The workspace changed on another client. Refresh and review your draft before saving again.', 409, 'workspace_conflict')
            if 'configuration' in body:
                proposed = validate_configuration(body['configuration'])
                previous = {item['id']: item for item in workspace['configuration']['devices']}
                for item in proposed['devices']:
                    old = previous.get(item['id'])
                    if old:
                        changed = {k: v for k, v in item.items() if k != 'revision'} != {k: v for k, v in old.items() if k != 'revision'}
                        if item['revision'] not in (old['revision'], old['revision'] + 1) or changed and item['revision'] != old['revision'] + 1:
                            fail('This device changed. Refresh and review your draft before saving again.', 409, 'device_conflict')
                    elif item['revision'] != 1:
                        fail('New devices must start at revision one.')
                workspace['configuration'] = proposed
            if 'presentation' in body:
                workspace['presentation'] = validate_presentation(body['presentation'])
            workspace['revision'] += 1
            state.value['ownerWorkspace'] = workspace
            state.save()
            return copy.deepcopy(workspace)
        if path == '/v1/account/revoke' and method == 'POST':
            require_fields(body, ('sessionId',))
            target = body['sessionId']
            if not isinstance(target, str) or target not in state.value['tokens']:
                fail('This sign-in was already removed. Refresh the list.', 404, 'not_found')
            _revoke(state, target)
            state.save()
            return {'revoked': True}
        fail('Account endpoint not found.', 404, 'not_found')


def reset_owner_password(state, password):
    salt = secrets.token_hex(16)
    digest = password_digest(password, salt)
    with state.transaction():
        if not state.value.get('owner'):
            fail('No owner exists. Create one in the app using a fresh controller code.')
        state.value['owner'].update(salt=salt, digest=digest, iterations=KDF_ITERATIONS)
        for identifier in list(state.value.get('ownerSessions', {})):
            _revoke(state, identifier)
        state.value['ownerLoginAttempts'] = []
        state.save()


def retire_owner_sessions(state):
    with state.transaction():
        for identifier in list(state.value.get('ownerSessions', {})):
            _revoke(state, identifier)
        state.save()
