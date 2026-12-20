# -*- coding: utf-8 -*-
"""더 자연스러운 목소리 엔진 (설정 → 소리 → 목소리 엔진).

  edge        Microsoft Edge 음성 (기본, 무료, 빠름) — voice.py의 EdgeTTS
  gemini      Google Gemini TTS (무료 등급, 이미 넣은 Gemini 키 사용, 자연스러움, 조금 느림)
  elevenlabs  ElevenLabs Flash v2.5 (가장 자연스럽고 빠름, 무료 월 1만 자)
  typecast    타입캐스트 (한국어 특화, 무료 월 3만 크레딧)

고른 엔진이 실패하면(한도 초과, 인터넷 오류 등) voice.py가 자동으로 Edge로 말함."""
from i18n import _t, _f, is_en  # noqa: E402  (언어: 한국어/English)

import base64
import io
import json
import re
import urllib.error
import urllib.request
import wave

import numpy as np

ENGINES = [
    ("edge", _t('Edge (기본 · 무료 · 빠름)')),
    ("gemini", _t('Gemini (무료 · 자연스러움 · 조금 느림)')),
    ("elevenlabs", _t('ElevenLabs (가장 자연스럽고 빠름 · 무료 월 1만 자)')),
    ("typecast", _t('타입캐스트 (한국어 특화 · 무료 월 3만 크레딧)')),
]

GEMINI_MODELS = ["gemini-3.1-flash-tts-preview", "gemini-2.5-flash-preview-tts"]
GEMINI_VOICES = [
    ("Charon", _t('Charon · 남성 · 차분하고 또렷함 (추천)')), ("Orus", _t('Orus · 남성 · 단단함')),
    ("Fenrir", _t('Fenrir · 남성 · 힘 있음')), ("Puck", _t('Puck · 남성 · 밝음')), ("Algieba", _t('Algieba · 남성 · 부드러움')),
    ("Kore", _t('Kore · 여성 · 단단함')), ("Aoede", _t('Aoede · 여성 · 산뜻함')), ("Leda", _t('Leda · 여성 · 젊음')),
    ("Zephyr", _t('Zephyr · 여성 · 밝음')),
]
GEMINI_STYLE = _t('실제 레이스 팀 무전처럼, 침착하고 또렷하게, 조금 빠른 속도로 말해:')

ELEVEN_MODEL = "eleven_flash_v2_5"
ELEVEN_DEFAULT_VOICE = "JBFqnCBsd6RMkjVDRZzb"
TYPECAST_MODEL = "ssfm-v30"
TYPECAST_DEFAULT_VOICE = "tc_60e5426de8b95f1d3000d7b5"


class TTSError(RuntimeError):
    pass


def _post(url, headers, body, timeout=10):
    req = urllib.request.Request(url, data=json.dumps(body).encode("utf-8"),
                                 headers=dict({"Content-Type": "application/json"}, **headers), method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read(), r.headers.get("Content-Type", "")
    except urllib.error.HTTPError as e:
        detail = e.read()[:300].decode("utf-8", "replace")
        raise TTSError(f"HTTP {e.code}: {detail}") from None
    except Exception as e:
        raise TTSError(str(e)) from None


def _get(url, headers, timeout=10):
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raise TTSError(f"HTTP {e.code}: {e.read()[:200].decode('utf-8', 'replace')}") from None
    except Exception as e:
        raise TTSError(str(e)) from None


def _pcm16(data, sr):
    a = np.frombuffer(data, dtype="<i2").astype(np.float32) / 32768.0
    return a, sr


def _wav(data):
    with wave.open(io.BytesIO(data), "rb") as w:
        sr, ch, width = w.getframerate(), w.getnchannels(), w.getsampwidth()
        raw = w.readframes(w.getnframes())
    if width != 2:
        raise TTSError(_f('지원 안 하는 WAV 형식 ({0}bit)', width * 8))
    a = np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768.0
    if ch > 1:
        a = a.reshape(-1, ch).mean(axis=1)
    return a, sr


class CloudTTS:
    def __init__(self):
        self.cache = {}
        self._gemini_model_ok = None

    KEYS = {"gemini": ("gemini_api_key", _t('Gemini 키가 없어요 (설정 → AI 키 탭의 Gemini 칸)')),
            "elevenlabs": ("elevenlabs_api_key", _t('ElevenLabs 키가 없어요 (설정 → 소리 → 목소리 엔진)')),
            "typecast": ("typecast_api_key", _t('타입캐스트 키가 없어요 (설정 → 소리 → 목소리 엔진)'))}

    @classmethod
    def missing_key(cls, c):
        """고른 엔진에 필요한 키가 없으면 안내 문구, 있으면 None (인터넷 안 씀)."""
        engine = c.get("voice_engine", "edge")
        k = cls.KEYS.get(engine)
        if k and not (c.get(k[0]) or "").strip():
            return k[1]
        return None

    def synth(self, text, c):
        engine = c.get("voice_engine", "edge")
        key = (engine, text, c.get("gemini_voice"), c.get("elevenlabs_voice_id"), c.get("typecast_voice_id"),
               c.get("edge_rate"))
        if key in self.cache:
            return self.cache[key]
        fn = {"gemini": self._gemini, "elevenlabs": self._eleven, "typecast": self._typecast}.get(engine)
        if fn is None:
            raise TTSError(_f('모르는 엔진: {0}', engine))
        audio = fn(text, c)
        if len(self.cache) < 200:
            self.cache[key] = audio
        return audio

    # ------------------------------------------------------------ Gemini
    def _gemini(self, text, c):
        key = c.get("gemini_api_key")
        if not key:
            raise TTSError(_t('Gemini 키가 없음 (설정 → AI 키)'))
        voice = c.get("gemini_voice") or "Charon"
        style = c.get("gemini_style") or GEMINI_STYLE
        models = [self._gemini_model_ok] if self._gemini_model_ok else list(GEMINI_MODELS)
        last = None
        for model in models:
            body = {"contents": [{"parts": [{"text": f"{style} {text}"}]}],
                    "generationConfig": {"responseModalities": ["AUDIO"],
                                         "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}}}}
            try:
                raw, _ = _post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                               {"x-goog-api-key": key}, body, timeout=15)
            except TTSError as e:
                last = e
                if "404" in str(e) or "not found" in str(e).lower():
                    continue                        # 이 모델이 없음 → 다음 모델
                raise
            data = json.loads(raw.decode("utf-8"))
            for part in (((data.get("candidates") or [{}])[0].get("content") or {}).get("parts") or []):
                inline = part.get("inlineData") or part.get("inline_data")
                if inline and inline.get("data"):
                    audio = base64.b64decode(inline["data"])
                    self._gemini_model_ok = model
                    mime = inline.get("mimeType") or inline.get("mime_type") or ""
                    if audio[:4] == b"RIFF":
                        return _wav(audio)
                    m = re.search(r"rate=(\d+)", mime)
                    return _pcm16(audio, int(m.group(1)) if m else 24000)
            raise TTSError(_t('Gemini가 소리를 안 돌려줌'))
        raise last or TTSError(_t('Gemini TTS 모델을 못 찾음'))

    # ------------------------------------------------------------ ElevenLabs
    def _eleven(self, text, c):
        key = c.get("elevenlabs_api_key")
        if not key:
            raise TTSError(_t('ElevenLabs 키가 없음 (설정 → 소리)'))
        voice = c.get("elevenlabs_voice_id") or ELEVEN_DEFAULT_VOICE
        body = {"text": text, "model_id": c.get("elevenlabs_model", ELEVEN_MODEL), "language_code": "en" if is_en() else "ko"}
        raw, ctype = _post(f"https://api.elevenlabs.io/v1/text-to-speech/{voice}?output_format=mp3_44100_128",
                           {"xi-api-key": key, "Accept": "audio/mpeg"}, body)
        from voice import decode_mp3
        return decode_mp3(raw)

    # ------------------------------------------------------------ 타입캐스트
    def _typecast(self, text, c):
        key = c.get("typecast_api_key")
        if not key:
            raise TTSError(_t('타입캐스트 키가 없음 (설정 → 소리)'))
        rate = c.get("edge_rate", "+10%")
        try:
            tempo = max(0.5, min(2.0, 1 + int(str(rate).replace("%", "").replace("+", "")) / 100))
        except ValueError:
            tempo = 1.1
        body = {"voice_id": c.get("typecast_voice_id") or TYPECAST_DEFAULT_VOICE, "text": text,
                "model": c.get("typecast_model", TYPECAST_MODEL), "language": "eng" if is_en() else "kor",
                "prompt": {"emotion_type": "preset", "emotion_preset": "normal", "emotion_intensity": 1},
                "output": {"audio_format": "wav", "audio_tempo": round(tempo, 2)}}
        raw, _ = _post("https://api.typecast.ai/v1/text-to-speech", {"X-API-KEY": key}, body)
        return _wav(raw)


# ---------------------------------------------------------------- 목소리 목록 (설정 창)
def list_eleven_voices(key):
    data = _get("https://api.elevenlabs.io/v1/voices", {"xi-api-key": key})
    out = []
    for v in data.get("voices", []):
        labels = v.get("labels") or {}
        desc = " · ".join(x for x in (labels.get("gender"), labels.get("accent"), labels.get("description")) if x)
        out.append((v.get("voice_id"), f"{v.get('name')}" + (f" · {desc}" if desc else "")))
    return out


def list_typecast_voices(key):
    data = _get("https://api.typecast.ai/v3/voices", {"X-API-KEY": key})
    items = data if isinstance(data, list) else (data.get("voices") or data.get("items") or data.get("data") or [])
    out = []
    for v in items:
        name = v.get("voice_name")
        if isinstance(name, dict):
            name = name.get("kor") or name.get("eng") or next(iter(name.values()), "")
        models = [m.get("version") if isinstance(m, dict) else m for m in (v.get("models") or [])]
        if models and not any(str(m).startswith(("ssfm-v30", "ssfm-v31")) for m in models):
            continue
        extra = " · ".join(str(x) for x in (v.get("gender"), v.get("age")) if x)
        out.append((v.get("voice_id"), f"{name}" + (f" · {extra}" if extra else "")))
    return out
