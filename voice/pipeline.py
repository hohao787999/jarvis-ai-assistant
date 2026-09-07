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
                recording = self.record(duration=self.settings.get("record_seconds", 5), output_path=Path(temp) / "input.wav")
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
                result = self.agent(text, confirm=confirm)
                response = result.get("response", "Không có phản hồi.")
                print("Jarvis:", response)
                self.transition("Speaking")
                speech = self.speaker(response, voice_name=self.settings.get("voice_name"), timeout=self.settings.get("tts_timeout_seconds", 60))
                if not speech.get("success"):
                    print("TTS:", speech.get("error"))
                return {**result, "tts_success": speech.get("success", False)}
        except Exception as exc:
            return {"success": False, "error": f"Lỗi giọng nói: {exc}"}
        finally:
            self.transition("Idle")
            logger.info("voice turn duration_seconds=%.2f", time.monotonic() - started)
