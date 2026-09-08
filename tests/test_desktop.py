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


if __name__ == '__main__':
    unittest.main()
