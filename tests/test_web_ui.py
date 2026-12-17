"""
Unit tests for Jarvis Modern Web UI and JarvisWebAPI bridge.
"""
import json
from pathlib import Path
import unittest
from unittest.mock import patch, MagicMock

from paths import ROOT_DIR
from ui.web_app import JarvisWebAPI, THEME_DISPLAY_NAMES


class TestJarvisWebUI(unittest.TestCase):
    def setUp(self):
        self.api = JarvisWebAPI()
        self.api.tts_enabled = False  # Tắt TTS để test chạy nhanh

    def test_web_assets_exist_and_valid(self):
        web_dir = ROOT_DIR / "ui" / "web"
        html_path = web_dir / "index.html"
        css_path = web_dir / "style.css"
        js_path = web_dir / "app.js"

        self.assertTrue(html_path.exists(), "index.html missing")
        self.assertTrue(css_path.exists(), "style.css missing")
        self.assertTrue(js_path.exists(), "app.js missing")

        html_content = html_path.read_text(encoding="utf-8")
        css_content = css_path.read_text(encoding="utf-8")
        js_content = js_path.read_text(encoding="utf-8")

        self.assertGreater(len(html_content), 500)
        self.assertGreater(len(css_content), 500)
        self.assertGreater(len(js_content), 500)

        # Kiểm tra đủ 10 theme trong CSS
        for theme_key in THEME_DISPLAY_NAMES.keys():
            self.assertIn(f'[data-theme="{theme_key}"]', css_content)

    @patch("ui.web_app.get_live_weather")
    def test_get_system_stats(self, mock_weather):
        mock_weather.return_value = {"success": True, "temperature": 27.5, "description": "Nắng"}
        stats = self.api.get_system_stats()
        self.assertTrue(stats.get("success"))
        self.assertIn("cpu_ram", stats)
        self.assertIn("brightness", stats)
        self.assertIn("reminders_count", stats)
        self.assertTrue(stats.get("ai_online"))

    @patch("ui.web_app.threading.Thread")
    def test_toggle_mic(self, mock_thread):
        initial = self.api.is_listening
        res = self.api.toggle_mic()
        self.assertEqual(res["is_listening"], not initial)
        self.assertEqual(self.api.is_listening, not initial)
        # Toggle off to restore clean state
        self.api.toggle_mic()

    def test_theme_save_and_get(self):
        # Lưu theme hiện tại để restore
        orig = self.api.get_saved_theme()

        try:
            ok = self.api.save_theme("cybermint")
            self.assertTrue(ok)

            saved = self.api.get_saved_theme()
            self.assertEqual(saved["key"], "cybermint")
            self.assertEqual(saved["name"], THEME_DISPLAY_NAMES["cybermint"])

            # Test obsidian_mauve
            ok_obsidian = self.api.save_theme("obsidian_mauve")
            self.assertTrue(ok_obsidian)
            saved_obsidian = self.api.get_saved_theme()
            self.assertEqual(saved_obsidian["key"], "obsidian_mauve")
            self.assertEqual(saved_obsidian["name"], THEME_DISPLAY_NAMES["obsidian_mauve"])
        finally:
            self.api.save_theme(orig.get("key", "sakura"))

    @patch("tools.media_tools.subprocess.run")
    def test_set_brightness(self, mock_run):
        mock_run.return_value = MagicMock(returncode=0, stdout="", stderr="")
        res = self.api.set_brightness(75)
        self.assertTrue(res.get("success"))
        self.assertEqual(self.api._current_brightness, 75)

    @patch("tools.media_tools.ctypes.windll.user32.keybd_event")
    def test_media_control(self, mock_keybd):
        res = self.api.media_control("play_pause")
        self.assertTrue(res.get("success"))

    def test_clean_clipboard(self):
        res = self.api.clean_clipboard()
        # smart_clipboard hoạt động và trả kết quả
        self.assertIn("success", res)

    @patch("ui.web_app.run_agent")
    def test_send_message_and_chat_history(self, mock_agent):
        mock_agent.return_value = {
            "success": True,
            "response": "Chào bạn, tôi là Jarvis."
        }
        resp = self.api.send_message("Xin chào")
        self.assertEqual(resp, "Chào bạn, tôi là Jarvis.")

        # Kiểm tra tin nhắn được lưu vào SQLite
        history = self.api.get_chat_history()
        self.assertGreaterEqual(len(history), 2)
        senders = [h["sender"] for h in history]
        self.assertIn("Bạn", senders)
        self.assertIn("Jarvis", senders)

        # Kiểm tra xóa lịch sử
        cleared = self.api.clear_chat_history()
        self.assertTrue(cleared)
        self.assertEqual(len(self.api.get_chat_history()), 0)

    def test_get_open_windows(self):
        res = self.api.get_open_windows()
        self.assertTrue(res.get("success"))
        self.assertIn("windows", res)

    def test_toggle_tts(self):
        initial = self.api.tts_enabled
        res = self.api.toggle_tts()
        self.assertEqual(res["tts_enabled"], not initial)
        self.assertEqual(self.api.tts_enabled, not initial)
        # Restore
        self.api.toggle_tts()

    def test_get_settings(self):
        res = self.api.get_settings()
        self.assertTrue(res.get("success"))
        self.assertIn("tts_enabled", res)
        self.assertIn("voice_name", res)
        self.assertIn("theme", res)
        self.assertIn("available_voices", res)
        self.assertIn("themes_list", res)
        self.assertGreaterEqual(len(res["themes_list"]), 11)

    def test_save_settings(self):
        orig = self.api.get_settings()
        try:
            res = self.api.save_settings({
                "tts_enabled": True,
                "voice_name": "vi-VN-HoaiMyNeural",
                "theme": "ironman"
            })
            self.assertTrue(res.get("success"))
            self.assertTrue(self.api.tts_enabled)
            self.assertEqual(self.api.voice_name, "vi-VN-HoaiMyNeural")

            saved = self.api.get_settings()
            self.assertTrue(saved["tts_enabled"])
            self.assertEqual(saved["voice_name"], "vi-VN-HoaiMyNeural")
        finally:
            self.api.save_settings({
                "tts_enabled": orig.get("tts_enabled", True),
                "voice_name": orig.get("voice_name", "Microsoft An - Vietnamese (Vietnam)"),
                "theme": orig.get("theme", "sakura")
            })

    @patch("ui.web_app.speak")
    def test_voice_playback(self, mock_speak):
        res = self.api.test_voice("vi-VN-NamMinhNeural")
        self.assertTrue(res.get("success"))

    def test_interactive_confirmation_approve_and_deny(self):
        import threading
        import time

        self.api.confirm_timeout_seconds = 3.0
        outcomes = {}

        def _call_approve():
            outcomes["approved"] = self.api._web_confirm("organize_folder", {"folder_path": "Downloads"})

        t1 = threading.Thread(target=_call_approve)
        t1.start()
        time.sleep(0.05)
        pending = self.api.get_pending_confirmations()
        self.assertEqual(len(pending), 1)
        req_id = pending[0]["id"]
        res = self.api.resolve_confirmation(req_id, True)
        self.assertTrue(res["success"])
        t1.join(timeout=2.0)
        self.assertTrue(outcomes.get("approved"))

        def _call_deny():
            outcomes["denied"] = self.api._web_confirm("close_application", {"app_name": "chrome"})

        t2 = threading.Thread(target=_call_deny)
        t2.start()
        time.sleep(0.05)
        pending2 = self.api.get_pending_confirmations()
        self.assertEqual(len(pending2), 1)
        self.api.resolve_confirmation(pending2[0]["id"], False)
        t2.join(timeout=2.0)
        self.assertFalse(outcomes.get("denied"))

    def test_stop_generation_and_morning_briefing(self):
        stop_res = self.api.stop_generation()
        self.assertTrue(stop_res.get("success"))
        with patch("brain.proactive_engine.get_live_weather", return_value={"success": True, "temperature": 29, "description": "Nắng", "city": "Q12", "uv_index": 3, "uv_level": "Trung bình", "humidity": 70}):
            brief = self.api.get_morning_briefing()
            self.assertTrue(brief.get("success"))
            self.assertIn("Bản tin Quản gia Jarvis", brief.get("message", ""))

    def test_google_ai_account_and_smart_model_routing(self):
        from brain.llm import select_optimal_gemini_model

        # 1. Smart Auto-Routing: lệnh đơn giản ưu tiên flash-lite, lệnh phức tạp ưu tiên model mạnh
        auto_settings = {"llm": {"gemini_model": "gemini-2.5-pro", "routing_mode": "auto"}}
        simple_models = select_optimal_gemini_model([{"role": "user", "content": "mở chrome"}], auto_settings)
        self.assertEqual(simple_models[0], "gemini-3.1-flash-lite-preview")

        complex_models = select_optimal_gemini_model([{"role": "user", "content": "phân tích và lập kế hoạch chi tiết"}], auto_settings)
        self.assertEqual(complex_models[0], "gemini-2.5-pro")

        # 2. Manual Routing: luôn ưu tiên model cố định đã chọn
        manual_settings = {"llm": {"gemini_model": "gemini-2.5-flash", "routing_mode": "manual"}}
        manual_models = select_optimal_gemini_model([{"role": "user", "content": "mở chrome"}], manual_settings)
        self.assertEqual(manual_models[0], "gemini-2.5-flash")

        # 3. Kiểm tra get_settings và open_google_ai_studio
        st = self.api.get_settings()
        self.assertIn("available_models", st)
        self.assertIn("routing_mode", st)
        self.assertGreaterEqual(len(st["available_models"]), 5)

        with patch("webbrowser.open") as mock_open:
            studio_res = self.api.open_google_ai_studio()
            self.assertTrue(studio_res["success"])
            mock_open.assert_called_once()

    def test_voice_stt_normalization_and_wake_word_toggle(self):
        from voice.speech_to_text import normalize_voice_transcript, is_whisper_hallucination

        self.assertEqual(
            normalize_voice_transcript("Jarvis, mở trình duyệt cờ Zoom và tìm kiếm tin thức."),
            "mở trình duyệt Chrome và tìm kiếm tin tức."
        )
        self.assertEqual(normalize_voice_transcript("Kiao bàn!"), "Chào bạn!")
        self.assertTrue(is_whisper_hallucination("Tạm biệt, tạm biệt."))
        self.assertFalse(is_whisper_hallucination("Mở ứng dụng Chrome cho tôi"))

        orig_wake = self.api.wake_enabled
        try:
            res = self.api.toggle_wake_word(False)
            self.assertTrue(res["success"])
            self.assertFalse(self.api.wake_enabled)
            res2 = self.api.toggle_wake_word(True)
            self.assertTrue(res2["wake_enabled"])
        finally:
            self.api.toggle_wake_word(orig_wake)


if __name__ == "__main__":
    unittest.main()
