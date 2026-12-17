"""Offline Windows speech grammar, isolated so stopping releases the microphone."""
import json
from pathlib import Path
import subprocess
import threading

PHRASES = {'jarvis', 'hey jarvis', 'jar vis', 'hi jarvis', 'hello jarvis', 'ok jarvis', 'okay jarvis'}
LISTENER = Path(__file__).with_name('wake_listener.ps1')


def matches_wake(text, confidence=0.5, min_confidence=0.5):
    if not isinstance(text, str):
        return False
    normalized = text.replace(',', '').strip().casefold()
    return normalized in PHRASES and confidence >= min_confidence


def listen_for_wake(emit, *, audio_file=None, timeout=None, confidence_threshold=0.40, stop_event=None):
    command = ['powershell.exe', '-NoProfile', '-NonInteractive', '-File', str(LISTENER),
               '-TimeoutSeconds', str(timeout if timeout is not None else 86400),
               '-ConfidenceThreshold', str(confidence_threshold)]
    if audio_file:
        command.extend(['-AudioFile', str(Path(audio_file).resolve())])
    process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                               text=True, encoding='utf-8', shell=False,
                               creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    detected = False
    expired = threading.Event()
    done_reading = threading.Event()
    timer = None

    def expire():
        expired.set()
        if process.poll() is None:
            process.kill()

    def watch_stop():
        while not done_reading.is_set():
            if stop_event is not None and stop_event.is_set():
                expire()
                break
            done_reading.wait(0.12)

    if stop_event is not None:
        watcher = threading.Thread(target=watch_stop, daemon=True)
        watcher.start()

    try:
        for line in process.stdout:
            event = json.loads(line)
            if timeout is not None and event.get('state') == 'WakeListening' and timer is None:
                timer = threading.Timer(timeout, expire)
                timer.daemon = True
                timer.start()
            if event.get('kind') == 'wake':
                detected = True
                emit(event)
                break
            emit(event)
        error = process.stderr.read()
        if not detected and process.wait() != 0 and not expired.is_set():
            raise RuntimeError(error.strip() or 'Bộ nhận tên Jarvis đã dừng bất thường.')
        return detected
    finally:
        done_reading.set()
        if timer:
            timer.cancel()
        if process.poll() is None:
            process.kill()
        process.wait()
        process.stdout.close()
        process.stderr.close()
