import io
import json
import unittest
from unittest.mock import Mock, patch
from ui.controller import Controller
from ui.app import JarvisApp
from ui import startup
from voice.wake_word import matches_wake


class DesktopTests(unittest.TestCase):
    def test_only_exact_confident_wake_phrases(self):
        self.assertTrue(matches_wake(' Hey Jarvis ', 0.8))
        self.assertFalse(matches_wake('please tell Jarvis', 0.9))
        self.assertFalse(matches_wake('Jarvis', 0.4))
        self.assertFalse(matches_wake(None))

    def test_stale_approval_is_rejected(self):
        controller = Controller(Mock())
        controller.request_id = 'new'
        controller.process = Mock()
        controller.process.poll.return_value = None
        self.assertFalse(controller.confirm('old', True))
        controller.process.stdin.write.assert_not_called()
        self.assertTrue(controller.confirm('new', True))
        payload = json.loads(controller.process.stdin.write.call_args.args[0])
        self.assertTrue(payload['accepted'])

    def test_late_result_is_ignored(self):
        app = Mock(current_id='new')
        JarvisApp._handle_event(app, {'source': 'task', 'request_id': 'old',
                                      'kind': 'response', 'text': 'old response'})
        app.add_message.assert_not_called()

    def test_stop_prevents_scheduled_wake_from_opening_mic(self):
        app = Mock(closed=False)
        app.wake_enabled.get.return_value = False
        JarvisApp._voice_after_wake(app)
        app.start_voice.assert_not_called()

    def test_disabled_mic_prevents_wake_recording(self):
        app = Mock(closed=False)
        app.wake_enabled.get.return_value = True
        app.mic_enabled.get.return_value = False
        JarvisApp._voice_after_wake(app)
        app.start_voice.assert_not_called()

    def test_startup_read_never_writes(self):
        with patch.object(startup.winreg, 'OpenKey', side_effect=FileNotFoundError), \
             patch.object(startup.winreg, 'CreateKeyEx') as write:
            self.assertFalse(startup.is_enabled())
            write.assert_not_called()

    def test_stop_cleans_recording_and_invalidates_approval(self):
        controller = Controller(Mock())
        process = Mock()
        process.poll.return_value = 0
        controller.process = process
        controller.request_id = 'recording'
        folder = Mock()
        controller.temporary['recording'] = folder
        controller.stop()
        folder.cleanup.assert_called_once()
        self.assertIsNone(controller.request_id)
        self.assertFalse(controller.confirm('recording', True))

    def test_worker_text_preserves_confirmation_callback_and_speech_setting(self):
        from ui.worker import handle_request
        callback = Mock()
        events = []
        with patch('brain.agent.run_agent', return_value={'response': 'OK', 'success': True}) as agent, \
             patch('memory.database.initialize_database'), patch('logger.configure_logging'), \
             patch('voice.text_to_speech.speak') as speak:
            handle_request({'kind':'text', 'text':'hello', 'settings':{'speak_responses':False}}, events.append, callback)
        agent.assert_called_once_with('hello', confirm=callback)
        speak.assert_not_called()
        self.assertEqual(events[-1]['kind'], 'response')

    def test_desktop_routes_worker_flag_without_opening_ui(self):
        import desktop
        with patch('sys.argv', ['desktop.py', '--worker']), \
             patch('ui.worker.main', return_value=42) as mock_worker:
            result = desktop.main()
            self.assertEqual(result, 42)
            mock_worker.assert_called_once()

    def test_desktop_routes_document_parser_flag_without_opening_ui(self):
        import desktop
        with patch('sys.argv', ['desktop.py', '--document-parser']), \
             patch('tools.document_parser.main', return_value=17) as mock_parser:
            result = desktop.main()
            self.assertEqual(result, 17)
            mock_parser.assert_called_once()

    def test_worker_command_frozen_vs_dev(self):
        from ui.controller import worker_command
        import sys
        with patch.object(sys, 'frozen', True, create=True), patch.object(sys, 'executable', r'C:\Programs\Jarvis\Jarvis.exe'):
            cmd = worker_command()
            self.assertEqual(cmd, [r'C:\Programs\Jarvis\Jarvis.exe', '--worker'])

        with patch.object(sys, 'frozen', False, create=True):
            cmd = worker_command()
            self.assertIn('-m', cmd)
            self.assertIn('ui.worker', cmd)

    def test_wake_summon_triggers_bounce_and_speech(self):
        app = Mock(closed=False)
        app.wake_enabled.get.return_value = True
        app.mic_enabled.get.return_value = True
        app.speak_enabled.get.return_value = True
        app.settings = {'voice': {'wake_reply': 'Có tôi'}}
        app.root = Mock()
        app.status = Mock()
        app.detail = Mock()

        with patch('voice.text_to_speech.speak') as mock_speak, \
             patch('threading.Thread', side_effect=lambda target, **k: Mock(start=lambda: target())):
            JarvisApp._handle_wake_summon(app)

        app.bounce.assert_called_once()
        app.set_state.assert_called_with('Speaking')
        mock_speak.assert_called_once_with('Có tôi', voice_name=None, timeout=4)
        app.root.after.assert_called_with(100, app._voice_after_wake)

    def test_screen_event_triggers_inspect_screen_action(self):
        app = Mock()
        JarvisApp._handle_event(app, {'kind': 'screen'})
        app.inspect_screen_action.assert_called_once()


if __name__ == '__main__':
    unittest.main()
