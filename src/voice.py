# -*- coding: utf-8 -*-
"""음성 출력.
- 기본: edge-tts (Microsoft 신경망 음성, 사람에 가까움, 인터넷 필요, 무료)
- 인터넷이 안 되거나 실패하면 자동으로 Windows 내장 음성으로 바꿔서 말함
- radio_effect: 무전기 느낌 효과 (선택)"""
from i18n import _t, _f  # noqa: E402  (언어: 한국어/English)

import asyncio
import queue
import re
import threading
import time

import numpy as np


# ---------------------------------------------------------------- 숫자 읽기
_DIG = _t('영일이삼사오육칠팔구')


def sino(n):
    """정수를 한자어 수로: 49 → 사십구, 105 → 백오, 2350 → 이천삼백오십."""
    n = int(n)
    if n == 0:
        return _t('영')
    out = ""
    for value, unit in ((10000, _t('만')), (1000, _t('천')), (100, _t('백')), (10, _t('십'))):
        q, n = divmod(n, value)
        if q:
            out += ("" if q == 1 else sino(q)) + unit
    if n:
        out += _DIG[n]
    return out


def fix_numbers(text):
    """TTS가 '49번'을 '마흔아홉번'으로 읽는 문제 → 번호·순위·랩은 '사십구번'처럼 한자어로 바꿔서 보냄.
    #49 / 49번 → 사십구번, P4 / 4위 → 사위, 22랩 → 이십이 랩."""
    import re
    t = re.sub(_t('#\\s*(\\d+)(\\s*번)?'), lambda m: _f('{0}번', sino(m.group(1))), text)
    t = re.sub(_t('(?<![\\d.])(\\d+)\\s*번'), lambda m: _f('{0}번', sino(m.group(1))), t)
    t = re.sub(r"(?<![A-Za-z])P(\d+)\b", lambda m: _f('{0}위', sino(m.group(1))), t)
    t = re.sub(_t('(?<![\\d.])(\\d+)\\s*위'), lambda m: _f('{0}위', sino(m.group(1))), t)
    native = {1: _t('한'), 2: _t('두'), 3: _t('세'), 4: _t('네')}          # 한 랩, 두 랩은 그대로가 자연스러움
    t = re.sub(_t('(?<![\\d.])(\\d+)\\s*랩'),
               lambda m: _f('{0} 랩', native.get(int(m.group(1))) or sino(m.group(1))), t)
    return t


# ---------------------------------------------------------------- 쉼 줄이기
def voice_for_lang(v):
    """언어에 맞는 Edge 목소리 (영어인데 한국어 목소리면 영어 기본 목소리로)"""
    from i18n import is_en
    if is_en():
        return v if v and not str(v).startswith("ko-") else "en-US-GuyNeural"
    return v if v and str(v).startswith("ko-") else "ko-KR-InJoonNeural"


def compact_text(text):
    """문장 사이 마침표(. ! ?)를 쉼표로 바꾸고 공백을 정리 → 문장 끝마다 길게 쉬지 않게.
    '16.8초' 같은 소수점은 뒤에 공백이 없어서 그대로 둠. 맨 끝 마침표는 남김."""
    import re
    t = re.sub(r"\s+", " ", text).strip()
    t = re.sub(r"([.!?。])\s+(?=\S)", ", ", t)
    t = re.sub(r",\s*,", ",", t)
    return t


def trim_silence(audio, sr, threshold=0.008, keep_start_s=0.03, keep_end_s=0.25, pad_end_s=0.35):
    """앞쪽 무음만 짧게 자르고, 끝은 넉넉히 남긴 뒤 무음을 덧붙임.
    - 한국어 마지막 글자(예: '~어', '~요')는 소리가 작아서 끝을 바짝 자르면 잘려 들림
    - Windows 오디오 장치는 재생 끝부분 일부를 흘려버리는 경우가 있어서, 끝에 무음을 붙여 실제 말소리가 잘리지 않게 함"""
    loud = np.flatnonzero(np.abs(audio) > threshold)
    if len(loud) == 0:
        return audio
    start = max(loud[0] - int(sr * keep_start_s), 0)
    end = min(loud[-1] + int(sr * keep_end_s), len(audio))
    pad = np.zeros(int(sr * pad_end_s), dtype=np.float32)
    return np.concatenate([audio[start:end].astype(np.float32), pad])


# ---------------------------------------------------------------- 무전 효과
def radio_filter(x, sr):
    """대역 제한(약 300~3400Hz) + 살짝 찌그러짐 + 잡음 → 팀 무전 느낌."""
    def lowpass(sig, fc):
        a = np.exp(-2 * np.pi * fc / sr)
        out = np.empty_like(sig)
        acc = 0.0
        for i, v in enumerate(sig):
            acc = (1 - a) * v + a * acc
            out[i] = acc
        return out
    y = lowpass(x, 3400) - lowpass(x, 300)            # 밴드패스
    y = np.tanh(y * 4.0) / np.tanh(4.0)                # 살짝 찌그러짐
    y = y + np.random.normal(0, 0.006, len(y))         # 잡음
    click = np.sin(2 * np.pi * 1800 * np.arange(int(sr * 0.05)) / sr) * 0.25
    gap = np.zeros(int(sr * 0.04))
    return np.concatenate([click, gap, y, gap, click]).astype(np.float32)


# ---------------------------------------------------------------- edge-tts
class EdgeTTS:
    """목소리·속도·크기는 말할 때마다 설정에서 읽음 (설정 창에서 바꾸면 바로 반영)."""

    def __init__(self):
        import edge_tts  # noqa: F401  (설치 확인)
        self.loop = asyncio.new_event_loop()
        self.cache = {}       # 같은 문장·같은 목소리는 다시 받지 않음 ("박스 박스 박스" 등)

    async def _fetch(self, text, voice, rate, volume):
        import edge_tts
        com = edge_tts.Communicate(text, voice, rate=rate, volume=volume,
                                   connect_timeout=4, receive_timeout=8)
        data = bytearray()
        async for chunk in com.stream():
            if chunk["type"] == "audio":
                data += chunk["data"]
        return bytes(data)

    def synth(self, text, voice="ko-KR-InJoonNeural", rate="+10%", volume="+0%"):
        """문장 → (소리 배열, 샘플레이트)."""
        key = (text, voice, rate, volume)
        if key in self.cache:
            return self.cache[key]
        mp3 = self.loop.run_until_complete(self._fetch(text, voice, rate, volume))
        if not mp3:
            raise RuntimeError(_t('음성 데이터를 못 받음'))
        audio = decode_mp3(mp3)
        if len(self.cache) < 300:
            self.cache[key] = audio
        return audio


def decode_mp3(data):
    import io
    import av
    with av.open(io.BytesIO(data)) as f:
        stream = f.streams.audio[0]
        sr = stream.rate
        chunks = [fr.to_ndarray() for fr in f.decode(stream)]
    pcm = np.concatenate(chunks, axis=1)
    if pcm.dtype != np.float32:
        pcm = pcm.astype(np.float32) / (32768.0 if np.issubdtype(pcm.dtype, np.integer) else 1.0)
    return pcm.mean(axis=0), sr


def play(audio, sr, device=None, gain=1.0):
    """device = 장치 번호(None이면 Windows 기본), gain = 볼륨 배율 (1.0 = 그대로)."""
    import sounddevice as sd
    if gain != 1.0:
        audio = np.clip(audio * gain, -1.0, 1.0).astype(np.float32)
    sd.play(audio, sr, device=device)
    sd.wait()


# ---------------------------------------------------------------- Windows 내장 음성
class SapiTTS:
    def __init__(self, rate, volume):
        import pyttsx3
        self.engine = pyttsx3.init()
        for v in self.engine.getProperty("voices"):
            name = f"{v.id} {v.name}".lower()
            if "korean" in name or "heami" in name or "ko-kr" in name or "ko_kr" in name:
                self.engine.setProperty("voice", v.id)
                break
        self.engine.setProperty("rate", rate)
        self.engine.setProperty("volume", volume)

    def say(self, text):
        self.engine.say(text)
        self.engine.runAndWait()


# ---------------------------------------------------------------- 이모지 제거
_EMOJI = re.compile(
    "["
    "\U0001F000-\U0001FAFF"   # 얼굴·손·사물·국기 등 대부분의 이모지
    "\u2600-\u27BF"           # ☀ ✅ ✈ ❤ 같은 기호
    "\u2B00-\u2BFF"           # ⬆ ⭐ 등
    "\u2300-\u23FF"           # ⌚ ⏱ 등
    "\uFE00-\uFE0F"           # 이모지 모양 선택자
    "\u200D\u20E3"            # 이모지 이어 붙이기·키캡
    "\U000E0020-\U000E007F"   # 태그 문자
    "]+")


def strip_emoji(text):
    """AI 답변 등에서 이모지를 지움 (한글·숫자·문장부호는 그대로)."""
    out = _EMOJI.sub("", text or "")
    return re.sub(r"[ \t]{2,}", " ", out).strip()


# ---------------------------------------------------------------- Voice
class Voice:
    def __init__(self, cfg=None, enabled=True, on_say=None, rate=None, volume=None):
        cfg = cfg or {}
        self.cfg = cfg
        self.q = queue.Queue()
        self.enabled = enabled
        self.muted = False
        self.on_say = on_say
        if enabled:
            threading.Thread(target=self._worker, daemon=True).start()

    def say(self, text, urgent=False):
        text = strip_emoji(text)
        if not text:
            return
        if self.on_say:
            self.on_say(text)
        if self.muted and not urgent:
            print(f"[엔지니어 (음소거)] {text}")
            return
        print(f"[엔지니어] {text}")
        if self.enabled:
            self.q.put((time.time(), text, urgent, None))

    def preview(self, text, settings):
        """설정 창 미리듣기: 저장 전 값(settings)으로 바로 말해 봄."""
        if self.enabled:
            self.q.put((time.time(), text, True, settings))

    def toggle_mute(self):
        self.muted = not self.muted
        return self.muted

    def _worker(self):
        edge = sapi = None
        try:
            edge = EdgeTTS()
            print(f"[음성] edge-tts 사용 ({self.cfg.get('edge_voice', 'ko-KR-InJoonNeural')})")
        except Exception as e:
            print(f"[음성] edge-tts를 못 씀 → Windows 음성 사용: {e}")
        from audio_devices import resolve
        from tts_engines import CloudTTS
        cloud = CloudTTS()
        cloud_fail, cloud_off_until = 0, 0.0
        edge_fail = 0
        edge_off_until = 0.0
        while True:
            t, text, urgent, override = self.q.get()
            if not urgent and time.time() - t > 8:      # 너무 오래된 말은 버림
                continue
            # 밀려 있는 말은 한 번에 이어서 (말 사이 끊김 줄이기). 미리듣기는 따로
            while override is None and not self.q.empty():
                item = self.q.get_nowait()
                if item[3] is not None:
                    self.q.put(item)
                    break
                t2, text2, urgent2, _ = item
                if urgent2 or time.time() - t2 <= 8:
                    text, urgent = f"{text} {text2}", urgent or urgent2
            c = dict(self.cfg, **(override or {}))      # 지금 설정 (설정 창에서 바꾸면 바로 반영)
            from i18n import is_en
            if not is_en():
                text = fix_numbers(text)
                text = re.sub(r"[ㅋ]{2,}", "크크크", text)       # 'ㅋㅋㅋ'는 소리 내서 '크크크'
                text = re.sub(r"[ㅎ]{2,}", "흐흐", text)
            if c.get("tts_compact", True):
                text = compact_text(text)
            device = resolve(c.get("audio_output_device"), "output")
            gain = float(c.get("output_gain", 1.0))

            def out(audio, sr):
                audio = trim_silence(audio, sr)
                if c.get("radio_effect", False):
                    audio = radio_filter(audio, sr)
                    audio = np.concatenate([audio, np.zeros(int(sr * 0.3), dtype=np.float32)])
                play(audio, sr, device, gain)

            # 더 자연스러운 목소리 엔진 (Gemini · ElevenLabs · 타입캐스트). 실패하면 아래 Edge로
            engine = c.get("voice_engine", "edge")
            no_key = cloud.missing_key(c) if engine != "edge" else None
            if no_key:                                   # 키가 없으면 매번 실패하지 말고 바로 Edge로 (안내는 한 번만)
                if no_key != getattr(self, "_no_key_said", None):
                    self._no_key_said = no_key
                    print(f"[음성] {engine} 목소리를 고르셨는데 {no_key} → Edge 목소리로 말해요")
            elif engine != "edge" and (override is not None or time.time() >= cloud_off_until):
                try:
                    t0 = time.time()
                    out(*cloud.synth(text, c))
                    if override is not None:
                        print(f"[음성] {engine} 미리 듣기 ({time.time() - t0:.1f}초 걸림)")
                    cloud_fail = 0
                    continue
                except Exception as e:
                    cloud_fail += 1
                    print(f"[음성] {engine} 실패 → 이번엔 Edge 목소리: {str(e)[:160]}")
                    if cloud_fail >= 3:
                        print(f"[음성] {engine} 3번 연속 실패 → 2분 동안 Edge 목소리 사용")
                        cloud_off_until = time.time() + 120
                        cloud_fail = 0
            use_edge = c.get("tts_engine", "edge") == "edge"
            if edge is not None and use_edge and time.time() >= edge_off_until:
                try:
                    out(*edge.synth(text, voice_for_lang(c.get("edge_voice")),
                                    c.get("edge_rate", "+10%"), c.get("edge_volume", "+0%")))
                    edge_fail = 0
                    continue
                except Exception as e:
                    edge_fail += 1
                    print(f"[음성] edge-tts 실패 ({e}) → 이번엔 Windows 음성")
                    if edge_fail >= 3:
                        print("[음성] 3번 연속 실패 → 1분 동안 Windows 음성만 사용")
                        edge_off_until = time.time() + 60
                        edge_fail = 0
            try:
                # Windows 내장 음성은 소리 장치를 고를 수 없어서 Windows 기본 장치로 나옴
                if sapi is None:
                    sapi = SapiTTS(c.get("voice_rate", 190), c.get("voice_volume", 1.0))
                sapi.say(text)
            except Exception as e:
                print(f"[음성] 오류: {e}")
