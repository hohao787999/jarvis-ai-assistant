import unittest
from unittest.mock import Mock, patch
from brain import llm


class LlmLatencyTests(unittest.TestCase):
    def test_auto_retains_reasoning_for_ambiguity_and_analysis(self):
        for text in ['Mở dự án đó giúp tôi.', 'Phân tích chi tiết phương án này', 'So sánh hai lựa chọn']:
            self.assertTrue(llm.thinking_mode([{'role': 'user', 'content': text}]))
        for text in ['Xin chào Jarvis.', 'Đọc trang trình duyệt hiện tại.', 'Xem trạng thái Git của D:\\AI_Assistant']:
            self.assertFalse(llm.thinking_mode([{'role': 'user', 'content': text}]))

    def test_fast_mode_for_both_response_paths(self):
        for streaming in [False, True]:
            client = Mock()
            output = '{"type":"message","content":"Xin chào"}'
            client.chat.return_value = [{'message': {'content': output}}] if streaming else {'message': {'content': output}}
            settings = {'llm': {'provider': 'ollama', 'model': 'qwen3:4b-q4_K_M'}}
            chunks = []
            with patch.object(llm, 'load_settings', return_value=settings), patch.object(llm, 'get_client', return_value=client):
                self.assertEqual(llm.ask_llm([], chunks.append if streaming else None), output)
            self.assertIs(client.chat.call_args.kwargs['think'], False)
            self.assertEqual(client.chat.call_args.kwargs['format'], 'json')
            if streaming:
                self.assertEqual(chunks, [output])

    def test_deep_reasoning_is_explicit_opt_in(self):
        client = Mock()
        client.chat.return_value = {'message': {'content': '{}'}}
        settings = {'llm': {'provider': 'ollama', 'model': 'qwen3:4b', 'think': True}}
        with patch.object(llm, 'load_settings', return_value=settings), patch.object(llm, 'get_client', return_value=client):
            llm.ask_llm([])
        self.assertIs(client.chat.call_args.kwargs['think'], True)

    def test_other_models_do_not_receive_unsupported_think_flag(self):
        client = Mock()
        client.chat.return_value = {'message': {'content': '{}'}}
        with patch.object(llm, 'load_settings', return_value={'llm': {'provider': 'ollama', 'model': 'other'}}), patch.object(llm, 'get_client', return_value=client):
            llm.ask_llm([])
        self.assertNotIn('think', client.chat.call_args.kwargs)
