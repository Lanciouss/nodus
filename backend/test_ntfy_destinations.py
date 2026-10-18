import json
import socket
import unittest
from unittest.mock import MagicMock, patch

import test_api
from api import ApiError, NotificationRelay, ntfy_destination, publish_ntfy


class NtfyDestinationsTests(unittest.TestCase):
    setUp = test_api.ApiTests.setUp
    tearDown = test_api.ApiTests.tearDown
    call = test_api.ApiTests.call
    pair = test_api.ApiTests.pair

    def test_own_destination_is_pairing_scoped_and_credentials_are_never_returned(self):
        first, second = self.pair(), self.pair()
        config = {'server': 'https://ntfy.example.com', 'topic': 'fixture-topic', 'token': 'fixture-token'}
        self.assertEqual(self.call('/v1/notifications', {'ntfy': config})[0], 401)
        code, response = self.call('/v1/notifications', {'ntfy': config}, first)
        self.assertEqual(code, 200)
        self.assertEqual(response['mode'], 'ntfy')
        self.assertTrue(response['ntfy']['hasToken'])
        self.assertNotIn('fixture-token', json.dumps(response))
        self.assertIsNone(self.call('/v1/notifications', token=second)[1]['ntfy'])
        self.assertEqual(self.call('/v1/notifications', {'ntfy': {**config, 'extra': True}}, first)[0], 400)
        self.call('/v1/unpair', {}, first)
        with self.state.transaction():
            self.assertEqual(self.state.value['notificationDestinations'], {})
            self.assertEqual(self.state.path.stat().st_mode & 0o777, 0o600)

    def test_validation_prevents_credentials_in_urls_local_ips_and_header_injection(self):
        base = {'server': 'https://ntfy.example.com', 'topic': 'fixture-topic'}
        for server in ['http://ntfy.example.com', 'https://user:password@ntfy.example.com', 'https://127.0.0.1', 'https://[::1]', 'https://169.254.169.254', 'https://ntfy.example.com:0', 'https://ntfy.example.com/path', 'https://ntfy.example.com?token=test', 'https://localhost', 'https://ntfy.local']:
            with self.subTest(server=server), self.assertRaises(ApiError):
                ntfy_destination({**base, 'server': server})
        for patch_value in [{'topic': '../admin'}, {'topic': ''}, {'token': 'bad\r\nHeader'}, {'token': False}]:
            with self.assertRaises(ApiError):
                ntfy_destination({**base, **patch_value})
        previous = {**base, 'token': 'fixture-token'}
        self.assertEqual(ntfy_destination(base, previous)['token'], 'fixture-token')
        self.assertEqual(ntfy_destination({**base, 'server': 'https://another.example.com'}, previous)['token'], '')
        self.assertEqual(ntfy_destination({**base, 'token': ''}, previous)['token'], '')

    def test_custom_delivery_is_independent_deduplicated_and_errors_are_scoped(self):
        first, second = self.pair(), self.pair()
        config = {'server': 'https://ntfy.example.com', 'topic': 'fixture-topic'}
        self.call('/v1/notifications', {'ntfy': config}, first)
        with patch.object(NotificationRelay, 'available', return_value=True):
            self.call('/v1/notifications', {'mode': 'ntfy'}, second)
        self.call('/v1/notifications/test', {}, first)
        with patch.object(self.adapter, 'list_devices', return_value=[]), patch.object(NotificationRelay, 'publish') as send:
            self.server.notifications.tick()
            self.assertEqual(send.call_count, 2)
            self.assertEqual(len(send.call_args_list[0].args), 2)
            self.assertEqual(len(send.call_args_list[1].args), 1)
            NotificationRelay(self.state, self.adapter).tick()
            self.assertEqual(send.call_count, 2)
        with self.state.transaction():
            self.server.notifications.add('test')
            self.state.save()
        with patch.object(NotificationRelay, 'publish', side_effect=OSError('private failure')):
            self.server.notifications.publish_custom()
        own = self.call('/v1/notifications', token=first)[1]
        other = self.call('/v1/notifications', token=second)[1]
        self.assertIn('could not publish', own['deliveryError'])
        self.assertIsNone(other['deliveryError'])
        self.assertNotIn('private failure', json.dumps(own))

    def test_dns_is_checked_before_connecting_and_redirects_are_not_followed(self):
        destination = {'server': 'https://ntfy.example.com', 'topic': 'fixture-topic', 'token': 'fixture-token'}
        for address in ['127.0.0.1', '169.254.169.254', '100.64.0.1', '::1', '::ffff:127.0.0.1']:
            with self.subTest(address=address), patch('api.socket.getaddrinfo', return_value=[(socket.AF_INET, socket.SOCK_STREAM, 6, '', (address, 443))]), patch('api.socket.create_connection') as connect:
                with self.assertRaises(OSError):
                    publish_ntfy(destination, 'Test', 'Fixture')
                connect.assert_not_called()
        with patch('api.socket.getaddrinfo', return_value=[(socket.AF_INET, socket.SOCK_STREAM, 6, '', ('8.8.8.8', 443))]), patch('api.socket.create_connection') as connect, patch('api.ssl.create_default_context') as context, patch('api.http.client.HTTPSConnection') as connection:
            connection.return_value.getresponse.return_value.status = 302
            with self.assertRaises(OSError):
                publish_ntfy(destination, 'Test', 'Fixture')
            connect.assert_called_once_with(('8.8.8.8', 443), timeout=8)
            context.return_value.wrap_socket.assert_called_once_with(connect.return_value, server_hostname='ntfy.example.com')
            args, kwargs = connection.return_value.request.call_args
            self.assertEqual(args, ('POST', '/'))
            self.assertEqual(kwargs['headers']['Authorization'], 'Bearer fixture-token')
            self.assertEqual(json.loads(kwargs['body'])['topic'], 'fixture-topic')
            self.assertEqual(connection.return_value.request.call_count, 1)

    def test_tailnet_hostname_can_use_tailnet_ip_but_not_the_dns_service(self):
        destination = {'server': 'https://fixture.test.ts.net:8443', 'topic': 'fixture-topic'}
        with patch('api.socket.getaddrinfo', return_value=[(socket.AF_INET, socket.SOCK_STREAM, 6, '', ('100.64.0.2', 8443))]), patch('api.socket.create_connection') as connect, patch('api.ssl.create_default_context'), patch('api.http.client.HTTPSConnection') as connection:
            connection.return_value.getresponse.return_value.status = 200
            publish_ntfy(destination, 'Test', 'Fixture')
            connect.assert_called_once_with(('100.64.0.2', 8443), timeout=8)
        with patch('api.socket.getaddrinfo', return_value=[(socket.AF_INET, socket.SOCK_STREAM, 6, '', ('100.100.100.100', 443))]), patch('api.socket.create_connection') as connect:
            with self.assertRaises(OSError):
                publish_ntfy(destination, 'Test', 'Fixture')
            connect.assert_not_called()


if __name__ == '__main__':
    unittest.main()
