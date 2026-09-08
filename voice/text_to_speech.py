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
        return {"success": True, "voices": [
            {"name": voice.GetDescription(), "language": voice.GetAttribute("Language")}
            for voice in _voices(speaker)]}
    except Exception as exc:
        return {"success": False, "error": str(exc)}

def speak(text, *, voice_name=None, timeout=60):
    speaker = None
    try:
        if not isinstance(text, str) or not text.strip():
            return {"success": False, "error": "Không có nội dung để đọc."}
        import comtypes.client
        speaker = comtypes.client.CreateObject("SAPI.SpVoice")
        selected = None
        for voice in _voices(speaker):
            languages = [code.strip().lower() for code in voice.GetAttribute("Language").split(';')]
            if (voice_name and voice_name.casefold() in voice.GetDescription().casefold()) or (not voice_name and '42a' in languages):
                selected = voice
                break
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
