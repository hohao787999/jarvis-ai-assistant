import importlib
import io
import unittest
from unittest.mock import Mock, patch
from voice import text_to_speech as tts


class TtsTests(unittest.TestCase):
    def setUp(self):
        onecore = patch.object(tts, '_onecore_voices', return_value=[])
        self.onecore = onecore.start()
        self.addCleanup(onecore.stop)
        self.speaker = Mock()
        self.voice = Mock()
        self.voice.GetAttribute.return_value = '42A'
        self.voice.GetDescription.return_value = 'Vietnamese test voice'
        self.speaker.GetVoices.return_value.Count = 1
        self.speaker.GetVoices.return_value.Item.return_value = self.voice
        self.speaker.WaitUntilDone.return_value = True
        factory = patch('comtypes.client.CreateObject', return_value=self.speaker)
        factory.start()
        self.addCleanup(factory.stop)

    def test_selects_vietnamese_and_plain_text(self):
        self.assertTrue(tts.speak('Xin chào')['success'])
        self.assertIs(self.speaker.Voice, self.voice)
        self.assertEqual(self.speaker.Speak.call_args_list[0].args, ('Xin chào', 17))

    def test_missing_voice_preserves_silent_fallback(self):
        self.voice.GetAttribute.return_value = '409'
        self.assertFalse(tts.speak('Xin chào')['success'])
        self.speaker.Speak.assert_called_once_with('', 2)

    def test_timeout_purges_audio(self):
        self.speaker.WaitUntilDone.return_value = False
        self.assertFalse(tts.speak('Hello', timeout=0)['success'])
        self.speaker.Speak.assert_called_with('', 2)

    def test_interrupt_purges_audio(self):
        self.speaker.WaitUntilDone.side_effect = KeyboardInterrupt()
        with self.assertRaises(KeyboardInterrupt):
            tts.speak('Hello')
        self.speaker.Speak.assert_called_with('', 2)

    def test_selects_an_from_onecore_when_absent_in_legacy_list(self):
        self.voice.GetAttribute.return_value = '409'
        an = Mock()
        an.GetAttribute.return_value = '42A'
        an.GetDescription.return_value = 'Microsoft An - Vietnamese (Vietnam)'
        self.onecore.return_value = [an]
        self.assertTrue(tts.speak('Xin chào', voice_name='Microsoft An - Vietnamese (Vietnam)')['success'])
        self.assertIs(self.speaker.Voice, an)

    def test_onecore_available_voice_is_listed(self):
        an = Mock()
        an.GetAttribute.return_value = '42A'
        an.GetDescription.return_value = 'Microsoft An - Vietnamese (Vietnam)'
        self.onecore.return_value = [an]
        result = tts.available_voices()
        self.assertIn({'name': 'Microsoft An - Vietnamese (Vietnam)', 'language': '42A'}, result['voices'])

    def test_streaming_sentence_extractor(self):
        sentences = []
        extractor = tts.StreamingSentenceExtractor(sentences.append)
        chunks = [
            '{"type": "message", ',
            '"content": "Xin chào bạn! ',
            'Tôi là Jarvis trên Windows. ',
            'Bạn cần tôi giúp gì?"}'
        ]
        for chunk in chunks:
            extractor.feed(chunk)
        extractor.finish()
        self.assertEqual(len(sentences), 3)
        self.assertIn('Xin chào bạn!', sentences[0])
        self.assertIn('Tôi là Jarvis trên Windows.', sentences[1])
        self.assertIn('Bạn cần tôi giúp gì?', sentences[2])

    def test_streaming_speaker(self):
        speaker = tts.StreamingSpeaker(timeout=5)
        self.assertTrue(speaker.feed_sentence('Câu thứ nhất.'))
        self.assertTrue(speaker.wait_done())
        self.speaker.Speak.assert_called_with('Câu thứ nhất.', 17)



class UiTests(unittest.TestCase):
    def test_import_manual_diagnostics_has_no_side_effects(self):
        with patch('builtins.input', side_effect=AssertionError('input on import')), patch('subprocess.Popen', side_effect=AssertionError('launch on import')):
            for name in ['test_agent', 'test_audio', 'test_memory', 'test_microphone', 'test_tools', 'test_voice', 'manage_memory', 'main']:
                importlib.import_module(name)

    def test_text_main_exit_without_live_services(self):
        import main
        with patch('sys.argv', ['main.py']), patch('sys.stdout', new_callable=io.StringIO), patch('builtins.input', return_value='exit'), patch.object(main, 'initialize_database'), patch.object(main, 'configure_logging'), patch.object(main, 'load_settings', return_value={}):
            self.assertEqual(main.main(), 0)

    def test_console_confirmation_defaults_to_cancel(self):
        from security.console import confirm_action
        with patch('sys.stdout', new_callable=io.StringIO), patch('builtins.input', return_value=''):
            self.assertFalse(confirm_action('save_project', {'name': 'demo'}))


if __name__ == '__main__':
    unittest.main()
