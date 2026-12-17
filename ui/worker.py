"""JSON pipe worker: model, recorder and TTS never block the desktop UI."""
from contextlib import redirect_stdout, nullcontext
import io
import json
from pathlib import Path
import sys
import tempfile


def handle_request(request, emit, confirm):
    kind = request['kind']
    settings = request.get('settings', {})
    if kind == 'wake':
        from voice.wake_word import listen_for_wake
        listen_for_wake(emit)
        return
    from brain.agent import run_agent
    from memory.database import initialize_database
    from logger import configure_logging
    initialize_database()
    configure_logging()
    text = request.get('text', '')
    if kind == 'voice':
        from voice.microphone import record_audio
        from voice.speech_to_text import transcribe_audio
        from paths import TEMP_DIR
        directory = TEMP_DIR
        directory.mkdir(exist_ok=True)
        # Parent owns this folder so forced cancellation still cleans the audio.
        with nullcontext(request['audio_directory']) as temp:
            emit({'kind': 'state', 'state': 'Listening'})
            rec_seconds = settings.get('record_seconds', 8)
            vad_enabled = settings.get('vad_enabled', True)
            silence_limit = settings.get('silence_limit', 0.8)
            recording = record_audio(
                duration=rec_seconds,
                output_path=Path(temp) / 'input.wav',
                vad_enabled=vad_enabled,
                silence_limit=silence_limit
            )
            if not recording.get('success'):
                emit({'kind': 'error', 'text': recording.get('error') or 'Không ghi âm được.'})
                return
            emit({'kind': 'state', 'state': 'Transcribing'})
            transcript = transcribe_audio(recording['path'])
            if not transcript.get('success') or not transcript.get('text', '').strip():
                emit({'kind': 'error', 'text': transcript.get('error') or 'Không nhận diện được câu nói. Hãy thử nói gần mic hơn.'})
                return
            text = transcript['text']
            emit({'kind': 'transcript', 'text': text})
    if kind not in {'text', 'voice'} or not isinstance(text, str) or not text.strip():
        emit({'kind': 'error', 'text': 'Yêu cầu không hợp lệ.'})
        return
    emit({'kind': 'state', 'state': 'Thinking'})

    speaker = None
    extractor = None
    spoken_sentences = []

    if settings.get('speak_responses', True):
        try:
            from voice.text_to_speech import StreamingSpeaker, StreamingSentenceExtractor
            speaker = StreamingSpeaker(
                voice_name=settings.get('voice_name'),
                timeout=settings.get('tts_timeout_seconds', 60)
            )
            def _on_sentence(sentence):
                emit({'kind': 'state', 'state': 'Speaking'})
                if speaker.feed_sentence(sentence):
                    spoken_sentences.append(sentence)
            extractor = StreamingSentenceExtractor(_on_sentence)
        except Exception:
            speaker = None
            extractor = None

    def _stream_callback(chunk):
        if extractor:
            extractor.feed(chunk)

    agent_kwargs = {'confirm': confirm}
    if extractor:
        agent_kwargs['stream_callback'] = _stream_callback

    try:
        result = run_agent(text, **agent_kwargs)
    except BaseException:
        if speaker:
            speaker.stop()
        raise
    response = result.get('response', 'Không có phản hồi.')
    emit({'kind': 'response', 'text': response, 'success': result.get('success', False)})

    if settings.get('speak_responses', True):
        if extractor and spoken_sentences and speaker:
            extractor.finish()
            try:
                if not speaker.wait_done():
                    emit({'kind': 'notice', 'text': 'TTS vượt thời gian cho phép.'})
            finally:
                speaker.stop()
        elif response and not spoken_sentences:
            from voice.text_to_speech import speak
            emit({'kind': 'state', 'state': 'Speaking'})
            speech = speak(response, voice_name=settings.get('voice_name'), timeout=settings.get('tts_timeout_seconds', 60))
            if not speech.get('success'):
                emit({'kind': 'notice', 'text': speech.get('error', 'Không phát được giọng nói.')})


def main():
    for _stream in (sys.stdin, sys.stdout):
        if _stream is not None and hasattr(_stream, 'reconfigure'):
            try:
                _stream.reconfigure(encoding='utf-8', errors='replace')
            except Exception:
                pass
    output = sys.stdout
    line = sys.stdin.readline()
    if not line:
        return 0
    request = json.loads(line)
    def emit(event):
        output.write(json.dumps(event, ensure_ascii=False) + '\n')
        output.flush()
    def confirm(name, arguments):
        emit({'kind': 'confirm', 'tool': name, 'arguments': arguments})
        response = json.loads(sys.stdin.readline())
        accepted = response.get('request_id') == request['request_id'] and response.get('accepted') is True
        if accepted:
            emit({'kind': 'state', 'state': 'Executing'})
        return accepted
    try:
        err_target = sys.stderr if sys.stderr is not None else io.StringIO()
        with redirect_stdout(err_target):
            handle_request(request, emit, confirm)
    except Exception as exc:
        emit({'kind': 'error', 'text': f'Lỗi xử lý: {exc}'})
    return 0


if __name__ == '__main__':
    main()
