"""Offline atomic-publication tests using real files and event barriers."""
import json
import os
from pathlib import Path
import tempfile
import threading
import unittest
from unittest import mock

import inside


class PublicationTests(unittest.TestCase):
    def assert_atomic_publication(self, previous=None):
        publish = getattr(inside, 'publish_json', None)
        assert callable(publish), 'atomic JSON publication helper is missing'
        result = {'complete': True, 'output': 'fixture-output' * 1000}
        payload = json.dumps(result)
        partial_written = threading.Event()
        finish_write = threading.Event()
        errors = []
        streams = []
        real_replace = os.replace
        with tempfile.TemporaryDirectory(dir=os.environ['TMPDIR']) as directory:
            target = Path(directory)/'worker-result.json'
            old_bytes = None
            if previous is not None:
                target.write_text(json.dumps(previous))
                old_bytes = target.read_bytes()

            def delayed_dump(value, stream):
                self.assertEqual(value, result)
                streams.append(stream)
                split = len(payload) // 2
                stream.write(payload[:split])
                stream.flush()
                partial_written.set()
                if not finish_write.wait(timeout=5):
                    raise AssertionError('reader did not release the writer')
                stream.write(payload[split:])

            def checked_replace(source, destination):
                self.assertTrue(streams[0].closed, 'file must close before publication')
                self.assertEqual(Path(source).parent, target.parent)
                self.assertNotEqual(Path(source), target)
                self.assertEqual(Path(destination), target)
                self.assertEqual(json.loads(Path(source).read_text()), result)
                real_replace(source, destination)

            def writer():
                try:
                    publish(target, result)
                except BaseException as error:
                    errors.append(error)
                finally:
                    partial_written.set()

            with mock.patch.object(inside.json, 'dump', side_effect=delayed_dump), \
                 mock.patch.object(inside.os, 'replace', side_effect=checked_replace) as replace:
                thread = threading.Thread(target=writer)
                thread.start()
                try:
                    self.assertTrue(partial_written.wait(timeout=5), 'writer did not reach partial write')
                    self.assertEqual(errors, [])
                    # Poll while the writer is deterministically held mid-write.
                    for _ in range(10):
                        if previous is None:
                            self.assertFalse(target.exists(), 'partial result became visible')
                        else:
                            self.assertEqual(target.read_bytes(), old_bytes)
                            self.assertEqual(json.loads(target.read_text()), previous)
                finally:
                    finish_write.set()
                    thread.join(timeout=5)
                self.assertFalse(thread.is_alive(), 'writer did not terminate')
                self.assertEqual(errors, [])
                replace.assert_called_once()
            self.assertEqual(json.loads(target.read_text()), result)
            self.assertEqual(list(target.parent.iterdir()), [target])

    def test_target_absent_until_complete_publication(self):
        self.assert_atomic_publication()

    def test_replacement_retains_old_complete_result_during_write(self):
        self.assert_atomic_publication({'complete': True, 'output': 'previous'})

    def assert_failed_publication(self, failure_at):
        for previous in (None, {'complete': True, 'output': 'previous'}):
            with self.subTest(previous=previous), \
                 tempfile.TemporaryDirectory(dir=os.environ['TMPDIR']) as directory:
                target = Path(directory)/'worker-result.json'
                old_bytes = None
                if previous is not None:
                    target.write_text(json.dumps(previous))
                    old_bytes = target.read_bytes()
                failure = OSError('injected publication failure')

                def failed_write(value, stream):
                    stream.write('{"partial":')
                    stream.flush()
                    raise failure

                fault = (mock.patch.object(inside.json, 'dump', side_effect=failed_write)
                         if failure_at == 'write' else
                         mock.patch.object(inside.os, 'replace', side_effect=failure))
                with fault, self.assertRaises(OSError) as caught:
                    inside.publish_json(target, {'complete': True})
                self.assertIs(caught.exception, failure)
                if previous is None:
                    self.assertFalse(target.exists())
                    self.assertEqual(list(target.parent.iterdir()), [])
                else:
                    self.assertEqual(target.read_bytes(), old_bytes)
                    self.assertEqual(list(target.parent.iterdir()), [target])

    def test_write_failure_cleans_temporary_without_changing_target(self):
        self.assert_failed_publication('write')

    def test_replace_failure_cleans_temporary_without_changing_target(self):
        self.assert_failed_publication('replace')

    def test_worker_uses_atomic_publication(self):
        with tempfile.TemporaryDirectory(dir=os.environ['TMPDIR']) as directory:
            root = Path(directory)
            process = mock.Mock(pid=42)
            process.wait.return_value = 1
            with mock.patch.dict(inside.os.environ, {}, clear=True), \
                 mock.patch.object(inside, 'PRIVATE', root), \
                 mock.patch.object(inside.subprocess, 'Popen', return_value=process), \
                 mock.patch.object(inside, 'hc') as hc, \
                 mock.patch.object(inside, 'publish_json', wraps=inside.publish_json) as publish:
                inside.worker('codex', 'fixture-parent')
                publish.assert_called_once_with(root/'worker-result.json', mock.ANY)
                hc.assert_not_called()
            result = json.loads((root/'worker-result.json').read_text())
            self.assertEqual(result, publish.call_args.args[1])
            self.assertEqual(result['exit_code'], 1)
            self.assertEqual(result['cli_pid'], 42)


if __name__ == '__main__':
    unittest.main()
