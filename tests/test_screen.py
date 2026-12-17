import unittest
from unittest.mock import Mock, patch
from pathlib import Path
from PIL import Image

from brain.tool_registry import TOOL_REGISTRY
from tools.screen_tools import capture_screen, inspect_screen


class ScreenToolsTests(unittest.TestCase):
    def test_screen_tool_registered_as_safe(self):
        self.assertIn("inspect_screen", TOOL_REGISTRY)
        self.assertEqual(TOOL_REGISTRY["inspect_screen"]["permission"], "SAFE")
        self.assertIn("query", TOOL_REGISTRY["inspect_screen"]["parameters"]["properties"])

    def test_capture_screen_with_mock_mss(self):
        mock_sct_img = Mock()
        mock_sct_img.size = (100, 100)
        mock_sct_img.bgra = b'\x00\x00\x00\x00' * 10000

        mock_sct = Mock()
        mock_sct.monitors = [{}]
        mock_sct.grab.return_value = mock_sct_img

        with patch("mss.mss", return_value=mock_sct):
            mock_sct.__enter__ = Mock(return_value=mock_sct)
            mock_sct.__exit__ = Mock(return_value=None)
            img = capture_screen()
            self.assertIsInstance(img, Image.Image)
            self.assertEqual(img.size, (100, 100))

    def test_inspect_screen_no_text_returns_notice(self):
        with patch("tools.screen_tools.capture_screen"), \
             patch("tools.screen_tools.run_ocr", return_value=""):
            result = inspect_screen()
            self.assertTrue(result["success"])
            self.assertIn("không chứa văn bản", result["text"])

    def test_inspect_screen_with_error_traceback(self):
        mock_ocr = "Traceback (most recent call last):\nValueError: invalid literal for int() with base 10: 'abc'"
        mock_llm_response = "Lỗi ValueError: Bạn đang cố gắng chuyển đổi chuỗi 'abc' sang số nguyên."

        with patch("tools.screen_tools.capture_screen"), \
             patch("tools.screen_tools.run_ocr", return_value=mock_ocr), \
             patch("tools.screen_tools.ask_llm", return_value=mock_llm_response) as mock_ask:
            result = inspect_screen("xem màn hình lỗi gì")
            self.assertTrue(result["success"])
            self.assertIn("ValueError", result["text"])
            self.assertEqual(result["ocr_text"], mock_ocr)
            mock_ask.assert_called_once()
            call_messages = mock_ask.call_args[0][0]
            self.assertIn("xem màn hình lỗi gì", call_messages[1]["content"])
            self.assertIn(mock_ocr, call_messages[1]["content"])

    def test_inspect_screen_failure_contained(self):
        with patch("tools.screen_tools.capture_screen", side_effect=RuntimeError("Screen locked")):
            result = inspect_screen()
            self.assertFalse(result["success"])
            self.assertIn("Screen locked", result["error"])


if __name__ == "__main__":
    unittest.main()
