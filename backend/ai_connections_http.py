"""Owner-only compatibility and consent routes. No transcript or action routes."""
import re
from urllib.parse import urlsplit

from owner_accounts import AccountError
from ai_connection_policy import public_connection, staged_consent, update_consent


def _authorize(handler):
    state = handler.server.state
    identifier = state.authenticate(handler.headers.get('Authorization', ''))
    if identifier not in state.value.get('ownerSessions', {}):
        raise AccountError(403, 'owner_required', 'Sign in to the owner account.')


def handle_connections(handler, path, method):
    state = handler.server.state
    service = handler.server.ai_connections
    with state.transaction():
        _authorize(handler)
    if urlsplit(handler.path).path != path or '?' in handler.path or '#' in handler.path:
        raise AccountError(400, 'invalid_input', 'Invalid connection request target.')
    match = re.fullmatch(r'/v1/ai-connections(?:/([A-Za-z0-9_-]{1,100})/(check|consent))?', path)
    if not match:
        raise AccountError(404, 'not_found', 'Connection endpoint not found.')
    identifier, action = match.groups()
    if method != ('POST' if action else 'GET'):
        raise AccountError(405, 'method_not_allowed', 'Method not allowed.')
    body = handler.read_json(1024) if action else None
    if action == 'check' and body != {}:
        raise AccountError(400, 'invalid_input', 'The connection check takes no settings.')
    if action == 'check':
        with state.transaction():
            _authorize(handler)
            if service is not handler.server.ai_connections:
                raise AccountError(409, 'connection_changed', 'Connection changed. Refresh and review.')
            selected = next((item for item in service.snapshot() if item['binding']['id'] == identifier), None) if service else None
            if selected is None:
                raise AccountError(404, 'not_found', 'Connection not found.')
            public_connection(state, selected['binding'], selected['capabilities'])
        # The bounded network probe runs without the device-control state lock.
        service.check(identifier)
    with state.transaction():
        _authorize(handler)
        if service is not handler.server.ai_connections:
            raise AccountError(409, 'connection_changed', 'Connection changed. Refresh and review.')
        entries = service.snapshot() if service else []
        selected = next((item for item in entries if item['binding']['id'] == identifier), None)
        if action and selected is None:
            raise AccountError(404, 'not_found', 'Connection not found.')
        with staged_consent(state) as staged:
            if action == 'consent' and selected is not None:
                # Validate the selected binding, body, capabilities and CAS before
                # projecting anything. All entries then share one durable commit.
                update_consent(staged, selected['binding'], selected['capabilities'], body)
            projected = []
            for item in entries:
                try:
                    row = public_connection(staged, item['binding'], item['capabilities'])
                except AccountError as error:
                    # An unrelated stale registration must not prevent revocation.
                    # Selected targets and all non-binding policy errors fail closed.
                    if error.code != 'connection_changed' or item is selected:
                        raise
                    continue
                projected.append(dict(row, connection=item['connection']))
        result = {'schemaVersion': 1, 'controllerId': state.value['controllerId'],
                  'enabled': service is not None, 'connections': projected}
    handler.send_json(200, result)
