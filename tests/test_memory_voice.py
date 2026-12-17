import tempfile
import io
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
from memory import database, memory_service as memory
from tools import project_tools, app_tools, file_tools
from voice.pipeline import VoicePipeline


class MemoryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.path_patch = patch.object(database, 'DATABASE_PATH', self.root / 'test.db')
        self.path_patch.start()
        self.addCleanup(self.path_patch.stop)
        database.initialize_database()

    def test_project_validation_and_case_insensitive_edit(self):
        self.assertFalse(memory.save_project('', str(self.root))['success'])
        self.assertFalse(memory.save_project('missing', str(self.root / 'absent'))['success'])
        self.assertTrue(memory.save_project('Demo', str(self.root), 'ANDROID')['success'])
        self.assertTrue(memory.save_project('demo', str(self.root), 'python')['success'])
        projects = memory.list_projects()['projects']
        self.assertEqual(len(projects), 1)
        self.assertEqual(projects[0]['project_type'], 'python')

    def test_alias_target_validation(self):
        self.assertFalse(memory.save_alias('x', 'shell', 'cmd')['success'])
        self.assertFalse(memory.save_alias('x', 'application', 'cmd')['success'])
        self.assertFalse(memory.save_alias('x', 'project', 'absent')['success'])
        self.assertTrue(memory.save_alias('browser', 'application', 'chrome')['success'])

    def test_open_project_then_last_project(self):
        memory.save_project('Demo', str(self.root), 'android')
        memory.save_alias('work', 'project', 'Demo')
        with patch.object(project_tools.subprocess, 'Popen') as launch:
            self.assertTrue(project_tools.open_project('work')['success'])
            result = project_tools.open_last_project('android')
            self.assertTrue(result['success'])
            self.assertEqual(result['name'], 'Demo')
            self.assertEqual(launch.call_count, 2)
            self.assertFalse(launch.call_args.kwargs['shell'])

    def test_failed_launch_does_not_set_last_opened(self):
        memory.save_project('Demo', str(self.root))
        with patch.object(project_tools.subprocess, 'Popen', side_effect=OSError('no app')):
            self.assertFalse(project_tools.open_project('Demo')['success'])
        self.assertIsNone(memory.get_project('Demo')['project']['last_opened'])

    def test_application_alias_keeps_allowlist(self):
        memory.save_alias('browser', 'application', 'chrome')
        with patch.object(app_tools.os.path, 'exists', return_value=True), patch.object(app_tools.subprocess, 'Popen') as launch:
            self.assertTrue(app_tools.open_application('browser')['success'])
            self.assertFalse(app_tools.open_application('powershell')['success'])
            launch.assert_called_once()

    def test_router_audit_and_denied_write(self):
        from brain.tool_router import execute_tool
        result = execute_tool('save_project', {'name': 'Demo', 'path': str(self.root)})
        self.assertFalse(result['success'])
        self.assertEqual(memory.list_projects()['projects'], [])
        row = memory.get_tool_history()['history'][0]
        self.assertEqual(row['result_summary'], 'denied')
        self.assertNotIn(str(self.root), row['arguments'])

    def test_confirmed_write_and_delete(self):
        from brain.tool_router import execute_tool
        self.assertTrue(execute_tool('save_project', {'name': 'Demo', 'path': str(self.root)}, confirm=lambda *a: True)['success'])
        self.assertTrue(execute_tool('delete_project', {'name': 'Demo'}, confirm=lambda *a: True)['success'])
        self.assertTrue(self.root.is_dir())
        self.assertEqual(memory.list_projects()['projects'], [])

    def test_search_scope_and_limit(self):
        allowed = self.root / 'allowed'
        allowed.mkdir()
        (allowed / 'match.txt').write_text('allowed')
        (self.root / 'match_private.txt').write_text('private')
        with patch.object(file_tools, 'ALLOWED_DIRECTORIES', [str(allowed)]):
            result = file_tools.search_file('match')
            self.assertEqual(len(result['results']), 1)
            self.assertFalse(file_tools.search_file('')['success'])
            self.assertFalse(file_tools.search_file('match', 0)['success'])


class VoiceTests(unittest.TestCase):
    def setUp(self):
        output = patch('sys.stdout', new_callable=io.StringIO)
        output.start()
        self.addCleanup(output.stop)

    def make_pipeline(self):
        self.events = []
        def record(**kwargs):
            self.events.append('record')
            self.record_path = Path(kwargs['output_path'])
            self.record_path.write_bytes(b'test')
            return {'success': True, 'path': str(self.record_path)}
        self.transcribe = Mock(return_value={'success': True, 'text': 'hello'})
        self.agent = Mock(return_value={'success': True, 'response': 'reply'})
        self.speaker = Mock(return_value={'success': True})
        return VoicePipeline(record=record, transcribe=self.transcribe, agent=self.agent,
                             speaker=self.speaker, state_callback=self.events.append)

    def test_complete_turn_order_and_cleanup(self):
        pipeline = self.make_pipeline()
        self.assertTrue(pipeline.run_turn()['tts_success'])
        self.assertEqual(self.events, ['Listening', 'record', 'Transcribing', 'Thinking / Executing', 'Speaking', 'Idle'])
        self.assertFalse(self.record_path.exists())

    def test_empty_transcript_never_calls_agent(self):
        pipeline = self.make_pipeline()
        self.transcribe.return_value = {'success': True, 'text': ''}
        self.assertFalse(pipeline.run_turn()['success'])
        self.agent.assert_not_called()
        self.speaker.assert_not_called()
        self.assertFalse(self.record_path.exists())

    def test_transcriber_error_returns_idle(self):
        pipeline = self.make_pipeline()
        self.transcribe.side_effect = RuntimeError('model unavailable')
        self.assertFalse(pipeline.run_turn()['success'])
        self.assertEqual(pipeline.state, 'Idle')
        self.assertFalse(self.record_path.exists())

    def test_interrupt_cleans_audio(self):
        pipeline = self.make_pipeline()
        self.transcribe.side_effect = KeyboardInterrupt()
        with self.assertRaises(KeyboardInterrupt):
            pipeline.run_turn()
        self.assertEqual(pipeline.state, 'Idle')
        self.assertFalse(self.record_path.exists())

    def test_tts_failure_preserves_text(self):
        pipeline = self.make_pipeline()
        self.speaker.return_value = {'success': False, 'error': 'no Vietnamese voice'}
        result = pipeline.run_turn()
        self.assertEqual(result['response'], 'reply')
        self.assertFalse(result['tts_success'])

    def test_confirmation_passes_through(self):
        pipeline = self.make_pipeline()
        confirm = Mock(return_value=False)
        pipeline.run_turn(confirm=confirm)
        self.assertIs(self.agent.call_args.kwargs['confirm'], confirm)

    def test_wake_variants_supported(self):
        from voice.wake_word import matches_wake
        self.assertTrue(matches_wake('Jar vis', 0.6))
        self.assertTrue(matches_wake('hey jarvis', 0.5))
        self.assertFalse(matches_wake('other phrase', 0.9))

    def test_microphone_auto_gain(self):
        import numpy as np
        from unittest.mock import patch
        from voice.microphone import record_audio

        # Giả lập tín hiệu mic nhỏ: biên độ 0.05
        faint_audio = np.ones((16000, 1), dtype="float32") * 0.05
        with patch("sounddevice.rec", return_value=faint_audio), \
             patch("sounddevice.wait"), \
             patch("soundfile.write") as mock_write:
            res = record_audio(duration=1, output_path="dummy.wav")
            self.assertTrue(res["success"])
            self.assertGreater(res["gain_applied"], 1.0)
            written_audio = mock_write.call_args.args[1]
            self.assertGreater(np.max(written_audio), 0.05)
            self.assertLessEqual(np.max(written_audio), 0.99)


if __name__ == '__main__':
    unittest.main()
