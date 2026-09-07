"""Manual diagnostic; run explicitly, never during automated discovery."""

def main():
    import sounddevice as sd
    import numpy as np

    duration = 5
    sample_rate = 44100

    print("Đang ghi âm trong 5 giây...")

    audio = sd.rec(
        int(duration * sample_rate),
        samplerate=sample_rate,
        channels=1,
        dtype="float32"
    )

    sd.wait()

    print("Ghi âm xong.")
    print("Đang phát lại...")

    sd.play(audio, sample_rate)
    sd.wait()

    print("Kiểm tra hoàn tất.")

if __name__ == "__main__":
    main()
