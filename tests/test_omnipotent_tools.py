"""
Unit tests for Jarvis Omnipotent Butler Tools:
- media_tools (media_control, set_brightness)
- window_tools (list_open_windows, focus_window, minimize_all_windows, close_application)
- file_tools (find_files_everywhere, open_in_explorer)
- reminder_tools (set_reminder, list_reminders, cancel_reminder)
- clipboard_tools (smart_clipboard)
- weather_tools (get_live_weather)
- organization_tools (organize_folder, batch_rename_files, archive_files)
"""
import io
import json
import os
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import MagicMock, patch

from tools.media_tools import media_control, set_brightness
from tools.window_tools import (
    list_open_windows,
    focus_window,
    minimize_all_windows,
    close_application,
)
from tools.file_tools import (
    find_files_everywhere,
    open_in_explorer,
    get_recent_downloads,
    resolve_file_fast_query,
)
from tools.reminder_tools import (
    set_reminder,
    list_reminders,
    cancel_reminder,
    cancel_all_reminders,
    resolve_reminder_fast_query,
    parse_vietnamese_datetime,
)
from tools.clipboard_tools import smart_clipboard
from tools.weather_tools import get_live_weather
from tools.organization_tools import organize_folder, batch_rename_files, archive_files


class TestMediaTools(unittest.TestCase):
    @patch("ctypes.windll.user32.keybd_event")
    def test_media_control_valid(self, mock_keybd):
        for act in ["play_pause", "play", "pause", "next", "prev", "previous", "stop"]:
            res = media_control(act)
            self.assertTrue(res["success"], f"Failed for action {act}")
            self.assertIn("message", res)

    def test_media_control_invalid(self):
        res = media_control("dance")
        self.assertFalse(res["success"])
        self.assertIn("error", res)

    @patch("subprocess.run")
    def test_set_brightness_success(self, mock_run):
        mock_run.return_value = MagicMock(returncode=0, stdout="", stderr="")
        res = set_brightness(75)
        self.assertTrue(res["success"])
        self.assertEqual(res["level"], 75)
        self.assertIn("75%", res["message"])

    @patch("subprocess.run")
    def test_set_brightness_clamp(self, mock_run):
        mock_run.return_value = MagicMock(returncode=0, stdout="", stderr="")
        res = set_brightness(150)
        self.assertTrue(res["success"])
        self.assertEqual(res["level"], 100)

        res2 = set_brightness(-20)
        self.assertTrue(res2["success"])
        self.assertEqual(res2["level"], 0)

    def test_youtube_auto_play_and_multi_step_song_extraction(self):
        from tools.media_tools import (
            _extract_youtube_song_query,
            play_youtube_video,
            open_web_destination,
            resolve_media_fast_query,
        )

        # 1. Kiểm tra trích xuất tên bài hát từ cả câu lệnh ngắn lẫn câu lệnh chuỗi dài của người dùng
        q1, b1 = _extract_youtube_song_query("bật bài hát nắng ấm xa dần")
        self.assertEqual(q1, "nắng ấm xa dần")
        self.assertEqual(b1, "chrome")

        q2, b2 = _extract_youtube_song_query(
            "mở gg chrome truy cập vào youtube tìm kiếm bài nắng ấm xa dần và mở bài ấy lên"
        )
        self.assertEqual(q2, "nắng ấm xa dần")
        self.assertEqual(b2, "chrome")

        # 2. Kiểm tra play_youtube_video mở trực tiếp URL watch?v=VIDEO_ID trên Google Chrome
        fake_yt_html = (
            '{"videoRenderer":{"videoId":"dQw4w9WgXcQ",'
            '"title":{"runs":[{"text":"Nắng Ấm Xa Dần | Sơn Tùng M-TP"}]}}}'
        )
        mock_resp = MagicMock(status_code=200, text=fake_yt_html)
        with patch("tools.media_tools.httpx.Client") as mock_client_cls, \
             patch("tools.media_tools._open_url_in_browser", return_value="Google Chrome") as mock_open_browser:
            mock_client_cls.return_value.__enter__.return_value.get.return_value = mock_resp
            res = play_youtube_video("nắng ấm xa dần")
            self.assertTrue(res["success"])
            self.assertTrue(res["auto_played"])
            self.assertEqual(res["video_id"], "dQw4w9WgXcQ")
            self.assertEqual(res["url"], "https://www.youtube.com/watch?v=dQw4w9WgXcQ")
            mock_open_browser.assert_called_once_with("https://www.youtube.com/watch?v=dQw4w9WgXcQ", browser="chrome")

            # Kiểm tra Fast-Path resolve_media_fast_query
            fast_msg = resolve_media_fast_query(
                "mở gg chrome truy cập vào youtube tìm kiếm bài nắng ấm xa dần và mở bài ấy lên"
            )
            self.assertIsNotNone(fast_msg)
            self.assertIn("https://www.youtube.com/watch?v=dQw4w9WgXcQ", fast_msg)

        # 3. Kiểm tra open_web_destination cho Shopee / Google Maps
        with patch("tools.media_tools._open_url_in_browser", return_value="Google Chrome") as mock_open_web:
            res_web = open_web_destination("bàn phím cơ", platform="shopee")
            self.assertTrue(res_web["success"])
            self.assertIn("shopee.vn/search", res_web["url"])
            mock_open_web.assert_called_once()


class TestWindowTools(unittest.TestCase):
    def test_list_open_windows(self):
        res = list_open_windows()
        self.assertTrue(res["success"])
        self.assertIn("count", res)
        self.assertIsInstance(res["windows"], list)

    def test_focus_window_empty(self):
        res = focus_window("")
        self.assertFalse(res["success"])
        self.assertIn("error", res)

    def test_focus_window_nonexistent(self):
        res = focus_window("definitely_nonexistent_window_123456789")
        self.assertFalse(res["success"])
        self.assertIn("error", res)

    @patch("ctypes.windll.user32.keybd_event")
    def test_minimize_all_windows(self, mock_keybd):
        res = minimize_all_windows()
        self.assertTrue(res["success"])

    def test_close_application_empty(self):
        res = close_application("")
        self.assertFalse(res["success"])

    def test_close_application_not_running(self):
        res = close_application("impossible_app_process_xyz_999")
        self.assertFalse(res["success"])


class TestFileTools(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_find_files_everywhere(self):
        # Create test files
        f1 = Path(self.temp_dir) / "test_report_2026.docx"
        f1.write_text("dummy content", encoding="utf-8")
        f2 = Path(self.temp_dir) / "subfolder"
        f2.mkdir()
        f3 = f2 / "my_test_report.pdf"
        f3.write_text("pdf dummy", encoding="utf-8")

        res = find_files_everywhere("test_report", root_drive=self.temp_dir, max_results=10)
        self.assertTrue(res["success"])
        self.assertEqual(res["count"], 2)
        names = [r["name"] for r in res["results"]]
        self.assertIn("test_report_2026.docx", names)
        self.assertIn("my_test_report.pdf", names)

    def test_open_in_explorer_nonexistent(self):
        res = open_in_explorer("C:\\nonexistent_dir_or_file_9999")
        self.assertFalse(res["success"])

    @patch("subprocess.Popen")
    def test_open_in_explorer_file(self, mock_popen):
        f = Path(self.temp_dir) / "sample.txt"
        f.write_text("sample", encoding="utf-8")
        res = open_in_explorer(str(f))
        self.assertTrue(res["success"])
        mock_popen.assert_called_once()

    def test_get_recent_downloads(self):
        # Dùng thư mục Downloads tạm để test không phụ thuộc dữ liệu máy chạy CI
        mock_downloads = Path(self.temp_dir) / "Downloads"
        mock_downloads.mkdir(exist_ok=True)
        (mock_downloads / "recent_sample.pdf").write_text("sample download", encoding="utf-8")

        with patch("tools.file_tools.Path.home", return_value=Path(self.temp_dir)):
            res = get_recent_downloads(count=3)
            self.assertTrue(res["success"])
            self.assertIn("files", res)
            self.assertIn("message", res)

            # Kiểm tra lọc file tải về theo ngày cụ thể (ví dụ 20/10)
            from datetime import datetime
            f_oct20 = Path(self.temp_dir) / "tai_lieu_20_10.pdf"
            f_oct20.write_text("oct 20 data", encoding="utf-8")
            oct20_ts = datetime(2026, 10, 20, 14, 30, 0).timestamp()
            os.utime(f_oct20, (oct20_ts, oct20_ts))

            res_date = get_recent_downloads(count=10, date_query="20/10/2026", downloads_dir=self.temp_dir)
            self.assertTrue(res_date["success"])
            self.assertEqual(res_date["count"], 1)
            self.assertEqual(res_date["files"][0]["name"], "tai_lieu_20_10.pdf")
            self.assertIn("20/10/2026", res_date["message"])

            # Fast query check
            fast_msg = resolve_file_fast_query("file gần nhất được tải xuống")
            self.assertIsNotNone(fast_msg)
            self.assertIn("Tệp gần nhất", fast_msg)


class TestReminderTools(unittest.TestCase):
    def setUp(self):
        cancel_all_reminders()

    def tearDown(self):
        cancel_all_reminders()

    def test_set_and_cancel_reminder_minutes(self):
        res = set_reminder("Uống nước lọc", "30 phút")
        self.assertTrue(res["success"])
        self.assertIn("reminder_id", res)
        rem_id = res["reminder_id"]

        # Check list
        listing = list_reminders()
        self.assertTrue(listing["success"])
        ids = [r["id"] for r in listing["reminders"]]
        self.assertIn(rem_id, ids)

        # Cancel
        cres = cancel_reminder(rem_id)
        self.assertTrue(cres["success"])

        # Cancel again should fail
        cres2 = cancel_reminder(rem_id)
        self.assertFalse(cres2["success"])

    def test_set_reminder_fixed_time(self):
        res = set_reminder("Họp nhóm", "23:55")
        self.assertTrue(res["success"])
        rem_id = res["reminder_id"]
        cancel_reminder(rem_id)

    def test_set_reminder_vietnamese_tomorrow(self):
        res = set_reminder("Đi cafe", "8h ngày mai")
        self.assertTrue(res["success"])
        self.assertIn("08:00:00", res["time"])

        # Smart cancel without id
        cres = cancel_reminder()
        self.assertTrue(cres["success"])
        self.assertIn("Đã hủy thành công", cres["message"])

    def test_resolve_reminder_fast_query(self):
        set_reminder("Tập gym", "18h ngày mai")
        msg = resolve_reminder_fast_query("xóa lịch đó đi\\")
        self.assertIsNotNone(msg)
        self.assertIn("Đã hủy thành công", msg)
        self.assertIn("Tập gym", msg)

    def test_set_reminder_invalid(self):
        res = set_reminder("", "10")
        self.assertFalse(res["success"])
        res2 = set_reminder("Học bài", "invalid time format")
        self.assertFalse(res2["success"])


class TestClipboardTools(unittest.TestCase):
    def test_smart_clipboard_clean(self):
        raw = "   Dòng 1     nhiều khoảng trắng   \n\n\n   Dòng 2   "
        res = smart_clipboard("clean", text_to_set=raw)
        self.assertTrue(res["success"])
        self.assertEqual(res["result"], "Dòng 1 nhiều khoảng trắng\n\nDòng 2")

    def test_smart_clipboard_extract_contacts(self):
        text = "Liên hệ qua email contact@jarvis.ai hoặc support.team@gmail.com, sđt 0987654321 hoặc +84912345678."
        res = smart_clipboard("extract_contacts", text_to_set=text)
        self.assertTrue(res["success"])
        emails = res["result"]["emails"]
        phones = res["result"]["phones"]
        self.assertIn("contact@jarvis.ai", emails)
        self.assertIn("support.team@gmail.com", emails)
        self.assertIn("0987654321", phones)
        self.assertIn("+84912345678", phones)

    def test_smart_clipboard_extract_links(self):
        text = "Xem tài liệu tại https://github.com/google và http://open-meteo.com/v1"
        res = smart_clipboard("extract_links", text_to_set=text)
        self.assertTrue(res["success"])
        urls = res["result"]
        self.assertIn("https://github.com/google", urls)
        self.assertIn("http://open-meteo.com/v1", urls)

    def test_smart_clipboard_to_markdown_table(self):
        csv_data = "Tên, Tuổi, Thành phố\nAn, 25, Hà Nội\nBình, 30, Sài Gòn"
        res = smart_clipboard("to_markdown_table", text_to_set=csv_data)
        self.assertTrue(res["success"])
        table = res["result"]
        self.assertIn("| Tên | Tuổi | Thành phố |", table)
        self.assertIn("| --- | --- | --- |", table)
        self.assertIn("| An | 25 | Hà Nội |", table)

    def test_smart_clipboard_set_and_read(self):
        test_val = "Jarvis Butler Clipboard Test 123"
        res_set = smart_clipboard("set", text_to_set=test_val)
        self.assertTrue(res_set["success"])
        res_read = smart_clipboard("read")
        self.assertTrue(res_read["success"])
        self.assertEqual(res_read["clipboard_text"], test_val)


class TestWeatherTools(unittest.TestCase):
    @patch("urllib.request.urlopen")
    def test_get_live_weather_mocked(self, mock_urlopen):
        fake_api_response = {
            "current": {
                "temperature_2m": 28.5,
                "relative_humidity_2m": 75,
                "apparent_temperature": 31.2,
                "weather_code": 1,
                "wind_speed_10m": 12.0
            },
            "daily": {
                "temperature_2m_max": [32.0],
                "temperature_2m_min": [24.0]
            }
        }
        mock_resp = MagicMock()
        mock_resp.read.return_value = json.dumps(fake_api_response).encode("utf-8")
        mock_urlopen.return_value.__enter__.return_value = mock_resp

        res = get_live_weather("Hà Nội")
        self.assertTrue(res["success"])
        self.assertEqual(res["temperature"], 28.5)
        self.assertEqual(res["description"], "Chủ yếu có nắng, ít mây")
        self.assertIn("28.5°C", res["summary"])


class TestOrganizationTools(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_organize_folder(self):
        # Create test files of various types
        p_doc = Path(self.temp_dir) / "contract.docx"
        p_doc.write_text("contract", encoding="utf-8")
        p_img = Path(self.temp_dir) / "photo.png"
        p_img.write_text("photo", encoding="utf-8")
        p_code = Path(self.temp_dir) / "script.py"
        p_code.write_text("print('hi')", encoding="utf-8")

        res = organize_folder(self.temp_dir)
        self.assertTrue(res["success"])
        self.assertEqual(res["total_moved"], 3)

        # Check subdirectories
        self.assertTrue((Path(self.temp_dir) / "Tài liệu" / "contract.docx").exists())
        self.assertTrue((Path(self.temp_dir) / "Hình ảnh" / "photo.png").exists())
        self.assertTrue((Path(self.temp_dir) / "Mã nguồn" / "script.py").exists())

    def test_batch_rename_files(self):
        for i in range(3):
            f = Path(self.temp_dir) / f"old_file_{i}.txt"
            f.write_text(f"content {i}", encoding="utf-8")

        res = batch_rename_files(self.temp_dir, prefix="doc_renamed", add_date=False)
        self.assertTrue(res["success"])
        self.assertEqual(res["count"], 3)

        files = list(Path(self.temp_dir).glob("doc_renamed_*.txt"))
        self.assertEqual(len(files), 3)

    def test_archive_files_zip_and_unzip(self):
        # Create a file
        f = Path(self.temp_dir) / "data.txt"
        f.write_text("important data", encoding="utf-8")

        zip_out = Path(self.temp_dir) / "archive.zip"
        res_zip = archive_files("zip", path=str(f), output_path=str(zip_out))
        self.assertTrue(res_zip["success"])
        self.assertTrue(zip_out.exists())

        # Unzip to extract folder
        extract_dir = Path(self.temp_dir) / "extracted"
        res_unzip = archive_files("unzip", path=str(zip_out), output_path=str(extract_dir))
        self.assertTrue(res_unzip["success"])
        self.assertTrue((extract_dir / "data.txt").exists())


class TestThreePhaseOmnipotentUpgrades(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()
        self.db_patch = patch("memory.database.DATABASE_PATH", Path(self.temp_dir) / "test_omnipotent.db")
        self.db_patch.start()
        from memory.database import initialize_database
        initialize_database()
        cancel_all_reminders()

    def tearDown(self):
        cancel_all_reminders()
        self.db_patch.stop()
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_persistent_reminders_restore_from_sqlite(self):
        from tools.reminder_tools import _REMINDERS, restore_pending_reminders
        res = set_reminder("Họp chiến lược AI", "9h ngày mai")
        self.assertTrue(res["success"])
        rid = res["reminder_id"]

        # Giả lập tắt app (xóa bộ nhớ RAM) rồi khôi phục từ SQLite
        for r in _REMINDERS.values():
            if r.get("timer"):
                r["timer"].cancel()
        _REMINDERS.clear()
        self.assertEqual(len(_REMINDERS), 0)

        restored = restore_pending_reminders()
        self.assertTrue(restored["success"])
        self.assertGreaterEqual(restored["restored_count"], 1)
        self.assertIn(rid, _REMINDERS)

    def test_multi_step_react_loop_and_loop_guard(self):
        from brain.agent import run_agent

        step1_json = json.dumps({
            "type": "tool_call",
            "tool": "get_cpu_usage",
            "arguments": {},
            "continue": True
        })
        step2_json = json.dumps({
            "type": "tool_call",
            "tool": "get_ram_usage",
            "arguments": {},
            "continue": False
        })

        progress_steps = []
        with patch("brain.agent.ask_llm", side_effect=[step1_json, step2_json]):
            res = run_agent("Kiểm tra CPU rồi kiểm tra RAM", progress_callback=progress_steps.append)
            self.assertTrue(res["success"])
            self.assertIn("steps", res)
            self.assertEqual(len(res["steps"]), 2)
            self.assertEqual(len(progress_steps), 2)

        # Kiểm tra Loop Guard chặn gọi trùng 1 tool + args liên tiếp
        with patch("brain.agent.ask_llm", return_value=step1_json):
            res_guard = run_agent("Kiểm tra CPU")
            self.assertTrue(res_guard["success"])
            self.assertNotIn("steps", res_guard)

    def test_hybrid_semantic_memory_and_auto_fact_extractor(self):
        from memory.memory_service import save_memory, search_memories, auto_extract_memory_facts

        save_memory("buoi_sang_yeu_thich", "uống cà phê sữa đá", category="preference")
        # Tìm bằng từ khóa khái niệm khác ('đồ uống') nhờ Hybrid Concept Vector
        sem_res = search_memories("đồ uống")
        self.assertTrue(sem_res["success"])
        found_keys = [m["key"] for m in sem_res["memories"]]
        self.assertIn("buoi_sang_yeu_thich", found_keys)

        # Kiểm tra Auto Fact-Extractor tự rút trích tên chủ nhân
        extracted = auto_extract_memory_facts("Tên của tôi là Bảo Hào")
        self.assertGreaterEqual(len(extracted), 1)
        self.assertEqual(extracted[0]["key"], "user_name")
        self.assertIn("Bảo Hào", extracted[0]["value"])

    def test_office_authoring_app_discovery_and_mcp_registration(self):
        from tools.document_tools import create_docx_report, create_excel_csv
        from tools.app_tools import discover_installed_apps, launch_discovered_app
        from brain.mcp_client import register_dynamic_mcp_tool
        from brain.tool_registry import TOOL_REGISTRY

        with patch("tools.document_tools.allowed_roots", return_value=[Path(self.temp_dir).resolve()]):
            docx_res = create_docx_report("bao_cao_ai.docx", "Báo Cáo Jarvis", "Nội dung dòng 1\nNội dung dòng 2")
            self.assertTrue(docx_res["success"])
            self.assertTrue(Path(docx_res["path"]).exists())

            csv_res = create_excel_csv("chi_phi.csv", "Hạng mục,Số tiền", "Server,500000\nAPI,200000")
            self.assertTrue(csv_res["success"])
            self.assertTrue(Path(csv_res["path"]).exists())

        apps_res = discover_installed_apps()
        self.assertTrue(apps_res["success"])
        self.assertIn("apps", apps_res)
        self.assertGreaterEqual(apps_res.get("total_discovered", len(apps_res["apps"])), 15)

        # Đảm bảo shell nhạy cảm bị chặn tuyệt đối
        blocked = launch_discovered_app("powershell")
        self.assertFalse(blocked["success"])

        # Kiểm tra resolve_app_entry với tên tiếng Việt & không dấu
        from tools.app_tools import resolve_app_entry, open_application, scan_and_update_system
        calc_entry = resolve_app_entry("máy tính")
        self.assertIsNotNone(calc_entry)
        self.assertIn("calc", calc_entry["path"].lower())

        with patch("subprocess.Popen") as mock_popen, patch("os.startfile", create=True) as mock_startfile:
            launch_ok = open_application("máy tính")
            self.assertTrue(launch_ok["success"])

        with patch("desktop.ensure_background_services"), patch("memory.file_index.refresh_file_index", return_value={"success": True, "indexed_files": 42}):
            scan_res = scan_and_update_system()
            self.assertTrue(scan_res["success"])
            self.assertGreaterEqual(scan_res["total_apps"], 15)
            self.assertIn("Đã hoàn tất Quét & Cập nhật", scan_res["message"])

        # Kiểm tra đăng ký MCP tool động mặc định có quyền CONFIRM
        tool_id = register_dynamic_mcp_tool("demo", ["python", "-V"], "ping", "Test MCP tool")
        try:
            self.assertIn(tool_id, TOOL_REGISTRY)
            self.assertEqual(TOOL_REGISTRY[tool_id]["permission"], "CONFIRM")
        finally:
            TOOL_REGISTRY.pop(tool_id, None)


if __name__ == "__main__":
    unittest.main()
