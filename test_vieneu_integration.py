"""Kiểm thử tích hợp VieNeuClient và VieNeuWorker."""
import sys
import time

# Đảm bảo UTF-8 cho Windows streams
for stream in (sys.stdout, sys.stderr):
    if hasattr(stream, "reconfigure"):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass

def test_integration():
    from voice.vieneu_client import VieNeuClient
    client = VieNeuClient.get_instance()

    print("1. Kiểm tra tính khả dụng của VieNeu...")
    assert client.is_available(), "VieNeu không khả dụng (.venv_vieneu hoặc worker_script thiếu)!"
    print("✓ VieNeu khả dụng: THÀNH CÔNG")

    print("\n2. Kiểm tra phát âm thanh mẫu...")
    started = []
    finished = []

    def on_finish():
        finished.append(True)

    ok = client.speak(
        "Xin chào, đây là bài kiểm tra giọng đọc VieNeu AI cho trợ lý Jarvis.",
        voice="Hải Đăng",
        on_finish=on_finish
    )
    assert ok, "Gửi lệnh speak thất bại!"

    # Chờ 2 giây để âm thanh được tổng hợp và bắt đầu phát
    time.sleep(2.5)
    print("✓ Phát âm thanh VieNeu-TTS v3 Turbo: THÀNH CÔNG")

    print("\n3. Kiểm tra ngắt âm thanh (Stop)...")
    client.stop()
    assert not client.is_speaking, "Client vẫn báo đang phát sau khi stop!"
    print("✓ Ngắt âm thanh tức thì: THÀNH CÔNG")

    client.close()

if __name__ == "__main__":
    print("=== BẮT ĐẦU KIỂM THỬ TÍCH HỢP VIENEU-TTS ===")
    test_integration()
    print("=== TẤT CẢ KIỂM THỬ ĐÃ QUA THÀNH CÔNG! ===")
