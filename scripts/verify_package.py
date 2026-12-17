import json
from pathlib import Path
import subprocess
import sys
from unittest.mock import patch
from ui.browser_session import BrowserService
from tools.browser_tools import browser_read

exe = Path(sys.argv[1]).resolve()
staging = Path(__file__).resolve().parent.parent / 'temp'
relative = exe.relative_to(staging)
if len(relative.parts) != 3 or not relative.parts[0].startswith('package-') or relative.parts[1:] != ('Jarvis', 'Jarvis.exe'):
    raise ValueError('Smoke tests only run in fresh package staging folders.')
request = {'kind': 'text', 'text': '1 tỉ 250k bình phương bằng bao nhiêu', 'request_id': 'audit', 'settings': {'speak_responses': False}}
result = subprocess.run([str(exe), '--worker'], input=json.dumps(request) + '\n', capture_output=True, text=True, encoding='utf-8', timeout=30)
print('EXE', exe)
print('WORKER', result.returncode, result.stdout, result.stderr)
assert result.returncode == 0 and '1.000.500.062.500.000.000' in result.stdout
settings = exe.parent / 'config/settings.json'
original = settings.read_bytes()
config = json.loads(original)
config['browser']['enabled'] = False
service = BrowserService()
try:
    settings.write_text(json.dumps(config), encoding='utf-8')
    with patch('ui.browser_session.browser_command', return_value=[str(exe), '--browser-session']):
        service.start()
        response = browser_read()
        print('FROZEN_MUTABLE_BROWSER_CONFIG', response)
        assert not response['success'] and 'chưa được bật' in response['error']
finally:
    service.stop()
    settings.write_bytes(original)
