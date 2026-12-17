"""Kiểm thử tự động cho module voice.translator."""
import sys

# Đảm bảo UTF-8 cho Windows streams
for stream in (sys.stdout, sys.stderr):
    if hasattr(stream, "reconfigure"):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass

def test_translation():
    from voice.translator import translate_to_vietnamese

    samples = [
        ("Artificial intelligence is transforming the world.", "en"),
        ("你好，很高兴认识你。", "zh-CN"),
        ("Bonjour tout le monde!", "fr")
    ]

    for text, expected_lang in samples:
        print(f"Kiểm tra dịch: '{text}'...")
        res = translate_to_vietnamese(text)
        assert res["success"], f"Dịch thất bại cho: {text}"
        assert res["translated"], "Bản dịch rỗng!"
        print(f"✓ [{res['source_lang_name']} ➔ Tiếng Việt]: {res['translated']}")

if __name__ == "__main__":
    print("=== BẮT ĐẦU KIỂM THỬ MODULE DỊCH THUẬT ===")
    test_translation()
    print("=== TẤT CẢ KIỂM THỬ DỊCH THUẬT ĐÃ QUA THÀNH CÔNG! ===")
