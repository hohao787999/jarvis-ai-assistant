"""Regression cases from the September 10 audit. No live audio or personal data."""
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import Mock, patch


class AuditRegressions(unittest.TestCase):
    def test_json_every_chunk_boundary_and_unicode_surrogates(self):
        from voice.text_to_speech import StreamingSentenceExtractor
        expected = 'Xin chào bạn! Tôi là Jarvis 😀.'
        for order in ({'type': 'message', 'content': expected}, {'content': expected, 'type': 'message'}):
            raw = json.dumps(order, ensure_ascii=True)
            for boundary in range(len(raw) + 1):
                sentences = []
                parser = StreamingSentenceExtractor(sentences.append)
                parser.feed(raw[:boundary])
                parser.feed(raw[boundary:])
                parser.finish()
                self.assertEqual(' '.join(sentences), expected)

    def test_tool_arguments_and_incomplete_json_are_never_spoken(self):
        from voice.text_to_speech import StreamingSentenceExtractor
        for raw in ['{"content":"message. execute!", "type":"tool_call"}', '{"type":"message","content":"unfinished']:
            output = []
            parser = StreamingSentenceExtractor(output.append)
            for character in raw:
                parser.feed(character)
            parser.finish()
            self.assertEqual(output, [])

    def test_boolean_rejects_truthy_strings_and_numbers(self):
        from brain.tool_validator import validate_arguments
        for value in ['false', 0, 1, {}, None]:
            self.assertFalse(validate_arguments('git_diff', {'staged': value})[0])
        for value in [True, False]:
            self.assertTrue(validate_arguments('git_diff', {'staged': value})[0])

    def test_ocr_failure_differs_from_empty_success(self):
        from tools.document_parser import run_ocr
        with patch('tools.document_parser.subprocess.run', return_value=Mock(returncode=1, stderr='OCR engine missing')):
            with self.assertRaisesRegex(RuntimeError, 'OCR'):
                run_ocr('fixture.png')
        with patch('tools.document_parser.subprocess.run', return_value=Mock(returncode=0, stdout='')):
            self.assertEqual(run_ocr('fixture.png'), '')
        with patch('tools.document_parser.subprocess.run', side_effect=subprocess.TimeoutExpired('ocr', 10)):
            with self.assertRaisesRegex(RuntimeError, '10'):
                run_ocr('fixture.png')

    def test_screen_does_not_claim_no_errors_when_ocr_failed(self):
        from tools.screen_tools import inspect_screen
        with patch('tools.screen_tools.capture_screen'), patch('tools.screen_tools.run_ocr', side_effect=RuntimeError('OCR failed')):
            self.assertFalse(inspect_screen()['success'])

    def test_nested_repository_requires_explicit_permission(self):
        from tools.git_tools import resolve_repo
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            nested = root / 'nested'
            (nested / '.git').mkdir(parents=True)
            with patch('tools.git_tools._get_allowed_repositories', return_value=[root]):
                with self.assertRaises(PermissionError):
                    resolve_repo(nested)

    def test_frozen_tools_share_mutable_settings_path(self):
        from paths import get_settings_path
        from tools import browser_engine, git_tools
        self.assertEqual(browser_engine.SETTINGS_PATH, get_settings_path())
        self.assertEqual(git_tools.SETTINGS_PATH, get_settings_path())

    def test_square_and_cube_support_prefix_and_suffix(self):
        from tools.math_tools import solve_vietnamese_math
        for question in ['bình phương của 1 tỉ 250k', '1 tỉ 250k bình phương bằng bao nhiêu']:
            self.assertIn('1.000.500.062.500.000.000', solve_vietnamese_math(question))
        for question in ['lập phương của 12', '12 lập phương bằng bao nhiêu']:
            self.assertIn('1.728', solve_vietnamese_math(question))

    def test_integer_above_float_precision_is_preserved(self):
        from tools.math_tools import parse_vietnamese_number
        self.assertEqual(parse_vietnamese_number('9007199254740993'), 9007199254740993)

    def test_delayed_build_error_uses_ui_event_queue(self):
        from ui.app import JarvisApp
        app = Mock()
        def thread_factory(target, **kwargs):
            thread = Mock()
            thread.start.side_effect = target
            return thread
        with patch('ui.app.updater.check_update', return_value={'has_update': False, 'can_rebuild': True, 'message': 'test'}), patch('ui.app.messagebox.askyesno', return_value=True), patch('ui.app.updater.rebuild_from_source', side_effect=RuntimeError('build probe')), patch('ui.app.threading.Thread', side_effect=thread_factory):
            JarvisApp.check_and_apply_update(app)
        events = [call.args[0] for call in app.events.put.call_args_list]
        self.assertTrue(any('build probe' in event.get('text', '') for event in events))
        self.assertEqual(events[-1]['kind'], 'update_finished')
        app.root.after.assert_not_called()

    def test_legacy_startup_is_visible_and_removed_only_on_user_toggle(self):
        from ui import startup
        legacy = Mock()
        with patch.object(startup, '_legacy_shortcut', return_value=legacy), patch.object(startup.winreg, 'OpenKey', side_effect=FileNotFoundError):
            self.assertTrue(startup.is_enabled())
            legacy.unlink.assert_not_called()
        with patch.object(startup, '_legacy_shortcut', return_value=legacy), patch.object(startup.winreg, 'CreateKeyEx'), patch.object(startup.winreg, 'DeleteValue'):
            startup.set_enabled(False)
            legacy.unlink.assert_called_once()
