"""Offline Windows speech grammar, isolated so stopping releases the microphone."""
import json
from pathlib import Path
import subprocess
import threading

PHRASES = {'jarvis', 'hey jarvis'}
LISTENER = Path(__file__).with_name('wake_listener.ps1')


def matches_wake(text, confidence=0.5):
    return isinstance(text, str) and text.strip().casefold() in PHRASES and confidence >= 0.5


def listen_for_wake(emit, *, audio_file=None, timeout=None):
    command = ['powershell.exe', '-NoProfile', '-NonInteractive', '-File', str(LISTENER),
               '-TimeoutSeconds', str(timeout if timeout is not None else 86400)]
    if audio_file:
        command.extend(['-AudioFile', str(Path(audio_file).resolve())])
    process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                               text=True, encoding='utf-8', shell=False,
                               creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    detected = False
    expired = threading.Event()
    timer = None
    def expire():
        expired.set()
        if process.poll() is None:
            process.kill()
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
        error = process.stderr.read()
        if process.wait() != 0 and not expired.is_set():
            raise RuntimeError(error.strip() or 'Bộ nhận tên Jarvis đã dừng bất thường.')
        return detected
    finally:
        if timer:
            timer.cancel()
        if process.poll() is None:
            process.kill()
        process.wait()
        process.stdout.close()
        process.stderr.close()
