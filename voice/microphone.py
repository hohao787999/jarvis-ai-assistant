from pathlib import Path

import sounddevice as sd
import soundfile as sf


BASE_DIR = Path(__file__).resolve().parent.parent

TEMP_DIR = BASE_DIR / "temp"
TEMP_DIR.mkdir(exist_ok=True)

DEFAULT_AUDIO_FILE = TEMP_DIR / "recording.wav"


def record_audio(
    duration=5,
    sample_rate=16000,
    channels=1,
    output_path=None
):
    """
    Ghi âm microphone và lưu thành WAV.
    """

    try:
        duration = float(duration)

        if duration <= 0:
            return {
                "success": False,
                "error": "duration phải lớn hơn 0."
            }
        if duration > 30:
            return {"success": False, "error": "Mỗi lượt ghi âm tối đa 30 giây."}

        if output_path is None:
            output_path = DEFAULT_AUDIO_FILE

        output_path = Path(output_path)

        print("Đang nghe...")

        audio = sd.rec(
            int(duration * sample_rate),
            samplerate=sample_rate,
            channels=channels,
            dtype="float32"
        )

        sd.wait()

        sf.write(
            str(output_path),
            audio,
            sample_rate
        )

        return {
            "success": True,
            "path": str(output_path),
            "duration": duration,
            "sample_rate": sample_rate
        }

    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }
    finally:
        sd.stop()


if __name__ == "__main__":

    print("Bắt đầu ghi âm 5 giây.")

    result = record_audio(
        duration=5
    )

    print(result)
