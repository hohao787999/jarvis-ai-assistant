"""Kiểm thử tự động cho module voice.screen_reader."""
import sys
import time

# Đảm bảo UTF-8 cho Windows streams
for stream in (sys.stdout, sys.stderr):
    if hasattr(stream, "reconfigure"):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass

def test_clipboard_operations():
    from voice.screen_reader import get_clipboard_text, set_clipboard_text
    orig = get_clipboard_text()
    sample = "Xin chào tôi là Jarvis. Đây là bài kiểm tra đọc văn bản bôi đen tiếng Việt!"
    assert set_clipboard_text(sample), "Ghi clipboard thất bại"
    read_back = get_clipboard_text()
    assert read_back == sample, f"Đọc clipboard không khớp: {read_back} != {sample}"
    # Phục hồi
    set_clipboard_text(orig)
    print("✓ Kiểm tra Clipboard đọc/ghi Unicode tiếng Việt: THÀNH CÔNG")

def test_split_sentences():
    from voice.screen_reader import split_sentences
    text = "Chào bạn! Tôi là Jarvis. Bạn có khỏe không? Rất vui được hỗ trợ bạn hôm nay."
    sentences = split_sentences(text)
    assert len(sentences) == 4, f"Số câu không đúng: {len(sentences)}"
    assert sentences[0] == "Chào bạn!"
    assert sentences[1] == "Tôi là Jarvis."
    print("✓ Phân tách câu thông minh: THÀNH CÔNG")

def test_reader_speech():
    from voice.screen_reader import JarvisTextReader
    started = []
    finished = []
    reader = JarvisTextReader()

    def on_start(t):
        started.append(t)

    def on_finish():
        finished.append(True)

    reader.on_start = on_start
    reader.on_finish = on_finish

    test_sentence = "Jarvis đang kiểm tra phát âm thanh ngắn."
    reader.read_text(test_sentence)

    time.sleep(1.0)
    assert reader.is_speaking or len(started) > 0, "Reader không bắt đầu phát âm thanh"
    print("✓ Đọc âm thanh với giọng Jarvis (Microsoft An): THÀNH CÔNG")

    # Kiểm tra tính năng dừng ngay (stop)
    reader.stop()
    assert not reader.is_speaking, "Reader không dừng đúng cách"
    print("✓ Tính năng ngắt âm thanh (Stop) tức thì: THÀNH CÔNG")

if __name__ == "__main__":
    print("=== BẮT ĐẦU KIỂM THỬ MODULE ĐỌC VĂN BẢN JARVIS ===")
    test_clipboard_operations()
    test_split_sentences()
    test_reader_speech()
    print("=== TẤT CẢ KIỂM THỬ ĐÃ QUA THÀNH CÔNG! ===")
