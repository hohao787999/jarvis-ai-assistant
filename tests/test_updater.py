import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from ui import updater

class UpdaterTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        for name, value in [('RELEASE', self.root), ('RECEIPT', self.root / 'receipt.json'), ('VERSION', '1.0.0')]:
            replacement = patch.object(updater, name, value)
            replacement.start()
            self.addCleanup(replacement.stop)

    def publish(self, version='1.0.1'):
        import json
        path = self.root / f'Jarvis-Setup-{version}.exe'
        path.write_bytes(b'MZtest executable fixture')
        updater.RECEIPT.write_text(json.dumps({'version': version, 'sha256': hashlib.sha256(path.read_bytes()).hexdigest()}))
        return path

    def test_unreceipted_file_rejected(self):
        (self.root / 'Jarvis-Setup-9.0.0.exe').write_text('fake')
        self.assertIsNone(updater.find_latest_installer())

    def test_verified_version_and_tampering(self):
        path = self.publish()
        self.assertTrue(updater.check_update()['has_update'])
        path.write_bytes(b'MZchanged')
        self.assertFalse(updater.check_update()['has_update'])
        with patch('subprocess.Popen') as launch:
            with self.assertRaises(ValueError):
                updater.apply_silent_update(path)
            launch.assert_not_called()

    def test_downgrade_rejected_even_with_new_mtime(self):
        path = self.publish('0.9.0')
        self.assertFalse(updater.check_update()['has_update'])
        with self.assertRaises(ValueError):
            updater.apply_silent_update(path)

    def test_verified_installer_uses_no_shell_or_kill(self):
        path = self.publish()
        with patch('subprocess.Popen') as launch:
            self.assertTrue(updater.apply_silent_update(path))
            self.assertEqual(launch.call_args.args[0], [str(path)])
            self.assertFalse(launch.call_args.kwargs['shell'])

    def test_failed_build_never_launches_old_release(self):
        self.publish()
        with patch('subprocess.run') as build, patch('subprocess.Popen') as launch:
            build.return_value.returncode = 1
            build.return_value.stderr = 'failed'
            with self.assertRaises(RuntimeError):
                updater.rebuild_from_source()
            launch.assert_not_called()
