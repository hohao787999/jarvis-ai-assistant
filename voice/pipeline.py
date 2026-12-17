"""One user-triggered turn. Listening and speaking never overlap."""
from pathlib import Path
import tempfile
import time
from logger import logger

class VoicePipeline:
    def __init__(self, settings=None, *, record=None, transcribe=None, agent=None, speaker=None, state_callback=print):
        self.settings = settings or {}
        if record is None:
            from voice.microphone import record_audio
            record = record_audio
        if transcribe is None:
            from voice.speech_to_text import transcribe_audio
            transcribe = transcribe_audio
        if agent is None:
            from brain.agent import run_agent
            agent = run_agent
        if speaker is None:
            from voice.text_to_speech import speak
            speaker = speak
        self.record, self.transcribe, self.agent, self.speaker = record, transcribe, agent, speaker
        self.state_callback = state_callback
        self.state = "Idle"

    def transition(self, state):
        self.state = state
        self.state_callback(state)

    def run_turn(self, *, confirm=None):
        started = time.monotonic()
        directory = Path(__file__).resolve().parent.parent / "temp"
        directory.mkdir(exist_ok=True)
        try:
            with tempfile.TemporaryDirectory(prefix="voice_", dir=directory) as temp:
                self.transition("Listening")
                recording = self.record(
                    duration=self.settings.get("record_seconds", 8),
                    output_path=Path(temp) / "input.wav",
                    vad_enabled=self.settings.get("vad_enabled", True),
                    silence_limit=self.settings.get("silence_limit", 0.8)
                )
                if not recording.get("success"):
                    return recording
                self.transition("Transcribing")
                transcript = self.transcribe(recording["path"])
                if not transcript.get("success"):
                    return transcript
                text = transcript.get("text", "").strip()
                if not text:
                    return {"success": False, "error": "Không nhận diện được câu nói; chưa thực hiện thao tác."}
                print("Bạn:", text)
                self.transition("Thinking / Executing")

                # Chuẩn bị streaming speaker nếu khả dụng
                streamer = None
                extractor = None
                enable_streaming = self.settings.get("streaming_tts", True)
                try:
                    from voice.text_to_speech import StreamingSpeaker, StreamingSentenceExtractor
                    streamer = StreamingSpeaker(
                        voice_name=self.settings.get("voice_name"),
                        timeout=self.settings.get("tts_timeout_seconds", 60)
                    )
                    extractor = StreamingSentenceExtractor(streamer.feed_sentence)
                except Exception:
                    streamer = None
                    extractor = None

                stream_callback = extractor.feed if (enable_streaming and extractor) else None

                try:
                    result = self.agent(text, confirm=confirm, stream_callback=stream_callback)
                except TypeError:
                    # Nếu agent mock không nhận stream_callback trong bài test
                    result = self.agent(text, confirm=confirm)

                response = result.get("response", "Không có phản hồi.")
                print("Jarvis:", response)

                self.transition("Speaking")

                tts_success = True
                if streamer and extractor and extractor.emitted_sentences:
                    extractor.finish()
                    wait_ok = streamer.wait_done()
                    tts_success = wait_ok
                else:
                    speech = self.speaker(
                        response,
                        voice_name=self.settings.get("voice_name"),
                        timeout=self.settings.get("tts_timeout_seconds", 60)
                    )
                    if not speech.get("success"):
                        print("TTS:", speech.get("error"))
                    tts_success = speech.get("success", False)

                return {**result, "tts_success": tts_success}
        except Exception as exc:
            return {"success": False, "error": f"Lỗi giọng nói: {exc}"}
        finally:
            self.transition("Idle")
            logger.info("voice turn duration_seconds=%.2f", time.monotonic() - started)
