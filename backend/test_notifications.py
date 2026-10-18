import time
import unittest
from unittest.mock import patch
import test_api
from api import NotificationRelay


class NotificationsTests(unittest.TestCase):
    setUp = test_api.ApiTests.setUp
    tearDown = test_api.ApiTests.tearDown
    call = test_api.ApiTests.call
    pair = test_api.ApiTests.pair

    def test_authentication_and_pairing_scoped_delivery(self):
        self.assertEqual(self.call('/v1/notifications')[0], 401)
        first = self.pair()
        second = self.pair()
        self.assertEqual(self.call('/v1/notifications', token=first)[1]['mode'], 'normal')
        self.assertEqual(self.call('/v1/notifications', {'mode': 'off'}, first)[0], 200)
        self.assertEqual(self.call('/v1/notifications', token=second)[1]['mode'], 'normal')
        self.assertEqual(self.call('/v1/notifications', {'mode': 'normal', 'url': 'http://127.0.0.1'}, first)[0], 400)
        with patch.object(NotificationRelay, 'available', return_value=False):
            self.assertEqual(self.call('/v1/notifications', {'mode': 'ntfy'}, first)[0], 409)

    def test_test_alert_is_rate_limited_and_accepts_no_content_or_credentials(self):
        token = self.pair()
        self.assertEqual(self.call('/v1/notifications/test', {'token': 'do-not-send'}, token)[0], 400)
        self.assertEqual(self.call('/v1/notifications/test', {}, token)[0], 200)
        self.assertEqual(self.call('/v1/notifications/test', {}, token)[0], 429)
        events = self.call('/v1/notifications', token=token)[1]['events']
        self.assertEqual(len(events), 1)
        self.assertEqual(set(events[0]), {'id', 'kind', 'device', 'at'})
        self.assertNotIn(token, str(events))

    def test_publisher_uses_fixed_existing_command_without_a_shell(self):
        relay = self.server.notifications
        notice = {'id': 'test', 'kind': 'command-accepted', 'device': 'Controller'}
        with patch('api.subprocess.run') as run:
            relay.publish(notice)
        args, kwargs = run.call_args
        self.assertEqual(args[0][0:2], ['/usr/local/sbin/server-power-manager', 'alert'])
        self.assertNotIn('shell', kwargs)
        self.assertEqual(kwargs['timeout'], 10)

    def test_ntfy_does_not_replay_history_or_duplicate_after_restart(self):
        token = self.pair()
        with self.state.transaction():
            self.server.notifications.add('command-accepted', request_id='old')
            self.state.save()
        with patch.object(NotificationRelay, 'available', return_value=True):
            self.assertEqual(self.call('/v1/notifications', {'mode': 'ntfy'}, token)[0], 200)
        self.call('/v1/notifications/test', {}, token)
        with patch.object(self.adapter, 'list_devices', return_value=[]), patch.object(NotificationRelay, 'publish') as send:
            self.server.notifications.tick()
            self.assertEqual(send.call_count, 1)
            NotificationRelay(self.state, self.adapter).tick()
            self.assertEqual(send.call_count, 1)

    def test_terminal_event_rejects_arbitrary_devices_and_deduplicates(self):
        token = self.pair()
        self.assertEqual(self.call('/v1/notifications/terminal', {'deviceId': '../bad'}, token)[0], 400)
        self.assertEqual(self.call('/v1/notifications/terminal', {'deviceId': 'other'}, token)[0], 404)
        for _ in range(2):
            self.assertEqual(self.call('/v1/notifications/terminal', {'deviceId': 'node1'}, token)[0], 200)
        self.assertEqual(len(self.call('/v1/notifications', token=token)[1]['events']), 1)

    def test_state_monitor_skips_initial_status_and_reports_changes(self):
        relay = self.server.notifications
        with self.state.transaction():
            relay.sample('server', {'reachability': 'reachable', 'pending': None})
            self.assertEqual(self.state.value.get('notices', []), [])
            relay.sample('server', {'reachability': 'reachable', 'pending': {'key': 'shutdown-1'}})
            relay.sample('server', {'reachability': 'reachable', 'pending': {'key': 'shutdown-1'}})
            relay.sample('server', {'reachability': 'unavailable', 'pending': None})
            self.assertEqual([e['kind'] for e in self.state.value['notices']], ['shutdown-pending', 'device-unavailable'])


if __name__ == '__main__':
    unittest.main()
