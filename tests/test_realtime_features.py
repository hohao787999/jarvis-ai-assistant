import unittest
import tempfile
from pathlib import Path
from memory.database import initialize_database
from datetime import datetime
from unittest.mock import patch, MagicMock

from tools.temporal_tools import resolve_temporal_query, resolve_teach_query
from tools.web_tools import web_search, get_daily_news
from memory.memory_service import save_memory, search_memories, delete_memory, list_memories
from brain.agent import run_agent, format_tool_result


class TestRealtimeFeatures(unittest.TestCase):

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        database = patch("memory.database.DATABASE_PATH", Path(directory.name) / "memory.db")
        database.start()
        self.addCleanup(database.stop)
        initialize_database()

    def test_temporal_query_year(self):
        res = resolve_temporal_query("năm nay là năm bao nhiêu")
        self.assertIsNotNone(res)
        self.assertIn(str(datetime.now().year), res)

        res2 = resolve_temporal_query("Jarvis ơi, năm nay năm mấy vậy?")
        self.assertIsNotNone(res2)
        self.assertIn(str(datetime.now().year), res2)

    def test_temporal_query_date(self):
        res = resolve_temporal_query("hôm nay là ngày mấy")
        self.assertIsNotNone(res)
        self.assertIn("ngày", res)
        self.assertIn(str(datetime.now().year), res)

    def test_temporal_query_time(self):
        res = resolve_temporal_query("mấy giờ rồi jarvis")
        self.assertIsNotNone(res)
        self.assertIn("Bây giờ là", res)

    def test_teach_and_memory(self):
        test_key = "test_framework_preference"
        test_val = "PyQt6"
        # Save memory
        res = resolve_teach_query(f"Ghi nhớ: {test_key} là {test_val}")
        self.assertIsNotNone(res)
        self.assertIn(test_key, res)

        # Search memory
        search_res = search_memories("PyQt6")
        self.assertTrue(search_res["success"])
        found = any(m["key"] == test_key for m in search_res["memories"])
        self.assertTrue(found)

        # List memories
        list_res = resolve_teach_query("xem ghi nhớ")
        self.assertIsNotNone(list_res)
        self.assertIn(test_key, list_res)

        # Clean up
        del_res = delete_memory(test_key)
        self.assertTrue(del_res["success"])

    def test_run_agent_fast_paths(self):
        # Fast temporal
        res_temp = run_agent("năm nay là năm bao nhiêu")
        self.assertTrue(res_temp["success"])
        self.assertIn(str(datetime.now().year), res_temp["response"])

        # Fast math
        res_math = run_agent("1 tỉ 250k bình phương bằng bao nhiêu")
        self.assertTrue(res_math["success"])
        self.assertIn("1.000.500.062.500.000.000", res_math["response"])

    def test_format_tool_result_web_and_news(self):
        web_res = {"success": True, "result": {"success": True, "text": "Tin thời sự nóng hổi..."}}
        formatted = format_tool_result("web_search", web_res)
        self.assertEqual(formatted, "Tin thời sự nóng hổi...")

        news_res = {"success": True, "result": {"success": True, "text": "📰 Điểm tin tức cập nhật mới nhất:"}}
        formatted_news = format_tool_result("get_daily_news", news_res)
        self.assertEqual(formatted_news, "📰 Điểm tin tức cập nhật mới nhất:")

    def test_web_search_http_202_fallback_and_gold_fast_query(self):
        from tools.web_tools import resolve_gold_or_fx_fast_query

        # Kiểm tra khi DuckDuckGo trả về HTTP 202, hệ thống tự động fallback sang Google News RSS
        mock_ddg_202 = MagicMock(status_code=202, text="")
        sample_rss = (
            b'<?xml version="1.0" encoding="UTF-8"?>'
            b'<rss><channel><item>'
            b'<title>Tin cong nghe AI moi nhat</title>'
            b'<link>https://example.com/ai</link>'
            b'<description>Mo ta tin tuc AI</description>'
            b'<source>VnExpress</source>'
            b'</item></channel></rss>'
        )
        mock_rss_200 = MagicMock(status_code=200, content=sample_rss)

        with patch("tools.web_tools.httpx.Client") as mock_client_cls:
            client_inst = mock_client_cls.return_value.__enter__.return_value
            client_inst.post.return_value = mock_ddg_202
            client_inst.get.return_value = mock_rss_200
            res = web_search("công nghệ AI", max_results=2)
            self.assertTrue(res["success"])
            self.assertGreaterEqual(len(res["results"]), 1)
            self.assertIn("Tin cong nghe AI moi nhat", res["text"])

        with patch("tools.web_tools.get_live_gold_and_fx_price", return_value={"success": True, "text": "💰 Giá vàng SJC: 133.50 triệu/lượng"}):
            fast_gold = resolve_gold_or_fx_fast_query("giá vàng hôm nay")
            self.assertIsNotNone(fast_gold)
            self.assertIn("133.50 triệu/lượng", fast_gold)


if __name__ == "__main__":
    unittest.main()
