"""JSON pipe worker: model, recorder and TTS never block the desktop UI."""
from contextlib import redirect_stdout, nullcontext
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
        directory = Path(__file__).resolve().parent.parent / 'temp'
        directory.mkdir(exist_ok=True)
        # Parent owns this folder so forced cancellation still cleans the audio.
        with nullcontext(request['audio_directory']) as temp:
            emit({'kind': 'state', 'state': 'Listening'})
            recording = record_audio(duration=settings.get('record_seconds', 5), output_path=Path(temp)/'input.wav')
            if not recording.get('success'):
                emit({'kind': 'error', 'text': recording.get('error', 'Không ghi âm được.')})
                return
            emit({'kind': 'state', 'state': 'Transcribing'})
            transcript = transcribe_audio(recording['path'])
            if not transcript.get('success') or not transcript.get('text', '').strip():
                emit({'kind': 'error', 'text': transcript.get('error', 'Không nhận diện được câu nói. Hãy thử nói gần mic hơn.')})
                return
            text = transcript['text']
            emit({'kind': 'transcript', 'text': text})
    if kind not in {'text', 'voice'} or not isinstance(text, str) or not text.strip():
        emit({'kind': 'error', 'text': 'Yêu cầu không hợp lệ.'})
        return
    emit({'kind': 'state', 'state': 'Thinking'})
    result = run_agent(text, confirm=confirm)
    response = result.get('response', 'Không có phản hồi.')
    emit({'kind': 'response', 'text': response, 'success': result.get('success', False)})
    if settings.get('speak_responses', True):
        from voice.text_to_speech import speak
        emit({'kind': 'state', 'state': 'Speaking'})
        speech = speak(response, voice_name=settings.get('voice_name'), timeout=settings.get('tts_timeout_seconds', 60))
        if not speech.get('success'):
            emit({'kind': 'notice', 'text': speech.get('error', 'Không phát được giọng nói.')})


def main():
    output = sys.stdout
    request = json.loads(sys.stdin.readline())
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
        with redirect_stdout(sys.stderr):
            handle_request(request, emit, confirm)
    except Exception as exc:
        emit({'kind': 'error', 'text': f'Lỗi xử lý: {exc}'})


if __name__ == '__main__':
    main()
