"""Registry checks exercise only injected synthetic probes, never a real gateway."""
import unittest


class RegistryTests(unittest.TestCase):
    def test_listing_does_not_probe_and_explicit_check_is_bounded_cached_metadata(self):
        import ai_connection_service as module
        calls = []
        now = [100.0]
        binding = dict(id='connection-1', installationId='installation-1', controllerId='controller-1', deviceId='device-1', tool='hermes', deviceRevision=1)
        def probe(*args):
            calls.append(args)
            return {'connection': 'available', 'capabilities': {'messages': True, 'images': False, 'reply': False, 'approve': False}}
        service = module.ConnectionService([module.GatewayConnection(binding, 'ws://127.0.0.1:9999/api/ws', lambda: 'fixture-ticket-only', 'instance-1', 'default')], probe=probe, clock=lambda: now[0])
        self.assertEqual(service.snapshot()[0]['connection'], 'unchecked')
        self.assertEqual(calls, [])
        service.check('connection-1')
        self.assertEqual(calls, [('ws://127.0.0.1:9999/api/ws', 'fixture-ticket-only', 'instance-1', 'default')])
        self.assertTrue(service.snapshot()[0]['capabilities']['messages'])
        now[0] += 31
        self.assertEqual(service.snapshot()[0]['connection'], 'stale')
        self.assertFalse(service.snapshot()[0]['capabilities']['messages'])
        self.assertNotIn('fixture-ticket-only', str(service.snapshot()))
        self.assertEqual(len(calls), 1)


    def test_probe_failures_clear_previous_capabilities_and_do_not_expose_errors(self):
        import ai_connection_service as module
        binding = dict(id='c', installationId='i', controllerId='controller', deviceId='d', tool='hermes', deviceRevision=1)
        results = [ {'connection': 'available', 'capabilities': {'messages': True}}, ValueError('PRIVATE-TICKET'), {'connection': 'PRIVATE-ERROR'} ]
        def probe(*_):
            item = results.pop(0)
            if isinstance(item, Exception): raise item
            return item
        service = module.ConnectionService([module.GatewayConnection(binding, 'ws://127.0.0.1:9999/api/ws', lambda: 'fixture-ticket-only', 'instance', 'default')], probe=probe)
        service.check('c')
        self.assertTrue(service.snapshot()[0]['capabilities']['messages'])
        service.check('c')
        self.assertEqual(service.snapshot()[0]['connection'], 'offline')
        self.assertFalse(service.snapshot()[0]['capabilities']['messages'])
        service.check('c')
        self.assertEqual(service.snapshot()[0]['connection'], 'incompatible')
        self.assertNotIn('PRIVATE', str(service.snapshot()))

    def test_total_deadline_includes_ticket_lookup_and_discards_late_results(self):
        import threading
        import time
        from unittest.mock import patch
        import ai_connection_service as module
        from owner_accounts import AccountError
        release = threading.Event()
        calls = []
        binding = dict(id='c', installationId='i', controllerId='controller', deviceId='d', tool='hermes', deviceRevision=1)
        def ticket():
            calls.append('ticket')
            release.wait(.4)  # Bounded fixture even before the production fix.
            return 'fixture-ticket-only'
        def probe(*_):
            calls.append('probe')
            return {'connection': 'available', 'capabilities': {'messages': True}}
        service = module.ConnectionService([module.GatewayConnection(binding, 'ws://127.0.0.1:9999/api/ws', ticket, 'instance', 'default')], probe=probe)
        try:
            with patch.object(module, 'CHECK_TIMEOUT', .05, create=True):
                before = time.monotonic()
                service.check('c')
                self.assertLess(time.monotonic() - before, .2)
                self.assertEqual(service.snapshot()[0]['connection'], 'offline')
                with self.assertRaises(AccountError) as denied:
                    service.check('c')
                self.assertEqual(denied.exception.status, 429)
                self.assertEqual(calls, ['ticket'])
        finally:
            release.set()
        self.assertTrue(service._checking.acquire(timeout=1))
        service._checking.release()
        self.assertEqual(service.snapshot()[0]['connection'], 'offline')
        self.assertFalse(service.snapshot()[0]['capabilities']['messages'])
        self.assertEqual(calls, ['ticket'])  # No gateway I/O after lookup outlives the caller.
        service.check('c')
        self.assertTrue(service.snapshot()[0]['capabilities']['messages'])
        self.assertEqual(calls, ['ticket', 'ticket', 'probe'])

    def test_registry_rejects_duplicates_and_excessive_entries(self):
        import ai_connection_service as module
        binding = dict(id='c', installationId='i', controllerId='controller', deviceId='d', tool='hermes', deviceRevision=1)
        item = module.GatewayConnection(binding, 'ws://127.0.0.1:9999/api/ws', lambda: '', 'instance', 'default')
        with self.assertRaises(ValueError): module.ConnectionService([item, item])
        with self.assertRaises(ValueError): module.ConnectionService([item] * 17)


if __name__ == '__main__': unittest.main()
