import secrets
import unittest
from unittest.mock import patch

from api import NotificationRelay
import test_api
from test_owner_accounts import CONFIG, PRESENTATION


class OwnerNotificationsTests(unittest.TestCase):
    setUp = test_api.ApiTests.setUp
    tearDown = test_api.ApiTests.tearDown
    call = test_api.ApiTests.call

    def clients(self):
        password = secrets.token_urlsafe(24)
        _, first = self.call('/v1/account/setup', {'username': 'Owner', 'password': password, 'deviceName': 'One', 'code': self.state.issue_pair_code(), 'configuration': CONFIG, 'presentation': PRESENTATION})
        _, second = self.call('/v1/account/login', {'username': 'Owner', 'password': password, 'deviceName': 'Two'})
        return first, second

    def test_shared_owner_destination_delivers_once_across_restart_and_session_revocation(self):
        first, second = self.clients()
        self.call('/v1/notifications', {'ntfy': {'server': 'https://ntfy.example.test', 'topic': 'fixture-only'}}, first['token'])
        with self.state.transaction():
            self.server.notifications.add('test'); self.state.save()
        with patch.object(NotificationRelay, 'publish') as publish:
            self.server.notifications.publish_custom()
            self.assertEqual(publish.call_count, 1)
            NotificationRelay(self.state, self.adapter).publish_custom()
            self.assertEqual(publish.call_count, 1)
            self.assertEqual(self.call('/v1/account/revoke', {'sessionId': first['tokenId']}, second['token'])[0], 200)
            NotificationRelay(self.state, self.adapter).publish_custom()
            self.assertEqual(publish.call_count, 1)
            with self.state.transaction():
                self.server.notifications.add('test'); self.state.save()
            NotificationRelay(self.state, self.adapter).publish_custom()
            self.assertEqual(publish.call_count, 2)

    def test_enabling_shared_delivery_does_not_replay_old_events_or_retry_for_every_client(self):
        first, second = self.clients()
        self.call('/v1/notifications', {'ntfy': {'server': 'https://ntfy.example.test', 'topic': 'fixture-only'}}, first['token'])
        self.call('/v1/notifications', {'mode': 'off'}, first['token'])
        with self.state.transaction():
            self.server.notifications.add('test'); self.state.save()
        self.call('/v1/notifications', {'mode': 'ntfy'}, first['token'])
        with patch.object(NotificationRelay, 'publish') as publish:
            self.server.notifications.publish_custom()
            publish.assert_not_called()
        with self.state.transaction():
            self.server.notifications.add('test'); self.state.save()
        with patch.object(NotificationRelay, 'publish', side_effect=OSError('fixture failure')) as publish:
            self.server.notifications.publish_custom()
            self.assertEqual(publish.call_count, 1)
        for client in (first, second):
            self.assertIn('could not publish', self.call('/v1/notifications', token=client['token'])[1]['deliveryError'])


if __name__ == '__main__': unittest.main()
