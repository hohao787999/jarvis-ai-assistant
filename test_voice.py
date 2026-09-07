"""Manual diagnostic; run explicitly, never during automated discovery."""

def main():
    from voice.microphone import record_audio
    from voice.speech_to_text import transcribe_audio
    from brain.agent import run_agent


    print()
    print("===== LISTENING =====")

    record_result = record_audio(
        duration=5
    )

    if not record_result["success"]:

        print(
            "Lỗi microphone:",
            record_result.get("error")
        )

        raise SystemExit(1)


    print()
    print("===== TRANSCRIBING =====")

    transcribe_result = transcribe_audio(
        record_result["path"]
    )

    if not transcribe_result["success"]:

        print(
            "Lỗi Speech-to-Text:",
            transcribe_result.get("error")
        )

        raise SystemExit(1)


    user_text = transcribe_result["text"]

    print()
    print("Bạn nói:")
    print(user_text)


    if not user_text:

        print("Không nhận diện được câu nói.")

        raise SystemExit(0)


    print()
    print("===== THINKING / EXECUTING =====")

    result = run_agent(
        user_text
    )


    print()
    print("Jarvis:")
    print(
        result.get("response")
    )

if __name__ == "__main__":
    main()
