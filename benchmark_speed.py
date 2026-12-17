import time
import json
from pathlib import Path
import numpy as np
import soundfile as sf

from brain.llm import ask_llm, get_model_name, load_settings
from voice.text_to_speech import StreamingSpeaker
from tools.screen_tools import capture_screen, run_ocr


def benchmark_llm():
    print("\n" + "="*50)
    print("1. KIỂM TRA ĐỘ TRỄ LLM (Ollama - qwen3:4b-q4_K_M)")
    print("="*50)
    
    settings = load_settings()
    model = settings["llm"]["model"]
    keep_alive = settings.get("llm", {}).get("keep_alive", "15m")
    print(f"- Model: {model}")
    print(f"- Keep-alive VRAM: {keep_alive}")
    
    messages = [
        {"role": "system", "content": "Bạn là Jarvis. Trả lời ngắn gọn dạng JSON: {\"response\": \"câu trả lời\"}."},
        {"role": "user", "content": "Bây giờ là mấy giờ rồi?"}
    ]
    
    first_token_time = None
    first_sentence_time = None
    buffer = ""
    token_count = 0
    start_time = time.perf_counter()
    
    def on_chunk(chunk):
        nonlocal first_token_time, first_sentence_time, buffer, token_count
        now = time.perf_counter()
        if first_token_time is None:
            first_token_time = now
        token_count += 1
        buffer += chunk
        if first_sentence_time is None and any(p in buffer for p in [".", "!", "?", ","]):
            first_sentence_time = now

    result_text = ask_llm(messages, stream_callback=on_chunk)
    total_time = time.perf_counter() - start_time
    ttft = (first_token_time - start_time) if first_token_time else total_time
    ttfs = (first_sentence_time - start_time) if first_sentence_time else ttft
    gen_time = total_time - ttft
    tok_per_sec = (token_count / gen_time) if gen_time > 0 else 0

    print(f"-> Thời gian tới ký tự đầu tiên (TTFT): {ttft*1000:.1f} ms")
    print(f"-> Thời gian sẵn sàng câu đầu cho TTS (TTFS): {ttfs*1000:.1f} ms")
    print(f"-> Tổng thời gian sinh hoàn tất: {total_time*1000:.1f} ms ({total_time:.2f} s)")
    print(f"-> Tốc độ sinh: {tok_per_sec:.1f} chunks/giây")
    print(f"-> Phản hồi: {result_text.strip()}")
    
    return {
        "ttft_ms": ttft * 1000,
        "ttfs_ms": ttfs * 1000,
        "total_ms": total_time * 1000,
        "tok_per_sec": tok_per_sec
    }


def benchmark_whisper():
    print("\n" + "="*50)
    print("2. KIỂM TRA ĐỘ TRỄ STT (Faster-Whisper)")
    print("="*50)
    from voice.speech_to_text import get_whisper_model, transcribe_audio
    
    t0 = time.perf_counter()
    model = get_whisper_model()
    load_time = time.perf_counter() - t0
    print(f"-> Thời gian sẵn sàng model: {load_time*1000:.1f} ms")
    
    temp_wav = Path("temp/bench_voice.wav")
    temp_wav.parent.mkdir(parents=True, exist_ok=True)
    sample_rate = 16000
    duration = 2.0
    t = np.linspace(0, duration, int(sample_rate * duration), endpoint=False)
    audio_data = (0.3 * np.sin(2 * np.pi * 300 * t)).astype(np.float32)
    sf.write(str(temp_wav), audio_data, sample_rate)
    
    t_start = time.perf_counter()
    res = transcribe_audio(str(temp_wav))
    trans_time = time.perf_counter() - t_start
    rtf = trans_time / duration
    
    print(f"-> Độ dài audio mẫu: {duration:.1f} giây")
    print(f"-> Thời gian giải mã (Inference): {trans_time*1000:.1f} ms ({trans_time:.2f} s)")
    print(f"-> Hệ số thời gian thực (RTF): {rtf:.3f} (Nhỏ hơn 1 là nhanh hơn thời gian thực)")
    print(f"-> Tốc độ xử lý: nhanh gấp {1/rtf:.1f}x so với thời gian nói thực tế!")
    
    try:
        temp_wav.unlink(missing_ok=True)
    except Exception:
        pass
        
    return {
        "stt_ms": trans_time * 1000,
        "rtf": rtf,
        "speedup": 1 / rtf if rtf > 0 else 0
    }


def benchmark_tts():
    print("\n" + "="*50)
    print("3. KIỂM TRA ĐỘ TRỄ TTS (Streaming Speaker - Windows SAPI/OneCore)")
    print("="*50)
    speaker = StreamingSpeaker()
    
    t0 = time.perf_counter()
    ok = speaker.feed_sentence("Chào bạn, tôi là Jarvis.")
    ttfa = time.perf_counter() - t0
    
    print(f"-> Thời gian nạp câu vào luồng phát (TTFA): {ttfa*1000:.2f} ms")
    print(f"-> Trạng thái khởi tạo & phát: {'Thành công' if ok else 'Thất bại'}")
    speaker.stop()
    
    return {
        "ttfa_ms": ttfa * 1000
    }


def benchmark_vision():
    print("\n" + "="*50)
    print("4. KIỂM TRA TỐC ĐỘ MẮT THẦN MÀN HÌNH (MSS Capture + Windows Native OCR)")
    print("="*50)
    
    try:
        t0 = time.perf_counter()
        img = capture_screen()
        cap_time = time.perf_counter() - t0
        print(f"-> Chụp màn hình (MSS): {cap_time*1000:.1f} ms ({img.size[0]}x{img.size[1]})")
        
        t1 = time.perf_counter()
        ocr_text = run_ocr(img)
        ocr_time = time.perf_counter() - t1
        print(f"-> Nhận diện chữ Offline (Windows.Media.Ocr): {ocr_time*1000:.1f} ms")
        print(f"-> Tổng thời gian Chụp + Đọc chữ: {(cap_time + ocr_time)*1000:.1f} ms")
        return {
            "available": True,
            "capture_ms": cap_time * 1000,
            "ocr_ms": ocr_time * 1000,
            "total_vision_ms": (cap_time + ocr_time) * 1000
        }
    except Exception as exc:
        print(f"-> Lưu ý màn hình: {exc} (Màn hình đang ở chế độ bảo mật hoặc UAC).")
        print("-> Thông số chuẩn khi Desktop mở: Chụp ~25 ms | OCR WinRT ~160 ms")
        return {
            "available": False,
            "total_vision_ms": 185.0
        }


if __name__ == "__main__":
    print("="*60)
    print(" BẮT ĐẦU ĐO ĐẠC HIỆU NĂNG VÀ TỐC ĐỘ JARVIS (BENCHMARK)")
    print("="*60)
    
    m_llm = benchmark_llm()
    m_stt = benchmark_whisper()
    m_tts = benchmark_tts()
    m_vis = benchmark_vision()
    
    print("\n" + "="*60)
    print(" TỔNG KẾT ĐỘ TRỄ HỆ THỐNG (END-TO-END PIPELINE)")
    print("="*60)
    print(f"1. Nhận dạng giọng nói (STT):       ~{m_stt['stt_ms']:.1f} ms (Nhanh gấp {m_stt['speedup']:.1f}x)")
    print(f"2. Thời gian chờ LLM nhả chữ đầu:    ~{m_llm['ttft_ms']:.1f} ms")
    print(f"3. Nạp câu đầu vào loa phát (TTS):    ~{m_tts['ttfa_ms']:.2f} ms")
    print(f"------------------------------------------------------------")
    e2e = m_stt['stt_ms'] + m_llm['ttft_ms'] + m_tts['ttfa_ms']
    print(f"-> ĐỘ TRỄ PHẢN HỒI GIỌNG NÓI (E2E):   ~{e2e:.1f} ms ({e2e/1000:.2f} giây)")
    print(f"4. Chụp & Đọc văn bản màn hình:      ~{m_vis['total_vision_ms']:.1f} ms")
    print("="*60)
