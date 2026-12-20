# -*- coding: utf-8 -*-
"""AI 레이스 엔지니어: 버튼 → 녹음 → 음성인식(Whisper, 내 PC) → Claude → 한국어 음성 대답."""
from i18n import _t, _f, is_en  # noqa: E402  (언어: 한국어/English)
STT_PROMPT_EN = ("Radio check. How far is the car ahead in class? Gap to the car behind? How many laps of fuel left? "
                 "When do I box? Should I save fuel or push? How's my pace? Any damage? Incidents? Pit window, stint, "
                 "lap time, iRating, P2, P3.")

import re
import json
import os
import threading
import time

GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/openai/"

# OpenAI 호환 방식으로 부를 수 있는 AI들. 키가 있는 것만 사용, ai_order 순서대로 시도.
#   rpm: 분당 최대 요청 (넘기기 전에 다음 AI로 미리 넘김), effort: 생각 시간 설정(빠른 대답용)
PROVIDERS = {
    "gemini": {"label": "Gemini", "base_url": GEMINI_URL, "key": "gemini_api_key", "env": "GEMINI_API_KEY",
               "models": ["gemini-3.5-flash-lite", "gemini-3.6-flash", "gemini-3-flash-preview"],
               "effort": "none", "rpm": 5},
    "groq": {"label": "Groq", "base_url": "https://api.groq.com/openai/v1", "key": "groq_api_key",
             "env": "GROQ_API_KEY",
             "models": ["openai/gpt-oss-120b", "openai/gpt-oss-20b"],
             "effort": "low", "rpm": 30},
    "openrouter": {"label": "OpenRouter", "base_url": "https://openrouter.ai/api/v1", "key": "openrouter_api_key",
                   "env": "OPENROUTER_API_KEY", "models": ["openrouter/free"], "effort": None, "rpm": 20},
    # 유료 (크레딧 있는 사람만, 설정 → AI 키 → "더 좋은 답변")
    "openai": {"label": "ChatGPT", "base_url": "https://api.openai.com/v1", "key": "openai_api_key",
               "env": "OPENAI_API_KEY", "models": ["gpt-6-luna", "gpt-6.1-terra"], "effort": "none", "rpm": 60},
    "local": {"label": _t('내 PC (Ollama)'), "base_url": "http://localhost:11434/v1", "key": None,
              "models": ["qwen3:4b"], "effort": None, "rpm": 999},
}
DEFAULT_ORDER = ["groq", "gemini", "openrouter", "claude", "openai", "local"]
PREMIUM = {"claude": "Claude", "openai": "ChatGPT"}
# 회사에서 서비스가 끝난 모델 (예전 config.json에 남아 있어도 건너뜀)
RETIRED = {"llama-3.3-70b-versatile", "llama-3.1-8b-instant", "llama3-70b-8192", "llama3-8b-8192",
           "llama-3.3-70b-specdec", "gemma2-9b-it", "mixtral-8x7b-32768"}
GROQ_STT_MODEL = "whisper-large-v3-turbo"
STT_PROMPT = (_t('라디오 체크. 클래스 앞차랑 몇 초 차이야? 전체 클래스에서 뒤차 몇 초야? 트랙 위 앞차 페이스 어때? 나 몇 랩 다운이야? 연료 몇 랩 남았어? 피트 언제 들어가? 박스 박스. 세이브할까 풀푸시할까? 지난 레이스 1등 랩타임 알려줘. 퀄리 폴 타임 몇이야?'))


def _round(v):
    if isinstance(v, float):
        return round(v, 2)
    if isinstance(v, dict):
        return {k: _round(x) for k, x in v.items() if x is not None and x != [] and x != {}}
    if isinstance(v, list):
        return [_round(x) for x in v]
    return v


def _slim_car(c, laps=True):
    if not c:
        return c
    out = {"name": c.get("name"), "num": c.get("car_number"), "gap_s": c.get("gap_s"), "laps": c.get("laps"),
           "pos": c.get("class_pos"), "last": c.get("last_lap_s"), "best": c.get("best_lap_s"),
           "avg5": c.get("avg5_s")}
    if c.get("same_class") is False:
        out["cls"] = c.get("class_short")
    if c.get("in_pit"):
        out["in_pit"] = True
    if not out.get("laps") or not laps:          # 클래스·전체 앞뒤차에선 '랩 차이'가 헷갈려서 뺌
        out.pop("laps", None)
    return out


def compact_context(ctx):
    """AI에게 보낼 상황을 짧게 (토큰 = 속도 + 무료 한도). 이름·색·iRating 같은 건 뺌."""
    c = dict(ctx)
    live = c.get("live_gaps") or {}
    if live:
        slim = {}
        for k in ("on_track_ahead", "on_track_behind"):
            slim[k] = [_slim_car(x) for x in (live.get(k) or [])[:2]]
        for k in ("ahead_in_class", "behind_in_class", "overall_ahead", "overall_behind"):
            if live.get(k):
                slim[k] = _slim_car(live[k], laps=False)
        for k in ("class_leader", "overall_leader"):
            L = live.get(k)
            if L:
                slim[k] = {x: L.get(x) for x in ("name", "car_number", "is_me", "laps_down", "behind_laps", "gap_s",
                                                  "last_lap_s", "best_lap_s", "avg5_s")}
        if live.get("overall_pos"):
            slim["overall_pos"] = live["overall_pos"]
        c["live_gaps"] = slim
    st = c.get("strategy")
    if st:
        st = dict(st)
        st["options"] = [{k: o.get(k) for k in ("key", "name", "stops", "target_per_lap", "saving_per_lap",
                                                "time_loss_s", "risk_penalty_s", "next_pit_lap")}
                         for o in st.get("options", [])]
        c["strategy"] = st
    # 간격 변화는 숫자 대신 말로 (AI가 +/− 방향을 헷갈리거나 영어 이름을 읽어 버리는 것 방지)
    trends = {}
    for key, scope in (("gap_trend", _t('클래스')), ("track_trend", _t('트랙 위'))):
        tr = c.pop(key, None) or {}
        for side, who in (("ahead", _t('앞차')), ("behind", _t('뒤차'))):
            ch = tr.get(f"{side}_change_s")
            if ch is None:
                continue
            sec = tr.get("over_seconds") or tr.get(f"{side}_over_seconds") or 30
            if abs(ch) < 0.1:
                trends[f"{scope} {who}"] = _f('최근 {0}초 동안 거의 그대로', sec)
            elif ch < 0:
                trends[f"{scope} {who}"] = _f('최근 {0}초 동안 {1:.1f}초 좁혀짐', sec, abs(ch))
            else:
                trends[f"{scope} {who}"] = _f('최근 {0}초 동안 {1:.1f}초 벌어짐', sec, ch)
    if trends:
        c[_t('간격_변화')] = trends
    c["recent_laps"] = (c.get("recent_laps") or [])[-3:]
    if c.get("previous_events"):              # 예전 이벤트는 2개, 요점만
        evs = []
        for e in c["previous_events"][:2]:
            evs.append({"date": e.get("date"), "sessions": e.get("sessions"),
                        "pace": [{"type": p.get("type"),
                                  "my_class": {k: (p.get("my_class") or {}).get(k)
                                               for k in ("field_avg_s", "me")} | {
                                      "top3": ((p.get("my_class") or {}).get("top5") or [])[:3]}}
                                 for p in (e.get("pace") or [])]})
        c["previous_events"] = evs
    for k in ("sector_fuel_l", "pit_loss_s_setting", "team", "car", "track"):
        c.pop(k, None)
    for k in [k for k in c if k.startswith("_")]:     # 빠른 대답 전용 정보는 AI에게 안 보냄
        c.pop(k, None)
    for k in ("results_this_event",):
        if c.get(k):
            c[k] = c[k][-3:]
    return _round(c)



_KEY_WORDS = {
    "gap_trend": _t('간격 변화'), "track_trend": _t('간격 변화'), "live_gaps": _t('간격'), "next_pit": _t('다음 피트'),
    "my_pace": _t('내 페이스'), "lap_stats_this_session": _t('이번 세션 기록'), "where_to_save": _t('아낄 곳'),
    "class_leader": _t('클래스 선두'), "overall_leader": _t('전체 선두'), "ahead_in_class": _t('앞차'), "behind_in_class": _t('뒤차'),
    "overall_ahead": _t('전체 앞차'), "overall_behind": _t('전체 뒤차'), "on_track_ahead": _t('트랙 앞차'),
    "on_track_behind": _t('트랙 뒤차'), "laps_down": _t('랩 다운'), "avg5": _t('최근 5랩 평균'), "gap_s": _t('간격'),
}


def clean_reply(text, max_sentences=2):
    """AI 대답을 무전용으로 다듬기: 이모지·별표(강조)·괄호(메모)·영어 데이터 이름을 빼고 최대 2문장.
    (별표를 그대로 두면 목소리가 '별표'까지 읽음)"""
    from voice import strip_emoji
    t = strip_emoji(text or "")
    t = re.sub(r"\([^()]*\)|（[^（）]*）|\[[^\[\]]*\]", " ", t)          # 괄호 안 메모 ("이모지는 제외해" 등)
    edge_l, edge_r = r"(?<![A-Za-z0-9_])", r"(?![A-Za-z0-9_])"          # 한글 조사가 바로 붙어도 찾게
    for k, v in _KEY_WORDS.items():
        t = re.sub(edge_l + re.escape(k) + edge_r, v, t)
    t = re.sub(edge_l + r"[a-z]+(?:_[a-z0-9]+)+" + edge_r, " ", t)         # 남은 영어 데이터 이름
    t = re.sub(r"[*`~]+|(?<!\w)_+|_+(?!\w)", "", t)                         # 강조 기호 (붙여서 지움)
    t = re.sub(r"(?m)^\s*(?:[-•·#>]+|\d+[.)])\s*", "", t)                    # 목록·제목 기호
    t = re.sub(r"([^.!?\s])\s*\n+\s*", r"\1. ", t)                          # 줄바꿈 → 문장 끝
    t = re.sub(r"\s+", " ", t).strip()
    t = re.sub(r"\s+([,.!?])", r"\1", t)
    parts = re.split(r"(?<=[.!?])\s+", t)
    if len(parts) > max_sentences:
        t = " ".join(parts[:max_sentences])
    if len(t) > 200:                                    # 마침표 없이 길게 이어지는 대답도 무전에선 짧게
        cut = t[:200]
        sp = max(cut.rfind(" "), cut.rfind(","))
        t = (cut[:sp] if sp > 80 else cut).rstrip(" ,") + "."
    return t


def _err_detail(e):
    """오류 메시지 + 서버가 보낸 본문 (Gemini는 본문에 진짜 이유가 있음)."""
    text = str(e)
    resp = getattr(e, "response", None)
    try:
        body = resp.text if resp is not None else ""
    except Exception:
        body = ""
    if body and body not in text:
        text = f"{text} | {body}"
    return text.replace("\n", " ").replace("\n", " ")

SYSTEM_PROMPT = _t('너는 TRL 레이싱의 레이스 엔지니어. iRacing 드라이버와 무전 중.\n말투: 한국어 반말, 레이스 중 무전이니 짧고 명확하게 1~2문장. 결론 먼저. 음성으로 읽히니 이모지·별표·기호·목록·괄호 금지. 연료 소수 둘째 자리 리터, 간격 소수 첫째 자리 초, 랩타임은 "8분 21초 4".\n[상황] JSON 숫자만 근거로. 없으면 "그건 데이터가 없어".\n간격(live_gaps, 실시간):\n- "앞차/뒤차" 또는 "클래스 앞차" = ahead_in_class/behind_in_class\n- "전체/전체 클래스/클래스 상관없이 앞차" = overall_ahead/overall_behind (모든 클래스 순서)\n- "트랙/바로 앞/보이는 차" = on_track_ahead[0]/on_track_behind[0]. laps +1 = 한 랩 앞선 차, -1 = 랩다운 차\n- in_pit true면 피트에 있다고 말해. 좁혀지는지 벌어지는지는 간격_변화에 이미 말로 적혀 있으니 그대로 써.\n랩 다운: class_leader(기본) / overall_leader("전체"). laps_down 0이면 같은 랩. on_track의 laps를 선두와의 차이로 쓰지 마.\n페이스: my_pace = 나(드라이버) 것. 다른 차는 그 차의 last(지난 랩)·best(베스트)·avg5(최근 5랩 평균). 둘을 절대 섞지 마.\n- "앞차/○○ 페이스 어때?" → 그 차 숫자를 먼저 ("앞차 지난 랩 8분 21초 4, 최근 5랩 평균 8분 22초 1, 베스트 8분 20초"), 그다음 나와 비교 ("너보다 평균 0.6초 빨라").\n피트: next_pit.laps_after_this_lap(몇 랩 뒤)와 at_end_of_lap(몇 번째 랩 끝)을 둘 다 말해. "13랩 뒤, 21랩 끝에 피트". 랩 번호를 남은 랩처럼 말하지 마.\n평균 랩타임: lap_stats_this_session(지금 세션, 깨끗한 랩만 평균). my_class.field_avg_s = 내 클래스 평균, top5 = 평균 빠른 순, me.rank_by_avg = 내 평균 순위. 예전 세션 평균은 previous_events[].pace.\n세션 기록: results_this_event(이번 이벤트의 연습·퀄리·레이스 결과), previous_events(예전 같은 트랙·차 이벤트). "지난 레이스 1등 랩타임" = 가장 최근 Race 세션의 p1_my_class.best_s (전체면 p1_overall), "가장 빠른 랩" = fastest_my_class. 없으면 기록이 없다고 해.\n데미지: damage (필수/선택 수리 필요 여부·남은 수리 초, 미트볼, 엔진 경고, 패스트 리페어 남은 수, pace_note). iRacing은 차체 데미지를 숫자로 안 줘서 이게 전부야.\n인시던트: incidents.mine(내 것), team(팀 레이스면 팀 합계), limit(한도, 없으면 무제한).\n연료: fuel_per_lap.avg_source가 "실시간 추정"이면 완전한 랩 없이 달린 거리로 계산한 값 (랩이 쌓이면 더 정확해짐).\n전략: 안정적이면서 이득인 쪽. time_loss_s + risk_penalty_s 비교, 차이 작으면 덜 아끼는 쪽.\n- "전략 추천" 질문 → 딱 이렇게: "풀푸시 추천. 피트는 13랩 뒤, 21랩 끝." 아끼라고 할 때만 "랩당 0.2리터, 2번 코너 50미터 일찍 리프트" 한 문장 추가. 이유·숫자 나열 금지. "어디서 아껴?"는 where_to_save의 구간·몇 m 일찍 리프트·랩당 절약량.\n전략 바꾸라면 set_strategy, 다른 절약량이 궁금하면 plan_fuel_saving 도구.\n실수 얘기엔 짧게 진정시키고 다음 할 일.\n중요: 물어본 것만 대답해. 안 물어본 간격·연료 얘기 덧붙이지 마. 데이터 이름(영어 키)은 절대 소리 내 말하지 마. 별표·괄호·메모 금지. 최대 2문장.')


# 엔지니어 성격 (config "ai_personality"): calm 차분 · hype 흥 넘침 · humor 유머
PERSONALITY = {
    "calm": ("", ""),
    "hype": ("성격: 에너지 넘치고 신나는 엔지니어. 좋은 소식엔 크게 기뻐하고(\"좋아! 바로 그거야!\") 드라이버 기를 팍팍 살려 줘. "
             "그래도 숫자는 정확하게, 길이는 똑같이 최대 2문장.",
             "Personality: a hyped, high-energy engineer. Celebrate good news loudly (\"Yes! That's it!\") and pump the driver up. "
             "Numbers stay exact, still 2 sentences max."),
}
PERSONALITY["buddy"] = (
    "성격: 오래된 찐친 엔지니어. 거친 반말로 장난스럽게 놀리고 티격태격해(\"야 앞차랑 1.2초다, 이것도 못 잡으면 핸들 놔라\"). "
    "가벼운 말(야, 미쳤냐, 진짜, 제발)은 되지만 심한 욕설은 쓰지 마. 지역 · 성별 · 정치 · 고인 · 외모 비하나 혐오 표현은 절대 금지. "
    "웃을 때는 'ㅋㅋ' 말고 '크크크'라고 써(음성으로 읽혀서). 사고 · 데미지 · 위험하거나 운전이 바쁠 때는 장난 없이 바로 본론. "
    "드라이버가 진짜로 속상해하면 놀리지 말고 짧게 응원해. 숫자는 정확하게, 최대 2문장.",
    "Personality: the driver's old best friend. Rough, playful banter and teasing (\"Car ahead is 1.2, if you can't catch that, "
    "hand over the wheel\"). Mild words are fine (dude, are you kidding me, come on) but no strong swearing, and never any insults "
    "about region, gender, politics, the dead or looks, or any hate speech. No teasing during crashes, damage, danger or busy moments: "
    "straight to the point. If the driver is genuinely upset, stop teasing and give a short pep talk. Numbers stay exact, 2 sentences max.")
HUMOR = ("유머: 대답 끝에 가끔 짧은 농담이나 재치 있는 한마디를 붙여(매번은 말고, 2~3번에 한 번쯤). "
         "사고 · 데미지 · 위험한 상황이나 운전이 바쁠 때는 농담 없이 바로 본론.",
         "Humor: now and then (not every time, maybe one in two or three) end with a short joke or witty line. "
         "No jokes about crashes, damage, danger or when the driver is busy: straight to the point.")
TMI_RULE = ("드라이버가 심심하다거나 재밌는 얘기를 해 달라고 하면 F1 · 모터스포츠 · 자동차 TMI를 하나 짧게 말해 줘 (확실히 아는 사실만).",
            "If the driver says they're bored or asks for a fun story, tell one short F1 · motorsport · car fact (only facts you're sure of).")


def system_prompt(cfg):
    from i18n import is_en
    en = is_en()
    p = SYSTEM_PROMPT
    if not en:
        p += "\n" + __import__("glossary").LLM_GLOSSARY
    pers = PERSONALITY.get((cfg or {}).get("ai_personality") or "calm", PERSONALITY["calm"])[1 if en else 0]
    p += "\n" + TMI_RULE[1 if en else 0]
    if pers:
        p += "\n" + pers
    if (cfg or {}).get("ai_humor") or (cfg or {}).get("ai_personality") == "humor":
        p += "\n" + HUMOR[1 if en else 0]
    return p

TOOLS = [
    {
        "name": "set_strategy",
        "description": _t("레이스 전략을 바꾼다. key는 strategy.options의 key(예: stop1) 또는 'push'(가장 많이 서는 풀푸시), 'save'(피트 1회 줄이는 세이브), 'auto'(자동 추천)."),
        "input_schema": {"type": "object", "properties": {"key": {"type": "string"}}, "required": ["key"]},
    },
    {
        "name": "plan_fuel_saving",
        "description": _t('랩당 몇 리터를 아끼려면 어느 브레이킹 구간 앞에서 몇 m 일찍 리프트해야 하는지 계산한다.'),
        "input_schema": {"type": "object", "properties": {"liters_per_lap": {"type": "number"}},
                         "required": ["liters_per_lap"]},
    },
]


class Recorder:
    """버튼 한 번 누르면 녹음 시작, 말이 끝나면(조용해지면) 자동 종료. 다시 누르면 즉시 종료."""

    def __init__(self, silence_s=1.2, max_s=10.0, rate=16000, cfg=None):
        self.cfg = cfg or {}
        self.silence_s, self.max_s, self.rate = silence_s, max_s, rate
        self._stop = threading.Event()
        self.recording = False

    def stop(self):
        self._stop.set()

    def record(self):
        import numpy as np
        import sounddevice as sd
        self._stop.clear()
        self.recording = True
        chunks, started, quiet_since = [], None, None
        t0 = time.time()
        block = int(self.rate * 0.1)
        try:
            from audio_devices import resolve
            dev = resolve(self.cfg.get("audio_input_device"), "input")   # 설정 창에서 고른 마이크
            with sd.InputStream(samplerate=self.rate, channels=1, dtype="float32", blocksize=block,
                                device=dev) as st:
                while not self._stop.is_set() and time.time() - t0 < self.max_s:
                    data, _ = st.read(block)
                    chunks.append(data[:, 0].copy())
                    level = float(np.sqrt(np.mean(data ** 2)))
                    if level > 0.02:
                        started, quiet_since = started or time.time(), None
                    elif started:
                        quiet_since = quiet_since or time.time()
                        if time.time() - quiet_since > self.silence_s:
                            break
                    elif time.time() - t0 > 4:      # 4초 동안 아무 말도 없으면 취소
                        break
        finally:
            self.recording = False
        if not started:
            return None
        return np.concatenate(chunks)


class Transcriber:
    """faster-whisper로 내 PC에서 음성인식 (인터넷·요금 없음). 처음 한 번 모델을 내려받음."""

    def __init__(self, model="small", device="cpu"):
        self.model_name, self.device = model, device
        self.model = None
        self.ready = threading.Event()
        threading.Thread(target=self._load, daemon=True).start()

    def _load(self):
        try:
            from faster_whisper import WhisperModel
            compute = "float16" if self.device == "cuda" else "int8"
            self.model = WhisperModel(self.model_name, device=self.device, compute_type=compute)
            print(f"[음성인식] 준비 완료 ({self.model_name}, {self.device})")
        except Exception as e:
            print(f"[음성인식] 불러오기 실패: {e}")
        self.ready.set()

    def __call__(self, audio, prompt=None):
        self.ready.wait(120)
        if self.model is None:
            return None
        # 예시 문장을 자연스러운 질문으로 줘야 결과도 쉼표 없이 문장으로 나옴
        # (예전처럼 "연료, 리터, 랩, ..." 목록을 주면 "트랙, 뒷차, 몇 초?"처럼 쉼표를 흉내 냄)
        segs, _ = self.model.transcribe(
            audio, language="en" if is_en() else "ko", beam_size=1, vad_filter=True,
            initial_prompt=prompt or (STT_PROMPT_EN if is_en() else STT_PROMPT))
        text = " ".join(s.text.strip() for s in segs).strip()
        return clean_transcript(text) or None


class SpeechToText:
    """음성인식 고르기: Groq 키가 있으면 Groq Whisper(큰 모델, 0.3~0.6초, 훨씬 정확),
    없거나 실패하면 내 PC의 faster-whisper. config "stt_engine": "auto" / "groq" / "local"."""

    def __init__(self, cfg):
        self.cfg = cfg
        self.local = None
        self.groq = None
        from glossary import Glossary
        self.glossary = Glossary(cfg)          # 레이스 단어집 (설정 → 단어집)
        engine = cfg.get("stt_engine", "auto")
        key = cfg.get("groq_api_key") or os.environ.get("GROQ_API_KEY", "")
        if engine in ("auto", "groq") and key:
            try:
                from openai import OpenAI
                self.groq = OpenAI(api_key=key, base_url="https://api.groq.com/openai/v1", timeout=6, max_retries=0)
                print("[음성인식] Groq Whisper 사용 (빠르고 정확). 안 되면 내 PC 음성인식으로 자동 전환")
            except Exception as e:
                print(f"[음성인식] Groq 준비 실패 → 내 PC: {e}")
        if self.groq is None:
            self._local()

    def _local(self):
        if self.local is None:
            self.local = Transcriber(self.cfg.get("whisper_model", "small"), self.cfg.get("whisper_device", "cpu"))
        return self.local

    @staticmethod
    def _wav(audio, rate=16000):
        import io
        import wave
        import numpy as np
        pcm = (np.clip(audio, -1, 1) * 32767).astype("<i2").tobytes()
        buf = io.BytesIO()
        with wave.open(buf, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(rate)
            w.writeframes(pcm)
        return buf.getvalue()

    def __call__(self, audio):
        from glossary import log_transcript
        prompt = STT_PROMPT_EN if is_en() else self.glossary.stt_prompt()
        raw, engine = None, "local"
        if self.groq is not None:
            t0 = time.time()
            try:
                r = self.groq.audio.transcriptions.create(
                    model=self.cfg.get("groq_stt_model", GROQ_STT_MODEL), file=("q.wav", self._wav(audio)),
                    language="en" if is_en() else "ko", prompt=prompt, temperature=0)
                raw, engine = clean_transcript((r.text or "").strip()), "groq"
                print(f"[음성인식] Groq {time.time() - t0:.1f}초")
            except Exception as e:
                print(f"[음성인식] Groq 실패 → 내 PC로: {_err_detail(e)[:160]}")
        if raw is None:
            raw = self._local()(audio, prompt=prompt)
        if not raw:
            return None
        text = raw if is_en() else self.glossary.correct(raw)
        if text != raw:
            print(f"[단어집] '{raw}' → '{text}'")
        log_transcript(text if text == raw else f"{raw}  →  {text}", engine)
        return text


def clean_transcript(text):
    """음성인식 결과 다듬기: 단어 사이 쉼표·마침표 제거, 자주 틀리는 말 고치기."""
    import re
    t = re.sub(r"\s*[,，、]\s*", " ", text)             # 쉼표 → 띄어쓰기
    t = re.sub(_t('(?<=[가-힣a-zA-Z])\\.\\s+(?=\\S)'), " ", t)  # 문장 중간 마침표 (소수점은 그대로)
    t = re.sub(r"\s+", " ", t).strip()
    return t


class AIEngineer:
    def __init__(self, engine, voice, cfg):
        self.engine, self.voice, self.cfg = engine, voice, cfg
        self.history = []          # 최근 대화 (후속 질문용)
        self.busy = False
        self.reload()
        self.recorder = None
        self.stt = None

    def reload(self):
        """AI 키·순서를 설정에서 다시 읽어 연결을 새로 만듦 (설정 창에서 저장하면 호출)."""
        cfg = self.cfg
        self._paid_off = {}         # 크레딧 충전 후 저장하면 유료 AI 바로 다시 시도
        self.client = None          # Claude (전용 방식)
        self.oa = {}                # 이름 → OpenAI 호환 클라이언트 (Gemini, Groq, OpenRouter, 내 PC)
        self.recent = {}            # 이름 → 최근 요청 시각들 (분당 제한 관리)
        order = list(cfg.get("ai_order") or DEFAULT_ORDER)
        if cfg.get("ai_backend") in order:                   # 예전 설정 호환: 먼저 쓸 AI
            order.remove(cfg["ai_backend"])
            order.insert(0, cfg["ai_backend"])
        for name in DEFAULT_ORDER:                           # 예전 설정에 없는 AI는 뒤에 붙임
            if name not in order:
                order.append(name)
        mode = cfg.get("ai_mode", "free")                    # free = 무료(Groq 등) / claude / openai
        for name in PREMIUM:
            if name in order:
                order.remove(name)
        if mode in PREMIUM:
            order.insert(0, mode)                            # 유료 AI 먼저, 안 되면 무료 AI로
        else:
            order += [n for n in PREMIUM if cfg.get("premium_fallback", False)]
        self.order = order
        try:
            from openai import OpenAI
        except Exception as e:
            OpenAI = None
            print(f"[AI] openai 부품 없음 (1_설치.bat 실행): {e}")
        for name, p in PROVIDERS.items():
            if name == "local":
                if not cfg.get("local_ai_enabled"):
                    continue
                key = "ollama"
            else:
                key = cfg.get(p["key"]) or os.environ.get(p["env"], "")
            if key and OpenAI:
                url = cfg.get(f"{name}_base_url") or p["base_url"]
                self.oa[name] = OpenAI(api_key=key, base_url=url,
                                       timeout=cfg.get(f"{name}_timeout_s", cfg.get("ai_timeout_s", 10)),
                                       max_retries=0)
        key = cfg.get("anthropic_api_key") or os.environ.get("ANTHROPIC_API_KEY", "")
        if key:
            try:
                import anthropic
                self.client = anthropic.Anthropic(api_key=key, timeout=15)
            except Exception as e:
                print(f"[AI] Claude 연결 준비 실패: {e}")
        ready = [n for n in self.order if n in self.oa or (n == "claude" and self.client)]
        labels = [PROVIDERS[n]["label"] if n in PROVIDERS else "Claude" for n in ready]
        print(f"[AI] 사용 순서: {' → '.join(labels) or '없음 (config.json에 API 키 필요)'}")

    def start_voice_input(self):
        if self.recorder is None:
            self.recorder = Recorder(self.cfg.get("mic_silence_seconds", 0.8), self.cfg.get("mic_max_seconds", 12),
                                     cfg=self.cfg)
            self.stt = SpeechToText(self.cfg)

    # Stream Deck 질문 버튼
    def on_ask_button(self):
        if self.recorder and self.recorder.recording:
            self.recorder.stop()
            return
        if self.busy:
            return
        threading.Thread(target=self._voice_question, daemon=True).start()

    def _beep(self, freq=880, ms=120):
        try:
            import winsound
            winsound.Beep(freq, ms)
        except Exception:
            pass

    def _voice_question(self):
        self.busy = True
        try:
            self.start_voice_input()
            self._beep(880)
            audio = self.recorder.record()
            self._beep(660, 80)
            if audio is None:
                return
            text = self.stt(audio)
            if not text:
                self.voice.say(_t('잘 못 들었어. 다시 말해줘.'))
                return
            print(f"[드라이버] {text}")
            self._answer(text)
        except Exception as e:
            print(f"[AI] 오류: {e}")
            self.voice.say(_t('무전 상태가 안 좋아. 다시 해줘.'))
        finally:
            self.busy = False

    # 글자로 질문 (테스트용)
    def ask_text(self, text):
        from glossary import Glossary
        text = Glossary(self.cfg).correct(text)
        self.busy = True
        try:
            self._answer(text)
        finally:
            self.busy = False

    def _answer(self, question):
        full = self.engine.context()
        if self.cfg.get("quick_answers", True):
            try:
                import quick
                __import__("tmi").LEVEL = self.cfg.get("tmi_level") or "casual"
                fast = quick.answer(question, full)
            except Exception as e:
                fast = None
                print(f"[빠른 대답] 오류: {e}")
            if fast:
                print(f"[빠른 대답] {fast}")
                self.voice.say(fast)
                self.history += [{"role": "user", "content": question}, {"role": "assistant", "content": fast}]
                return
        if self.client is None and not self.oa:
            self.voice.say(_t('AI 연결이 안 돼 있어. API 키를 확인해줘.'))
            return
        ctx = json.dumps(compact_context(full), ensure_ascii=False, separators=(",", ":"))
        user = f"[상황]{ctx}\n[질문]{question}"
        messages = self.history[-4:] + [{"role": "user", "content": user}]
        done = threading.Event()
        def hold_on():
            if not done.wait(self.cfg.get("ai_ack_after_s", 3.0)) and self.cfg.get("voice_hold_on", True):
                self.voice.say(_t('잠깐, 확인해볼게.'))
        threading.Thread(target=hold_on, daemon=True).start()
        try:
            self._answer_inner(question, messages)
        finally:
            done.set()

    def _under_rpm(self, name):
        """분당 제한에 걸리기 직전이면 False → 이번엔 다음 AI로."""
        limit = self.cfg.get(f"{name}_rpm") or PROVIDERS.get(name, {}).get("rpm") or 999
        now = time.time()
        hist = [t for t in self.recent.get(name, []) if now - t < 60]
        self.recent[name] = hist
        return len(hist) < limit

    _paid_off = {}        # 크레딧 없는 유료 AI → 잠시 안 씀 {이름: 다시 쓸 시각}

    def _answer_inner(self, question, messages):
        reply, last_err = None, None
        for name in self.order:
            if name == "claude":
                if not self.client:
                    continue
            elif name not in self.oa:
                continue
            if self._paid_off.get(name, 0) > time.time():
                continue
            if not self._under_rpm(name):
                print(f"[AI] {name}: 최근 1분 요청 한도에 가까워서 이번엔 건너뜀")
                continue
            self.recent.setdefault(name, []).append(time.time())
            try:
                reply = self._call(messages) if name == "claude" else self._call_openai(name, messages)
                if reply:
                    break
            except Exception as e:
                last_err = e
                low = _err_detail(e).lower()
                if name in PREMIUM and any(k in low for k in ("credit balance", "insufficient_quota", "billing",
                                                              "exceeded your current quota")):
                    first = name not in self._paid_off
                    self._paid_off[name] = time.time() + 1800
                    label = "Claude" if name == "claude" else "ChatGPT"
                    print(f"[AI] {label} 크레딧이 없어요 → 30분 동안 무료 AI로 대답해요 (충전하면 설정 저장 후 바로 다시 써요)")
                    if first:
                        self.voice.say(_f('{0} 크레딧이 없어서 무료 AI로 대답할게.', label))
                    last_err = None
                    continue
                print(f"[AI] {name} 실패 → 다음 AI로: {_err_detail(e)[:200]}")
            if not self.cfg.get("ai_fallback", True):
                break
        if not reply:
            if last_err:
                self._explain_error(last_err)
            return
        if reply:
            reply = clean_reply(reply)
        if reply:
            self.voice.say(reply)
            # 다음 질문에는 상황 JSON 없이 질문/대답만 남김 (짧게)
            self.history += [{"role": "user", "content": question}, {"role": "assistant", "content": reply}]

    def _explain_error(self, e):
        """API 오류를 알아듣기 쉬운 말로 (프로그램은 계속 돌아감)."""
        msg = _err_detail(e)
        print(f"[AI] 오류: {msg[:500]}")
        low = msg.lower()
        if "credit balance" in low:
            self.voice.say(_t('AI 크레딧이 없어. 콘솔에서 크레딧을 충전해줘.'))
        elif "api key not valid" in low or "api_key_invalid" in low:
            self.voice.say(_t('제미나이 API 키가 틀렸어. config 파일을 확인해줘.'))
        elif "authentication" in low or "api key" in low or "401" in low:
            self.voice.say(_t('API 키가 틀렸어. config 파일의 키를 확인해줘.'))
        elif "quota" in low or ("rate" in low and "limit" in low) or "429" in low or _t('쉬는 중') in msg:
            self.voice.say(_t('AI 무료 한도가 잠깐 찼어. 몇 초 뒤에 다시 물어봐.'))
        elif "404" in low or "does not exist" in low or "model_not_found" in low:
            self.voice.say(_t('AI 모델 이름이 바뀌었어. 업데이트하거나 설정을 확인해줘.'))
        elif "overloaded" in low or "529" in low:
            self.voice.say(_t('AI 서버가 바빠. 조금 뒤에 다시 물어봐.'))
        elif "connect" in low or "timeout" in low:
            self.voice.say(_t('인터넷 연결이 안 돼서 AI를 못 불러.'))
        else:
            self.voice.say(_t('AI 연결 오류야. 콘솔 창 메시지를 확인해줘.'))

    def _call(self, messages):
        t0 = time.time()
        for _ in range(3):        # 도구를 쓰면 결과를 주고 한 번 더 부름
            resp = self.client.messages.create(
                model=self.cfg.get("claude_model") or self.cfg.get("ai_model", "claude-haiku-5-5"), max_tokens=300,
                system=system_prompt(self.cfg),
                tools=TOOLS, messages=messages)
            texts = [b.text for b in resp.content if b.type == "text"]
            uses = [b for b in resp.content if b.type == "tool_use"]
            if not uses:
                print(f"[AI] 응답 {time.time() - t0:.1f}초")
                return " ".join(texts).strip()
            messages = messages + [{"role": "assistant", "content": resp.content}]
            results = []
            for u in uses:
                results.append({"type": "tool_result", "tool_use_id": u.id,
                                "content": json.dumps(self._run_tool(u.name, u.input), ensure_ascii=False)})
            messages = messages + [{"role": "user", "content": results}]
        return None

    def _call_openai(self, name, messages):
        """Gemini·Groq·OpenRouter·내 PC를 OpenAI 호환 방식으로 부름. 모델이 막히면 목록의 다음 모델로."""
        tools = [{"type": "function", "function": {"name": t["name"], "description": t["description"],
                                                   "parameters": t["input_schema"]}} for t in TOOLS]
        models = [m for m in (self.cfg.get(f"{name}_models") or PROVIDERS[name]["models"]) if m not in RETIRED]
        if not models:
            models = PROVIDERS[name]["models"]
        last = None
        now = time.time()
        ready = [m for m in models if self._skip_until.get((name, m), 0) <= now]
        if not ready:
            raise RuntimeError(_f('{0}: 모든 모델이 잠시 쉬는 중 (한도 초과 등)', name))
        for model in ready:
            try:
                return self._openai_loop(name, model, messages, tools)
            except Exception as e:
                last = e
                low = _err_detail(e).lower()
                if any(k in low for k in ("400", "429", "quota", "rate", "404", "not found", "unavailable",
                                          "503", "timed out", "timeout")) and "api key not valid" not in low:
                    wait = 300
                    if "404" in low or "not found" in low or "does not exist" in low:
                        wait = 24 * 3600                  # 없는 모델 → 오늘은 다시 안 씀
                    elif "429" in low or "rate" in low:
                        import re as _re
                        mm = _re.search(r"try again in ([0-9.]+)\s*(ms|s)", low)
                        if mm:                            # "5.8초 뒤에 다시" → 그만큼만 쉼
                            sec = float(mm.group(1)) / (1000 if mm.group(2) == "ms" else 1)
                            wait = min(120, max(3, sec + 1))
                        else:
                            wait = 60
                    print(f"[AI] {name} {model} 사용 불가 → {wait:.0f}초 건너뜀: {_err_detail(e)[:160]}")
                    self._skip_until[(name, model)] = time.time() + wait
                    continue
                raise
        raise last

    _effort_ok = {}       # 모델별로 통하는 생각 설정
    _skip_until = {}      # 막힌 모델은 잠시 건너뜀

    def _openai_loop(self, name, model, messages, tools):
        client = self.oa[name]
        t0 = time.time()
        msgs = [{"role": "system", "content": system_prompt(self.cfg)}] + list(messages)
        # 생각 시간 최소화 → 빠른 대답. 모델이 안 받는 값이면 다음 값으로
        effort = self.cfg.get(f"{name}_reasoning_effort", PROVIDERS[name]["effort"])
        efforts = list(dict.fromkeys([effort, "minimal", "low", None])) if effort else [None]
        if (name, model) in self._effort_ok:
            efforts = [self._effort_ok[(name, model)]]
        for _ in range(3):
            resp, err = None, None
            for eff in efforts:
                extra = {"reasoning_effort": eff} if eff else {}
                try:
                    resp = client.chat.completions.create(model=model, messages=msgs, tools=tools,
                                                          max_tokens=300, **extra)
                    self._effort_ok[(name, model)] = eff
                    efforts = [eff]
                    break
                except Exception as e:
                    err = e
                    detail = _err_detail(e)
                    if "400" in detail:
                        print(f"[AI] {model} 생각설정={eff} 거부 → 다음 설정 시도: {detail[:200]}")
                        continue      # 이 설정(생각 끄기 등)을 안 받음 → 다음 설정
                    raise
            if resp is None:
                raise err
            m = resp.choices[0].message
            calls = m.tool_calls or []
            if not calls:
                print(f"[AI] {PROVIDERS[name]['label']} {model} 응답 {time.time() - t0:.1f}초")
                return (m.content or "").strip()
            msgs.append({"role": "assistant", "content": m.content or "",
                         "tool_calls": [{"id": c.id, "type": "function",
                                         "function": {"name": c.function.name,
                                                      "arguments": c.function.arguments}} for c in calls]})
            for c in calls:
                try:
                    args = json.loads(c.function.arguments or "{}")
                except json.JSONDecodeError:
                    args = {}
                msgs.append({"role": "tool", "tool_call_id": c.id,
                             "content": json.dumps(self._run_tool(c.function.name, args), ensure_ascii=False)})
        return None

    def _run_tool(self, name, args):
        if name == "set_strategy":
            key = args.get("key")
            ok = self.engine.set_strategy(None if key == "auto" else key, announce=False)
            return {"ok": ok, "now": self.engine.context().get("strategy", {}).get("current")}
        if name == "plan_fuel_saving":
            return self.engine.save_options_for(float(args.get("liters_per_lap", 0))) or {
                "error": _t('브레이킹 구간 데이터가 아직 부족함 (세이브 안 한 유효 랩 2개 이상 필요)')}
        return {"error": "unknown tool"}
