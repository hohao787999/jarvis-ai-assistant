"""Unit tests for F9 (Reader) and F10 (Translator) Windows hotkeys and selection capture."""
import ctypes
from importlib.machinery import SourceFileLoader
import importlib.util
from pathlib import Path
import unittest
from unittest.mock import MagicMock, patch

ROOT = Path(__file__).resolve().parent.parent


def _load_pyw(name: str, filename: str):
    path = str(ROOT / filename)
    loader = SourceFileLoader(name, path)
    spec = importlib.util.spec_from_loader(name, loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


class TestHotkeysF9F10(unittest.TestCase):
    def test_win32_input_struct_size_is_40_bytes_on_64bit(self):
        from voice import screen_reader
        reader_mod = _load_pyw("jarvis_reader_mod", "jarvis_reader.pyw")
        translator_mod = _load_pyw("jarvis_translator_mod", "jarvis_translator.pyw")

        expected = 40 if ctypes.sizeof(ctypes.c_void_p) == 8 else 28
        self.assertEqual(ctypes.sizeof(screen_reader.INPUT), expected)
        self.assertEqual(ctypes.sizeof(reader_mod.INPUT), expected)
        self.assertEqual(ctypes.sizeof(translator_mod.INPUT), expected)

    def test_send_ctrl_c_uses_full_struct_and_fallback(self):
        reader_mod = _load_pyw("jarvis_reader_mod_send", "jarvis_reader.pyw")
        with patch.object(reader_mod.user32, "SendInput", return_value=4) as mock_send, \
             patch.object(reader_mod.user32, "keybd_event") as mock_keybd:
            reader_mod.send_ctrl_c()
            mock_send.assert_called_once()
            self.assertEqual(mock_send.call_args[0][0], 4)
            self.assertEqual(mock_send.call_args[0][2], ctypes.sizeof(reader_mod.INPUT))
            mock_keybd.assert_not_called()

        # When SendInput is blocked (returns 0), keybd_event fallback must execute
        with patch.object(reader_mod.user32, "SendInput", return_value=0), \
             patch.object(reader_mod.user32, "keybd_event") as mock_keybd, \
             patch.object(reader_mod.time, "sleep"):
            reader_mod.send_ctrl_c()
            self.assertEqual(mock_keybd.call_count, 4)

    def test_translator_popup_does_not_call_api_on_empty_selection(self):
        from voice import translator
        mock_thread_cls = MagicMock()
        with patch("voice.translator.threading.Thread", mock_thread_cls):
            popup = translator.show_translation_popup("", clipboard_fallback="Hello world")
            self.assertTrue(popup.is_empty)
            self.assertEqual(popup.clipboard_fallback, "Hello world")
            mock_thread_cls.assert_called_once()

        # Verify TranslationPopup when non-empty sets is_empty=False
        mock_thread_cls.reset_mock()
        with patch("voice.translator.threading.Thread", mock_thread_cls):
            popup_ok = translator.show_translation_popup("Artificial intelligence")
            self.assertFalse(popup_ok.is_empty)
            self.assertEqual(popup_ok.original_text, "Artificial intelligence")

    def test_web_api_read_and_translate_selected_text(self):
        from ui.web_app import JarvisWebAPI
        api = JarvisWebAPI()

        mock_reader = MagicMock()
        mock_reader.is_speaking = False
        with patch("voice.screen_reader.JarvisTextReader", return_value=mock_reader):
            res = api.read_selected_text("Xin chào Jarvis")
            self.assertTrue(res.get("success"))
            mock_reader.read_text.assert_called_once_with("Xin chào Jarvis")

        with patch("voice.translator.show_translation_popup") as mock_popup:
            res_t = api.translate_selected_text("Hello Jarvis")
            self.assertTrue(res_t.get("success"))
            mock_popup.assert_called_once_with("Hello Jarvis", clipboard_fallback="")


if __name__ == "__main__":
    unittest.main()
