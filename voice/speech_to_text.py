from faster_whisper import WhisperModel


MODEL_SIZE = "small"


_model = None


def get_whisper_model():
    """
    Chỉ load Whisper một lần.
    """

    global _model

    if _model is None:

        print(
            f"Đang tải Whisper model: {MODEL_SIZE}"
        )

        _model = WhisperModel(
            MODEL_SIZE,
            device="cpu",
            compute_type="int8"
        )

    return _model


def transcribe_audio(audio_path):
    """
    Chuyển file audio thành văn bản tiếng Việt.
    """

    try:
        model = get_whisper_model()

        segments, info = model.transcribe(
            audio_path,
            language="vi",
            vad_filter=True
        )

        texts = []

        for segment in segments:

            text = segment.text.strip()

            if text:
                texts.append(text)

        transcript = " ".join(texts).strip()

        return {
            "success": True,
            "text": transcript,
            "language": info.language
        }

    except Exception as e:

        return {
            "success": False,
            "error": str(e)
        }


if __name__ == "__main__":

    from pathlib import Path

    audio_file = (
        Path(__file__).resolve().parent.parent
        / "temp"
        / "recording.wav"
    )

    result = transcribe_audio(
        str(audio_file)
    )

    print()
    print("===== TRANSCRIPT =====")
    print(result)