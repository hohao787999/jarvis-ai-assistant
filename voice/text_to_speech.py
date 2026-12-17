"""Offline Windows SAPI TTS; no shell or external service."""
import time

def _onecore_voices():
    """Read installed OneCore tokens without copying or changing Registry keys."""
    import winreg
    import comtypes.client
    path = r"SOFTWARE\Microsoft\Speech_OneCore\Voices\Tokens"
    voices = []
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, path) as key:
            for index in range(winreg.QueryInfoKey(key)[0]):
                name = winreg.EnumKey(key, index)
                try:
                    token = comtypes.client.CreateObject("SAPI.SpObjectToken")
                    token.SetId("HKEY_LOCAL_MACHINE\\" + path + "\\" + name, "", False)
                    voices.append(token)
                except Exception:
                    continue
    except OSError:
        pass
    return voices

def _voices(speaker):
    tokens = speaker.GetVoices()
    voices = [tokens.Item(index) for index in range(tokens.Count)]
    voices.extend(_onecore_voices())
    return voices

def available_voices():
    try:
        import comtypes.client
        speaker = comtypes.client.CreateObject("SAPI.SpVoice")
        voices_list = [
            {"name": voice.GetDescription(), "language": voice.GetAttribute("Language")}
            for voice in _voices(speaker)
        ]
        # Bổ sung các giọng Neural chất lượng cao của Microsoft Edge
        voices_list.insert(0, {"name": "vi-VN-HoaiMyNeural (Nữ Hoài My - Tự nhiên)", "language": "vi-VN"})
        voices_list.insert(1, {"name": "vi-VN-NamMinhNeural (Nam Nam Minh - Trầm ấm)", "language": "vi-VN"})
        return {"success": True, "voices": voices_list}
    except Exception as exc:
        return {"success": False, "error": str(exc)}

def speak(text, *, voice_name=None, timeout=60, engine=None):
    if not isinstance(text, str) or not text.strip():
        return {"success": False, "error": "Không có nội dung để đọc."}

    # Hỗ trợ giọng đọc Edge Neural chất lượng cao (Hoài My / Nam Minh)
    if engine == "edge_tts" or (voice_name and "neural" in voice_name.lower()):
        try:
            from voice.edge_tts_client import EdgeTTSClient
            client = EdgeTTSClient.get_instance()
            import threading
            done_event = threading.Event()
            vname = "vi-VN-NamMinhNeural" if "namminh" in voice_name.lower() else "vi-VN-HoaiMyNeural"
            ok = client.speak(text, voice=vname, on_finish=done_event.set, on_stop=done_event.set)
            if ok:
                done_event.wait(timeout=timeout)
                return {"success": True}
        except Exception:
            pass

    if engine == "vieneu":
        try:
            from voice.vieneu_client import VieNeuClient
            client = VieNeuClient.get_instance()
            if client.is_available():
                import threading
                done_event = threading.Event()
                vname = voice_name or "Hải Đăng"
                ok = client.speak(text, voice=vname, on_finish=done_event.set, on_stop=done_event.set)
                if ok:
                    done_event.wait(timeout=timeout)
                    return {"success": True}
        except Exception:
            pass

    speaker = None
    try:
        import comtypes.client
        speaker = comtypes.client.CreateObject("SAPI.SpVoice")
        selected = None
        fallback_vi = None
        for voice in _voices(speaker):
            languages = [code.strip().lower() for code in voice.GetAttribute("Language").split(';')]
            if '42a' in languages and fallback_vi is None:
                fallback_vi = voice
            if (voice_name and voice_name.casefold() in voice.GetDescription().casefold()) or (not voice_name and '42a' in languages):
                selected = voice
                break
        if selected is None and voice_name and "neural" in voice_name.lower():
            selected = fallback_vi
        if selected is None:
            return {"success": False, "error": "Chưa có giọng SAPI tiếng Việt phù hợp. Hãy cấu hình voice_name hoặc cài giọng tương thích; phản hồi văn bản vẫn dùng được."}
        speaker.Voice = selected
        # Async speaking keeps cancellation responsive; microphone stays off.
        speaker.Speak(text[:4000], 1 | 16)  # async + plain text (not SSML/XML)
        deadline = time.monotonic() + timeout
        while not speaker.WaitUntilDone(100):
            if time.monotonic() >= deadline:
                return {"success": False, "error": "TTS vượt thời gian cho phép."}
        return {"success": True}
    except Exception as exc:
        return {"success": False, "error": str(exc)}
    finally:
        if speaker is not None:
            try:
                speaker.Speak("", 2)  # purge pending speech, including Ctrl+C
            except Exception:
                pass


class StreamingSpeaker:
    """Quản lý phát âm thanh đa luồng nối tiếp theo từng câu trong khi LLM đang sinh văn bản."""
    def __init__(self, *, voice_name=None, timeout=60):
        self.voice_name = voice_name
        self.timeout = timeout
        self.speaker = None
        self._initialized = False

    def _ensure_speaker(self):
        if self._initialized:
            return self.speaker is not None
        self._initialized = True
        try:
            import comtypes.client
            self.speaker = comtypes.client.CreateObject("SAPI.SpVoice")
            selected = None
            for voice in _voices(self.speaker):
                languages = [code.strip().lower() for code in voice.GetAttribute("Language").split(';')]
                if (self.voice_name and self.voice_name.casefold() in voice.GetDescription().casefold()) or (not self.voice_name and '42a' in languages):
                    selected = voice
                    break
            if selected is None:
                self.stop()
                self.speaker = None
                return False
            self.speaker.Voice = selected
            return self.speaker is not None
        except Exception:
            self.speaker = None
            return False

    def feed_sentence(self, sentence):
        """Phát ngay lập tức câu mới vào hàng đợi âm thanh bất đồng bộ."""
        if not self._ensure_speaker():
            return False
        if not isinstance(sentence, str) or not sentence.strip():
            return False
        try:
            # SVSFlagsAsync (1) | SVSFIsNotXML (16)
            self.speaker.Speak(sentence.strip()[:1000], 1 | 16)
            return True
        except Exception:
            return False

    def wait_done(self, timeout=None):
        """Đợi cho đến khi phát xong hết các câu đã xếp hàng."""
        if not self.speaker:
            return True
        t = timeout or self.timeout
        deadline = time.monotonic() + t
        while not self.speaker.WaitUntilDone(100):
            if time.monotonic() >= deadline:
                return False
        return True

    def stop(self):
        """Ngắt phát âm thanh ngay lập tức."""
        if self.speaker:
            try:
                self.speaker.Speak("", 2)
            except Exception:
                pass


class StreamingSentenceExtractor:
    """Decode complete JSON before speaking, independent of chunk boundaries.

    Waiting for the envelope prevents speaking tool arguments or a partially
    decoded Unicode escape. Sentence playback remains asynchronous.
    """
    def __init__(self, on_sentence_callback):
        self.on_sentence = on_sentence_callback
        self.raw_buffer = ""
        self.emitted_sentences = []
        self.done = False

    def feed(self, chunk):
        import json
        import re
        if self.done or not chunk:
            return
        self.raw_buffer += chunk
        if len(self.raw_buffer) > 100000:
            self.done = True
            return
        try:
            value = json.loads(self.raw_buffer)
        except ValueError:
            return
        self.done = True
        if not isinstance(value, dict) or value.get('type') != 'message' or not isinstance(value.get('content'), str):
            return
        for sentence in re.split(r'(?<=[.!?])\s+|\n+', value['content']):
            if sentence.strip():
                self.on_sentence(sentence.strip())
                self.emitted_sentences.append(sentence.strip())

    def finish(self):
        pass
