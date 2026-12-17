"""
Modern Web Dashboard for Jarvis Butler powered by pywebview & Microsoft Edge WebView2.
Provides rich HTML5/CSS3 interface with 10 themes, voice waveform, and 59 PC Butler tools.
"""
import json
import logging
import os
from pathlib import Path
import re
import threading
import time
import uuid

import psutil
import webview

from brain.agent import run_agent
from brain.llm import (
    load_settings,
    GEMINI_MODEL_CATALOG,
    get_gemini_api_key,
    get_masked_api_key,
    save_gemini_api_key,
    verify_gemini_connection,
    reset_llm_clients,
)
from brain.proactive_engine import get_morning_briefing, ProactiveButlerDaemon
from logger import logger
from paths import INTERNAL_DIR, ROOT_DIR, SETTINGS_PATH, TEMP_DIR
from tools.media_tools import media_control, set_brightness
from tools.window_tools import minimize_all_windows, list_open_windows, focus_window, close_application
from tools.clipboard_tools import smart_clipboard
from tools.organization_tools import organize_folder
from tools.weather_tools import get_live_weather
from tools.reminder_tools import list_reminders, set_reminder, cancel_reminder, restore_pending_reminders
from memory.chat_history import add_chat_message, get_chat_history, clear_chat_history
from memory.memory_service import auto_extract_memory_facts
from voice.text_to_speech import speak, available_voices


THEME_DISPLAY_NAMES = {
    "sakura": "🌸 Sakura (Hồng Đào)",
    "citrus": "🍃 Citrus & Mint (Bạc Hà & Cam)",
    "sky": "☀️ Clear Sky (Bầu Trời Nắng Sáng)",
    "scandi": "🍯 Scandi Amber (Trắng & Vàng Mật)",
    "candy": "🦄 Candy Pastel (Kẹo Ngọt)",
    "ironman": "⚡ Arc Reactor (Iron Man Cyan)",
    "cybermint": "💎 Cyber Mint (Xanh Ngọc Đêm)",
    "nebula": "🌌 Nebula Cyberpunk (Tím Neon)",
    "titanium": "🕶️ Titanium Minimalist (Apple Dark)",
    "amber": "☕ Warm Amber (Cà Phê Trầm Ấm)",
    "obsidian_mauve": "🌌 Obsidian Mauve (Hồng Tro Huyền Bí)",
}


class JarvisWebAPI:
    """JavaScript API bridge exposed to the WebView."""

    def __init__(self, window=None):
        self._window = window
        self.is_listening = False
        self._current_brightness = 80
        self._cached_weather = None
        self._weather_time = 0
        self._pending_confirms = {}
        self._confirm_lock = threading.Lock()
        self.confirm_timeout_seconds = 60.0
        self._cancel_event = threading.Event()

        # Khôi phục lịch nhắc việc bền vững từ SQLite
        try:
            restore_pending_reminders()
        except Exception:
            pass

        # Load settings
        settings = {}
        try:
            settings = load_settings()
        except Exception:
            pass
        voice_cfg = settings.get("voice", {})
        self.tts_enabled = voice_cfg.get("tts_enabled", True)
        raw_voice = voice_cfg.get("voice_name", "vi-VN-HoaiMyNeural")
        if any(eng in raw_voice.lower() for eng in ("david", "zira", "mark")):
            raw_voice = "vi-VN-HoaiMyNeural"
        self.voice_name = raw_voice
        self.wake_enabled = bool(voice_cfg.get("wake_enabled", True))
        self._wake_stop_event = threading.Event()
        self._wake_thread = None

    def set_window(self, window):
        self._window = window

    def _web_confirm(self, tool_name: str, arguments: dict) -> bool:
        """
        Cầu nối xác nhận tương tác (Interactive Confirmation Bridge) giữa Agent và WebView2 UI.
        Hiển thị hộp thoại xác nhận trên giao diện Web và chờ người dùng bấm Đồng ý / Từ chối.
        """
        req_id = uuid.uuid4().hex
        evt = threading.Event()
        entry = {
            "id": req_id,
            "tool": str(tool_name),
            "arguments": arguments if isinstance(arguments, dict) else {},
            "event": evt,
            "approved": False,
        }
        with self._confirm_lock:
            self._pending_confirms[req_id] = entry

        if self._window:
            try:
                payload = json.dumps({
                    "id": req_id,
                    "tool": entry["tool"],
                    "arguments": entry["arguments"],
                }, ensure_ascii=False)
                self._window.evaluate_js(
                    f"window.showConfirmModal && window.showConfirmModal({payload})"
                )
            except Exception as exc:
                logger.warning("Không thể mở modal xác nhận trên WebView: %s", exc)

        evt.wait(timeout=self.confirm_timeout_seconds)
        with self._confirm_lock:
            finished = self._pending_confirms.pop(req_id, entry)
        return finished.get("approved") is True

    def resolve_confirmation(self, req_id: str, approved: bool) -> dict:
        """Nhận quyết định Đồng ý / Từ chối từ modal xác nhận trên giao diện Web."""
        with self._confirm_lock:
            entry = self._pending_confirms.get(req_id)
            if not entry:
                return {"success": False, "error": "Yêu cầu xác nhận đã hết hạn hoặc không tồn tại."}
            entry["approved"] = (approved is True)
            entry["event"].set()
        return {"success": True, "req_id": req_id, "approved": (approved is True)}

    def get_pending_confirmations(self) -> list:
        """Trả về danh sách các yêu cầu xác nhận đang chờ người dùng."""
        with self._confirm_lock:
            return [
                {"id": v["id"], "tool": v["tool"], "arguments": v["arguments"]}
                for v in self._pending_confirms.values()
            ]

    def _on_agent_progress(self, status_text: str):
        """Đẩy thông báo tiến độ bước suy luận ReAct lên giao diện Web."""
        if self._window and status_text:
            try:
                safe_txt = json.dumps(str(status_text), ensure_ascii=False)
                self._window.evaluate_js(f"window.onAgentProgress && window.onAgentProgress({safe_txt})")
            except Exception:
                pass

    def stop_generation(self) -> dict:
        """Dừng ngay lượt suy luận ReAct hoặc ngắt giọng nói TTS đang phát (Voice Barge-in)."""
        self._cancel_event.set()
        self.is_listening = False
        try:
            from voice.edge_tts_client import EdgeTTSClient
            EdgeTTSClient.get_instance().stop()
        except Exception:
            pass
        self._update_voice_ui("Idle", "Đã dừng", "var(--text-main)")
        return {"success": True, "message": "Đã dừng tác vụ."}

    def get_morning_briefing(self) -> dict:
        """Lấy bản tin Quản gia chủ động (Morning Briefing)."""
        return get_morning_briefing()

    def send_message(self, query: str) -> str:
        """Thực thi câu lệnh người dùng qua Agent và trả lời bằng giọng đã chọn."""
        if not query or not query.strip():
            return "Tôi không nhận được nội dung tin nhắn."

        q = query.strip()
        logger.info("JarvisWebAPI send_message: %s", q)
        self._cancel_event.clear()

        # Tự động trích xuất thông tin người dùng (Auto Fact-Extractor Phase 3)
        try:
            auto_extract_memory_facts(q)
        except Exception:
            pass

        # Lưu tin nhắn người dùng vào SQLite
        try:
            add_chat_message("Bạn", q)
        except Exception:
            pass

        try:
            res = run_agent(
                q,
                confirm=self._web_confirm,
                progress_callback=self._on_agent_progress,
                cancel_event=self._cancel_event
            )
            resp = res.get("response", "Đã xử lý xong.")

            # Lưu phản hồi của Jarvis vào SQLite
            try:
                add_chat_message("Jarvis", resp, tool_used=res.get("tool"))
            except Exception:
                pass

            # Đọc phản hồi bằng giọng nói nếu bật TTS
            if self.tts_enabled and resp:
                clean_speech = re.sub(r'[*_#`•\-\n]+', ' ', resp)
                clean_speech = re.sub(r'[ \t]+', ' ', clean_speech).strip()
                if len(clean_speech) > 400:
                    clean_speech = clean_speech[:400] + "..."
                threading.Thread(
                    target=speak,
                    args=(clean_speech,),
                    kwargs={"voice_name": self.voice_name},
                    daemon=True
                ).start()

            return resp
        except Exception as exc:
            logger.error("Lỗi xử lý tin nhắn: %s", exc)
            return f"Lỗi xử lý: {exc}"

    def get_chat_history(self) -> list:
        """Lấy lịch sử đàm thoại từ SQLite."""
        return get_chat_history(limit=150)

    def clear_chat_history(self) -> bool:
        """Xóa toàn bộ lịch sử đàm thoại."""
        return clear_chat_history()

    def get_open_windows(self) -> dict:
        """Liệt kê danh sách các cửa sổ đang mở."""
        return list_open_windows()

    def focus_window(self, title_or_app: str) -> dict:
        """Chuyển sang cửa sổ ứng dụng."""
        return focus_window(title_or_app)

    def close_application(self, app_name: str) -> dict:
        """Đóng ứng dụng."""
        return close_application(app_name)

    def get_installed_apps(self, query: str = "", force_refresh: bool = False) -> dict:
        """Lấy danh bạ toàn bộ ứng dụng đã nhận diện trên laptop (hỗ trợ tìm kiếm và quét mới)."""
        try:
            from tools.app_tools import discover_installed_apps
            return discover_installed_apps(query=query or "", force_refresh=bool(force_refresh), limit=250)
        except Exception as exc:
            logger.error("Lỗi get_installed_apps: %s", exc)
            return {"success": False, "error": str(exc), "apps": []}

    def launch_app(self, app_name: str) -> dict:
        """Mở ngay lập tức một ứng dụng trong danh bạ trên laptop."""
        try:
            from tools.app_tools import launch_discovered_app
            return launch_discovered_app(app_name)
        except Exception as exc:
            logger.error("Lỗi launch_app: %s", exc)
            return {"success": False, "error": str(exc)}

    def scan_system_capabilities(self) -> dict:
        """
        Quét toàn diện máy tính để cập nhật danh bạ ứng dụng mới, dự án/workspace,
        chỉ mục tệp tin và kiểm tra các dịch vụ chức năng của Jarvis.
        """
        try:
            from tools.app_tools import scan_and_update_system
            res = scan_and_update_system()
            if res.get("success") and res.get("message"):
                try:
                    add_chat_message("Jarvis", res["message"], tool_used="scan_and_update_system")
                except Exception:
                    pass
            return res
        except Exception as exc:
            logger.error("Lỗi scan_system_capabilities: %s", exc)
            return {"success": False, "error": str(exc)}

    def cancel_reminder(self, reminder_id: int) -> dict:
        """Hủy nhắc việc theo ID."""
        return cancel_reminder(reminder_id)

    def read_selected_text(self, text: str = "") -> dict:
        """Đọc văn bản đang bôi đen (hoặc text truyền từ WebView) qua JarvisTextReader (F9)."""
        try:
            from voice.screen_reader import get_selected_text, JarvisTextReader
            content = (text or "").strip() if isinstance(text, str) else ""
            if not content:
                content = get_selected_text()
            if not hasattr(self, "_text_reader") or self._text_reader is None:
                self._text_reader = JarvisTextReader(voice_name=self.voice_name)
            if self._text_reader.is_speaking and not (isinstance(text, str) and text.strip()):
                self._text_reader.stop()
                return {"success": True, "stopped": True, "message": "Đã dừng đọc văn bản."}
            if not content:
                return {"success": False, "error": "Chưa có văn bản nào được bôi đen."}
            self._text_reader.read_text(content)
            return {"success": True, "length": len(content), "preview": content[:80]}
        except Exception as exc:
            logger.error("Lỗi read_selected_text: %s", exc)
            return {"success": False, "error": str(exc)}

    def translate_selected_text(self, text: str = "") -> dict:
        """Mở cửa sổ dịch sang Tiếng Việt cho văn bản đang bôi đen (F10)."""
        try:
            from voice.screen_reader import get_selected_text, get_clipboard_text
            from voice.translator import show_translation_popup
            content = (text or "").strip() if isinstance(text, str) else ""
            fallback = ""
            if not content:
                content = get_selected_text()
            if not content:
                fallback = get_clipboard_text()
            show_translation_popup(content, clipboard_fallback=fallback)
            return {"success": bool(content), "length": len(content), "preview": content[:80]}
        except Exception as exc:
            logger.error("Lỗi translate_selected_text: %s", exc)
            return {"success": False, "error": str(exc)}

    def start_swarm_rebuild(self) -> bool:
        """Kích hoạt bầy chuột AI Swarm Rebuild qua WebView evaluate_js."""
        if self._window:
            try:
                self._window.evaluate_js("window.startSwarmRebuild && window.startSwarmRebuild()")
                return True
            except Exception as exc:
                logger.warning("Lỗi kích hoạt Swarm Rebuild: %s", exc)
        return False

    def toggle_swarm_rebuild(self) -> bool:
        """Bật/tắt bầy chuột AI Swarm Rebuild qua WebView evaluate_js."""
        if self._window:
            try:
                self._window.evaluate_js("window.toggleSwarmRebuild && window.toggleSwarmRebuild()")
                return True
            except Exception as exc:
                logger.warning("Lỗi toggle Swarm Rebuild: %s", exc)
        return False

    def toggle_mic(self) -> dict:
        """Bật/tắt thu âm giọng nói thực tế và thực thi lệnh qua AI."""
        if self.is_listening:
            self.is_listening = False
            self._update_voice_ui("Idle", "Sẵn sàng", "var(--text-main)")
            return {"is_listening": False, "label": "Sẵn sàng"}

        self.is_listening = True
        if hasattr(self, "_wake_cycle_abort"):
            self._wake_cycle_abort.set()
        self._update_voice_ui("Listening", "Đang lắng nghe...", "var(--accent)")
        threading.Thread(target=self._voice_record_and_execute, daemon=True).start()
        return {"is_listening": True, "label": "Đang lắng nghe..."}

    def _update_voice_ui(self, state: str, label: str, color: str):
        if self._window:
            try:
                self._window.evaluate_js(f"window.onVoiceState('{state}', '{label}', '{color}')")
            except Exception:
                pass

    def _play_audio_cue(self, kind: str = "start", blocking: bool = False):
        """Phát tín hiệu âm thanh ngắn báo hiệu Micro đã sẵn sàng thu hoặc đã thu xong."""
        def _beep():
            try:
                import winsound
                if kind == "start":
                    winsound.Beep(880, 60)
                    winsound.Beep(1175, 75)
                elif kind == "done":
                    winsound.Beep(1046, 65)
            except Exception:
                pass
        if blocking:
            _beep()
        else:
            threading.Thread(target=_beep, daemon=True).start()

    def start_wake_word_loop(self):
        """Khởi chạy luồng nền lắng nghe từ khóa đánh thức rảnh tay ('Hey Jarvis' / 'Jarvis')."""
        if not self.wake_enabled:
            return
        if self._wake_thread and self._wake_thread.is_alive():
            return
        self._wake_stop_event.clear()
        self._wake_thread = threading.Thread(
            target=self._wake_word_worker,
            daemon=True,
            name="jarvis-web-wakeword"
        )
        self._wake_thread.start()

    def stop_wake_word_loop(self):
        """Tạm dừng luồng lắng nghe từ khóa đánh thức để nhường Micro cho lượt thu lệnh."""
        self._wake_stop_event.set()
        if hasattr(self, "_wake_cycle_abort"):
            self._wake_cycle_abort.set()

    def toggle_wake_word(self, enabled: bool = None) -> dict:
        """Bật/tắt chế độ gọi rảnh tay 'Hey Jarvis'."""
        if enabled is None:
            self.wake_enabled = not self.wake_enabled
        else:
            self.wake_enabled = bool(enabled)
        try:
            self._save_config_key("voice", "wake_enabled", self.wake_enabled)
        except Exception:
            pass
        if self.wake_enabled and self._window:
            self.start_wake_word_loop()
        else:
            self.stop_wake_word_loop()
        return {"success": True, "wake_enabled": self.wake_enabled}

    def _wake_word_worker(self):
        """Vòng lặp lắng nghe 'Hey Jarvis' qua wake_listener.ps1 và tự kích hoạt thu âm."""
        from voice.wake_word import listen_for_wake
        self._wake_cycle_abort = threading.Event()
        while not self._wake_stop_event.is_set() and self.wake_enabled:
            if self.is_listening:
                time.sleep(0.25)
                continue
            try:
                self._wake_cycle_abort.clear()
                woke = {"triggered": False}

                def _on_wake_event(evt):
                    if self._wake_stop_event.is_set() or not self.wake_enabled:
                        return
                    if evt.get("kind") == "wake":
                        woke["triggered"] = True
                        self._wake_cycle_abort.set()

                # Giữ luồng nghe liên tục 60s (không bị điểm mù khởi động lại mỗi 4s) và nhả mic tức thì khi có tín hiệu
                detected = listen_for_wake(
                    _on_wake_event,
                    timeout=60,
                    confidence_threshold=0.35,
                    stop_event=self._wake_cycle_abort
                )
                if (detected or woke["triggered"]) and not self._wake_stop_event.is_set() and not self.is_listening:
                    logger.info("Wake word 'Hey Jarvis' detected! Activating voice command recording...")
                    self.is_listening = True
                    self._update_voice_ui("Listening", "🎙️ Đang nghe lệnh của bạn...", "var(--accent)")
                    self._voice_record_and_execute()
            except Exception as exc:
                logger.debug("Wake listener cycle info: %s", exc)
                time.sleep(0.8)

    def _voice_record_and_execute(self):
        """Thu âm giọng nói bằng micro với VAD, nhận diện bằng Whisper và gửi AI trả lời."""
        try:
            from voice.microphone import record_audio
            from voice.speech_to_text import transcribe_audio

            # 0. Ngắt TTS đang đọc (Voice Barge-in) và phát tiếng bíp báo hiệu sẵn sàng nghe (đồng bộ trước khi mở mic)
            try:
                from voice.edge_tts_client import EdgeTTSClient
                if EdgeTTSClient._instance and EdgeTTSClient._instance.is_speaking:
                    EdgeTTSClient._instance.stop()
            except Exception:
                pass

            self._play_audio_cue("start", blocking=True)

            temp_dir = TEMP_DIR
            temp_dir.mkdir(parents=True, exist_ok=True)
            wav_file = temp_dir / "web_voice_input.wav"

            # 1. Thu âm với True Adaptive VAD (tương thích cả mic âm lượng nhỏ lẫn môi trường ồn)
            rec = record_audio(
                duration=10,
                output_path=wav_file,
                vad_enabled=True,
                silence_limit=0.95,
                speech_threshold=0.003,
                initial_wait_limit=6.0
            )
            if not self.is_listening:
                return

            if not rec.get("success"):
                self._update_voice_ui("Idle", "Lỗi thu âm", "#ef4444")
                self.is_listening = False
                return

            if not rec.get("has_speech", True):
                self._update_voice_ui("Idle", "Không nghe thấy giọng nói", "var(--text-main)")
                self.is_listening = False
                return

            self._play_audio_cue("done")

            # 2. Chuyển thành văn bản (Whisper đã được nạp sẵn trong RAM)
            self._update_voice_ui("Transcribing", "Đang nhận diện giọng nói...", "#f59e0b")
            stt = transcribe_audio(wav_file)
            if not self.is_listening:
                return

            text = stt.get("text", "").strip() if stt.get("success") else ""
            if not text:
                self._update_voice_ui("Idle", "Không nhận diện được câu nói", "var(--text-main)")
                self.is_listening = False
                return

            # Hiển thị câu nói của bạn lên giao diện (dùng json.dumps an toàn tuyệt đối)
            if self._window:
                try:
                    safe_user = json.dumps(text, ensure_ascii=False)
                    self._window.evaluate_js(f"window.appendSingleMessage('Bạn', {safe_user})")
                except Exception:
                    pass

            # 3. Gửi AI xử lý (Thinking)
            self._update_voice_ui("Thinking", "Jarvis đang suy nghĩ...", "#6366f1")
            reply = self.send_message(text)

            # Hiển thị câu trả lời của Jarvis lên giao diện
            if self._window:
                try:
                    safe_reply = json.dumps(reply, ensure_ascii=False)
                    self._window.evaluate_js(f"window.appendSingleMessage('Jarvis', {safe_reply})")
                except Exception:
                    pass

        except Exception as exc:
            logger.error("Lỗi trong _voice_record_and_execute: %s", exc)
        finally:
            self.is_listening = False
            status_label = "Sẵn sàng (Gọi 'Hey Jarvis')" if self.wake_enabled else "Sẵn sàng"
            self._update_voice_ui("Idle", status_label, "var(--text-main)")

    def toggle_tts(self) -> dict:
        """Bật/tắt đọc phản hồi bằng giọng nói."""
        self.tts_enabled = not self.tts_enabled
        try:
            self._save_config_key("voice", "tts_enabled", self.tts_enabled)
        except Exception:
            pass
        return {"tts_enabled": self.tts_enabled}

    def get_system_stats(self) -> dict:
        """Lấy các thông số hệ thống thời gian thực (CPU, RAM, Thời tiết Q12, Nhắc việc, Lời chào)."""
        try:
            cpu = psutil.cpu_percent(interval=None)
            mem = psutil.virtual_memory()
            avail_gb = round(mem.available / (1024 ** 3), 1)
            cpu_ram_str = f"{cpu}% • Khả dụng {avail_gb}GB"

            # Lấy số lượng nhắc việc
            rems = list_reminders().get("reminders", [])
            rem_count = len(rems)

            # Lời chào theo buổi trong ngày
            hour = time.localtime().tm_hour
            if 5 <= hour < 11:
                greeting = "👋 Chào buổi sáng, chủ nhân!"
                period = "Buổi sáng"
            elif 11 <= hour < 13:
                greeting = "☀️ Chào buổi trưa, chủ nhân!"
                period = "Buổi trưa"
            elif 13 <= hour < 18:
                greeting = "🌤️ Chào buổi chiều, chủ nhân!"
                period = "Buổi chiều"
            elif 18 <= hour < 23:
                greeting = "🌙 Chào buổi tối, chủ nhân!"
                period = "Buổi tối"
            else:
                greeting = "✨ Đêm muộn rồi, nghỉ ngơi thôi chủ nhân!"
                period = "Đêm khuya"

            # Lấy thời tiết Đông Hưng Thuận, Q12, TP.HCM (cache 10 phút)
            now = time.time()
            if not self._cached_weather or (now - self._weather_time > 600):
                w = get_live_weather("Đông Hưng Thuận")
                if w.get("success"):
                    self._cached_weather = {
                        "temp": w.get("temperature", 32),
                        "desc": w.get("description", "Nắng ấm"),
                        "city": w.get("city", "Đông Hưng Thuận, Q12, TP.HCM"),
                        "humidity": w.get("humidity", 65),
                        "uv_index": w.get("uv_index", 0.0),
                        "uv_level": w.get("uv_level", "Thấp"),
                        "feels_like": w.get("feels_like", 32),
                    }
                    self._weather_time = now

            return {
                "success": True,
                "greeting": greeting,
                "period": period,
                "cpu_ram": cpu_ram_str,
                "brightness": self._current_brightness,
                "reminders_count": rem_count,
                "weather_summary": self._cached_weather or {
                    "temp": 32, "desc": "Nắng đẹp",
                    "city": "Đông Hưng Thuận, Q12, TP.HCM",
                    "humidity": 60, "uv_index": 5.0, "uv_level": "Trung bình"
                },
                "ai_online": True,
                "tts_enabled": self.tts_enabled,
                "voice_name": self.voice_name
            }
        except Exception as exc:
            return {"success": False, "error": str(exc)}

    def set_brightness(self, level: int) -> dict:
        """Điều chỉnh độ sáng màn hình (0 - 100%)."""
        res = set_brightness(level)
        if res.get("success"):
            self._current_brightness = res.get("level", level)
        return res

    def media_control(self, action: str) -> dict:
        """Điều khiển đa phương tiện (play_pause, next, prev, stop)."""
        return media_control(action)

    def play_youtube_video(self, query: str) -> dict:
        """Mở Google Chrome, tìm bài hát/video trên YouTube và phát trực tiếp video đầu tiên."""
        try:
            from tools.media_tools import play_youtube_video
            res = play_youtube_video(query)
            if res.get("success") and res.get("message"):
                try:
                    add_chat_message("Jarvis", res["message"], tool_used="play_youtube_video")
                except Exception:
                    pass
            return res
        except Exception as exc:
            logger.error("Lỗi play_youtube_video: %s", exc)
            return {"success": False, "error": str(exc)}

    def minimize_desktop(self) -> dict:
        """Thu nhỏ tất cả cửa sổ để ra Desktop."""
        return minimize_all_windows()

    def clean_clipboard(self) -> dict:
        """Dọn dẹp văn bản rác trong Clipboard."""
        return smart_clipboard("clean")

    def organize_downloads(self) -> dict:
        """Tự động phân loại dọn dẹp thư mục Downloads."""
        return organize_folder("Downloads")

    def get_live_weather(self, city: str = "Hà Nội") -> dict:
        """Tra cứu thời tiết thời gian thực."""
        return get_live_weather(city)

    def get_reminders(self) -> dict:
        """Liệt kê danh sách nhắc việc."""
        return list_reminders()

    def set_reminder(self, message: str, time_str: str) -> dict:
        """Đặt lịch nhắc việc mới."""
        return set_reminder(message, time_str)

    def get_settings(self) -> dict:
        """Lấy toàn bộ cấu hình hệ thống, danh sách giọng đọc, chủ đề và cấu hình Google Gemini AI."""
        try:
            settings = load_settings()
            voices_resp = available_voices()
            voices = voices_resp.get("voices", [])
            ui_cfg = settings.get("ui", {})
            llm_cfg = settings.get("llm", {})
            return {
                "success": True,
                "tts_enabled": self.tts_enabled,
                "wake_enabled": self.wake_enabled,
                "voice_name": self.voice_name,
                "theme": ui_cfg.get("theme", "sakura"),
                "available_voices": voices,
                "themes_list": [
                    {"key": k, "name": v} for k, v in THEME_DISPLAY_NAMES.items()
                ],
                "gemini_model": llm_cfg.get("gemini_model", "gemini-3.1-flash-lite-preview"),
                "routing_mode": llm_cfg.get("routing_mode", "auto"),
                "api_key_masked": get_masked_api_key(settings),
                "has_api_key": bool(get_gemini_api_key(settings)),
                "available_models": GEMINI_MODEL_CATALOG,
            }
        except Exception as exc:
            return {"success": False, "error": str(exc)}

    def save_settings(self, new_settings: dict) -> dict:
        """Lưu toàn bộ cài đặt từ giao diện vào settings.json và config/.env."""
        try:
            if "tts_enabled" in new_settings:
                self.tts_enabled = bool(new_settings["tts_enabled"])
                self._save_config_key("voice", "tts_enabled", self.tts_enabled)

            if "wake_enabled" in new_settings:
                self.toggle_wake_word(bool(new_settings["wake_enabled"]))

            if "voice_name" in new_settings:
                self.voice_name = str(new_settings["voice_name"])
                self._save_config_key("voice", "voice_name", self.voice_name)

            if "theme" in new_settings:
                theme_key = str(new_settings["theme"])
                self._save_config_key("ui", "theme", theme_key)

            if "gemini_model" in new_settings and new_settings["gemini_model"]:
                self._save_config_key("llm", "gemini_model", str(new_settings["gemini_model"]).strip())
                reset_llm_clients()

            if "routing_mode" in new_settings and new_settings["routing_mode"] in ("auto", "manual"):
                self._save_config_key("llm", "routing_mode", str(new_settings["routing_mode"]).strip())

            raw_key = str(new_settings.get("gemini_api_key") or "").strip()
            if raw_key and "•" not in raw_key:
                save_gemini_api_key(raw_key)

            return {"success": True, "message": "Đã lưu cấu hình thành công!"}
        except Exception as exc:
            return {"success": False, "error": str(exc)}

    def verify_google_account(self, api_key: str = "") -> dict:
        """Xác thực khóa tài khoản Google AI và kiểm tra các model Gemini đã mở khóa."""
        return verify_gemini_connection(api_key)

    def open_google_ai_studio(self) -> dict:
        """Mở trang quản lý khóa tài khoản Google AI Studio trên trình duyệt mặc định."""
        import webbrowser
        url = "https://aistudio.google.com/apikey"
        try:
            webbrowser.open(url)
            return {"success": True, "url": url, "message": "Đã mở trang đăng nhập Google AI Studio trên trình duyệt."}
        except Exception as exc:
            return {"success": False, "error": str(exc)}

    def test_voice(self, voice_name: str) -> dict:
        """Phát âm thanh thử nghiệm với giọng đọc đã chọn."""
        try:
            sample_text = "Xin chào, tôi là Jarvis. Đây là giọng đọc thử nghiệm của tôi."
            threading.Thread(
                target=speak,
                args=(sample_text,),
                kwargs={"voice_name": voice_name},
                daemon=True
            ).start()
            return {"success": True, "message": f"Đang thử giọng: {voice_name}"}
        except Exception as exc:
            return {"success": False, "error": str(exc)}

    def save_theme(self, theme_key: str) -> bool:
        """Lưu chủ đề đã chọn vào settings.json vĩnh viễn và đồng bộ vào index.html."""
        try:
            self._save_config_key("ui", "theme", theme_key)
            self._sync_theme_to_html(theme_key)
            logger.info("Saved UI theme: %s", theme_key)
            return True
        except Exception as exc:
            logger.error("Failed to save theme: %s", exc)
            return False

    def _sync_theme_to_html(self, theme_key: str):
        """Cập nhật thuộc tính data-theme và nhãn currentThemeName trong index.html."""
        try:
            display_name = THEME_DISPLAY_NAMES.get(theme_key, "🌸 Sakura (Hồng Đào)")
            html_file = INTERNAL_DIR / "ui" / "web" / "index.html"
            if html_file.exists():
                text = html_file.read_text(encoding="utf-8")
                # Cập nhật data-theme
                if 'data-theme="' in text:
                    text = re.sub(r'data-theme="[^"]*"', f'data-theme="{theme_key}"', text, count=1)
                else:
                    text = text.replace('<html lang="vi">', f'<html lang="vi" data-theme="{theme_key}">')
                # Cập nhật text hiển thị trên nút dropdown Header
                text = re.sub(r'<span id="currentThemeName">[^<]*</span>', f'<span id="currentThemeName">{display_name}</span>', text, count=1)
                html_file.write_text(text, encoding="utf-8")
        except Exception as exc:
            logger.warning("Không thể đồng bộ theme vào index.html: %s", exc)

    def get_saved_theme(self) -> dict:
        """Đọc chủ đề đã lưu trong settings.json."""
        try:
            settings = load_settings()
            key = settings.get("ui", {}).get("theme", "sakura")
            return {
                "key": key,
                "name": THEME_DISPLAY_NAMES.get(key, "🌸 Sakura (Hồng Đào)")
            }
        except Exception:
            return {"key": "sakura", "name": "🌸 Sakura (Hồng Đào)"}

    def _save_config_key(self, section: str, key: str, value):
        """Hàm phụ trợ lưu giá trị cấu hình đồng bộ cả workspace và app data."""
        local_app_data = Path(os.environ.get("LOCALAPPDATA") or (Path.home() / "AppData" / "Local"))
        installed_settings = local_app_data / "Programs" / "Jarvis" / "config" / "settings.json"
        targets = [Path(SETTINGS_PATH)]
        if installed_settings.resolve() != Path(SETTINGS_PATH).resolve():
            targets.append(installed_settings)
        for p in targets:
            if p.exists() or p.parent.exists():
                p.parent.mkdir(parents=True, exist_ok=True)
                data = {}
                if p.exists():
                    try:
                        with open(p, "r", encoding="utf-8") as f:
                            data = json.load(f)
                    except Exception:
                        data = {}
                if section not in data:
                    data[section] = {}
                data[section][key] = value
                with open(p, "w", encoding="utf-8") as f:
                    json.dump(data, f, indent=4, ensure_ascii=False)


class JarvisWebApp:
    """Trình quản lý cửa sổ Modern Web UI cho Jarvis."""

    def __init__(self, *, hidden: bool = False):
        self.hidden = hidden
        self.api = JarvisWebAPI()
        self.window = None
        self.browser_service = None
        self.proactive_daemon = None

        self.cache_dir = ROOT_DIR / "cache" / "webview"
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        os.environ["WEBVIEW2_USER_DATA_FOLDER"] = str(self.cache_dir.resolve())

        self.html_path = (INTERNAL_DIR / "ui" / "web" / "index.html").resolve()

    def _on_proactive_notification(self, message: str):
        """Đẩy thông báo chủ động của Quản gia lên khung chat WebView."""
        if not message:
            return
        try:
            add_chat_message("Jarvis", message, tool_used="proactive_daemon")
        except Exception:
            pass
        if self.window:
            try:
                safe_msg = json.dumps(str(message), ensure_ascii=False)
                self.window.evaluate_js(f"window.appendSingleMessage && window.appendSingleMessage('Jarvis', {safe_msg})")
            except Exception:
                pass

    def run(self):
        """Khởi chạy giao diện Edge WebView2 cùng các dịch vụ nền (BrowserService & ProactiveDaemon)."""
        try:
            from desktop import ensure_background_services
            ensure_background_services()
        except Exception as exc:
            logger.warning("Không thể kích hoạt dịch vụ phím tắt F9/F10: %s", exc)

        saved_theme = self.api.get_saved_theme().get("key", "sakura")
        self.api._sync_theme_to_html(saved_theme)
        url = str(self.html_path.resolve())
        logger.info("Khởi động Jarvis Modern Web Dashboard: %s (theme=%s)", url, saved_theme)

        try:
            from ui.browser_session import BrowserService
            self.browser_service = BrowserService()
            self.browser_service.start()
        except Exception as exc:
            logger.warning("Không thể khởi chạy BrowserService: %s", exc)

        try:
            self.proactive_daemon = ProactiveButlerDaemon(
                notify_callback=self._on_proactive_notification,
                interval_seconds=60
            )
            self.proactive_daemon.start()
        except Exception as exc:
            logger.warning("Không thể khởi chạy ProactiveButlerDaemon: %s", exc)

        try:
            from voice.speech_to_text import warmup_whisper_async
            warmup_whisper_async()
        except Exception as exc:
            logger.debug("Không thể nạp sẵn Whisper: %s", exc)

        def _warmup_app_catalog():
            try:
                from tools.app_tools import load_or_scan_app_catalog
                load_or_scan_app_catalog(force_refresh=False)
            except Exception:
                pass

        threading.Thread(target=_warmup_app_catalog, daemon=True, name="jarvis-app-catalog-init").start()

        self.window = webview.create_window(
            title="Jarvis - Quản gia thông minh",
            url=url,
            width=1180,
            height=780,
            min_size=(920, 620),
            js_api=self.api,
            text_select=True
        )
        self.api.set_window(self.window)
        self.api.start_wake_word_loop()

        try:
            webview.start(
                storage_path=str(self.cache_dir.resolve()),
                debug=False
            )
        finally:
            self.api.stop_wake_word_loop()
            if self.proactive_daemon:
                self.proactive_daemon.stop()
            if self.browser_service:
                self.browser_service.stop()


if __name__ == "__main__":
    app = JarvisWebApp()
    app.run()
