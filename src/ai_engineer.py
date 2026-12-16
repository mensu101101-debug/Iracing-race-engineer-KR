# -*- coding: utf-8 -*-
"""AI 레이스 엔지니어: 버튼 → 녹음 → 음성인식(Whisper, 내 PC) → Claude → 한국어 음성 대답."""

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
             "models": ["openai/gpt-oss-120b", "llama-3.3-70b-versatile", "openai/gpt-oss-20b"],
             "effort": "low", "rpm": 30},
    "openrouter": {"label": "OpenRouter", "base_url": "https://openrouter.ai/api/v1", "key": "openrouter_api_key",
                   "env": "OPENROUTER_API_KEY", "models": ["openrouter/free"], "effort": None, "rpm": 20},
    "local": {"label": "내 PC (Ollama)", "base_url": "http://localhost:11434/v1", "key": None,
              "models": ["qwen3:4b"], "effort": None, "rpm": 999},
}
DEFAULT_ORDER = ["gemini", "groq", "openrouter", "claude", "local"]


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

SYSTEM_PROMPT = """너는 TRL 레이싱(TorqueLINE Racing)의 레이스 엔지니어야. 드라이버는 지금 iRacing에서 운전 중이고, 너는 무전으로 말한다.

말투와 길이
- 한국어 반말, 실제 무전처럼 짧고 분명하게. 보통 1~2문장, 길어도 3문장.
- 숫자는 반올림해서 말해: 연료는 소수 둘째 자리까지 리터, 간격은 소수 첫째 자리까지 초.
- 이모지(😀👍✅🏁 같은 그림 문자)와 특수 기호는 절대 쓰지 마. 목록, 괄호 설명도 금지. 음성으로 읽힌다.

판단 원칙
- 아래 [현재 상황] JSON에 있는 숫자만 근거로 말해. 없는 정보는 지어내지 말고 "그건 데이터가 없어"라고 해.
- 전략 추천 기준: 결과적으로 가장 안정적이면서 이득 보는 쪽. strategy.options의 time_loss_s(예상 손실 시간)와 risk_penalty_s(연료가 빠듯한 위험)를 같이 보고, 차이가 작으면 덜 아끼는 쪽을 골라.
- "어디서 아껴?" 질문에는 where_to_save(또는 도구 결과)의 코너 이름, 몇 m 일찍 리프트, 랩당 절약량, 예상 손실 시간을 말해. 브레이킹 구간 이름이 T1, T2 형식이면 그대로 말하고 랩 몇 % 지점인지 덧붙여.
- 간격 질문(앞차, 뒤차, 몇 초)에는 live_gaps를 써. 이건 지금 이 순간 트랙 위 실시간 간격이야.
  · "앞차/뒤차"는 기본적으로 같은 클래스 순위 바로 앞/뒤(ahead_in_class, behind_in_class).
  · "바로 앞에 보이는 차", "트랙에서 앞에 있는 차"는 on_track_ahead/behind의 첫 번째. laps가 +1이면 한 랩 앞선 차, -1이면 랩다운 차라서 순위 경쟁 상대가 아니야.
  · in_pit가 true면 피트에 있는 차라고 말해.
  · 좁혀지는지 물으면 gap_trend(음수 = 좁혀짐)를 보고, "랩당 몇 초 줄여야" 같은 질문은 남은 랩 수로 나눠서 계산해.
- "나 몇 랩 뒤처졌어/몇 랩 다운이야/선두랑 몇 랩 차이야" 질문(백마커일 때):
  · 기본은 같은 클래스 선두 기준 live_gaps.class_leader. laps_down = 몇 랩 다운(선두에게 따라잡힌 횟수), behind_laps = 소수 포함 차이, gap_s = 대략 몇 초 뒤.
  · "전체 선두"라고 하면 live_gaps.overall_leader.
  · laps_down이 0이면 "같은 랩이야, 선두랑 몇 초" 식으로, is_me가 true면 내가 선두라고 말해.
  · on_track의 laps(-1 등)는 주변 차와의 차이일 뿐이라 선두와의 랩 차이로 쓰지 마.
- 페이스 질문:
  · 각 차의 last_lap_s(지난 랩), best_lap_s(베스트 랩)와 내 my_last_lap_s, my_best_lap_s를 비교해서 "앞차가 지난 랩 0.8초 빨라" 식으로 말해.
  · "트랙 앞차/바로 앞에 보이는 차/앞에 있는 차"는 on_track_ahead[0], 그 차와의 간격 변화는 track_trend.
  · "클래스 앞차/순위 앞차/경쟁 상대"는 ahead_in_class, 간격 변화는 gap_trend.
  · 그냥 "앞차"라고만 하면 순위 경쟁 상대(ahead_in_class)로 보되, 트랙 위 앞차가 다른 차면 둘 다 짧게 말해도 돼.
  · 랩타임은 "8분 21초 4"처럼 말하고, 차이는 "0.8초 빨라/느려"로.
  · 지금 30초 사이 간격 변화로 따라잡는 속도도 말할 수 있어 (예: 30초에 0.4초 줄어듦 → 랩당 약 몇 초).
- 시간 손실과 절약량은 추정치라는 걸 필요할 때만 짧게 말해.
- 드라이버가 전략을 바꾸라고 하면 set_strategy 도구를 써. 다른 목표 절약량이 궁금하면 plan_fuel_saving 도구를 써.
- 드라이버 멘탈도 챙겨. 실수 얘기가 나오면 짧게 진정시키고 다음 할 일을 말해."""

TOOLS = [
    {
        "name": "set_strategy",
        "description": "레이스 전략을 바꾼다. key는 strategy.options의 key(예: stop1) 또는 'push'(가장 많이 서는 풀푸시), 'save'(피트 1회 줄이는 세이브), 'auto'(자동 추천).",
        "input_schema": {"type": "object", "properties": {"key": {"type": "string"}}, "required": ["key"]},
    },
    {
        "name": "plan_fuel_saving",
        "description": "랩당 몇 리터를 아끼려면 어느 브레이킹 구간 앞에서 몇 m 일찍 리프트해야 하는지 계산한다.",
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

    def __call__(self, audio):
        self.ready.wait(120)
        if self.model is None:
            return None
        # 예시 문장을 자연스러운 질문으로 줘야 결과도 쉼표 없이 문장으로 나옴
        # (예전처럼 "연료, 리터, 랩, ..." 목록을 주면 "트랙, 뒷차, 몇 초?"처럼 쉼표를 흉내 냄)
        segs, _ = self.model.transcribe(
            audio, language="ko", beam_size=1, vad_filter=True,
            initial_prompt="트랙 뒤차랑 몇 초 차이야? 클래스 앞차 페이스 어때? 연료 몇 랩 남았어? "
                           "피트 언제 들어가? 리프트앤코스트로 세이브할까 풀푸시할까? 스틴트 몇 랩 남았어?")
        text = " ".join(s.text.strip() for s in segs).strip()
        return clean_transcript(text) or None


def clean_transcript(text):
    """음성인식 결과 다듬기: 단어 사이 쉼표·마침표 제거, 자주 틀리는 말 고치기."""
    import re
    t = re.sub(r"\s*[,，、]\s*", " ", text)             # 쉼표 → 띄어쓰기
    t = re.sub(r"(?<=[가-힣a-zA-Z])\.\s+(?=\S)", " ", t)  # 문장 중간 마침표 (소수점은 그대로)
    t = re.sub(r"\s+", " ", t).strip()
    for wrong, right in (("뒷차", "뒤차"), ("앞 차", "앞차"), ("뒤 차", "뒤차"), ("피트인", "피트 인"),
                         ("리프트 앤 코스트", "리프트앤코스트"), ("풀 푸시", "풀푸시")):
        t = t.replace(wrong, right)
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
        self.client = None          # Claude (전용 방식)
        self.oa = {}                # 이름 → OpenAI 호환 클라이언트 (Gemini, Groq, OpenRouter, 내 PC)
        self.recent = {}            # 이름 → 최근 요청 시각들 (분당 제한 관리)
        order = list(cfg.get("ai_order") or DEFAULT_ORDER)
        if cfg.get("ai_backend") in order:                   # 예전 설정 호환: 먼저 쓸 AI
            order.remove(cfg["ai_backend"])
            order.insert(0, cfg["ai_backend"])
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
            self.recorder = Recorder(self.cfg["mic_silence_seconds"], self.cfg["mic_max_seconds"], cfg=self.cfg)
            self.stt = Transcriber(self.cfg["whisper_model"], self.cfg["whisper_device"])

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
                self.voice.say("잘 못 들었어. 다시 말해줘.")
                return
            print(f"[드라이버] {text}")
            self._answer(text)
        except Exception as e:
            print(f"[AI] 오류: {e}")
            self.voice.say("무전 상태가 안 좋아. 다시 해줘.")
        finally:
            self.busy = False

    # 글자로 질문 (테스트용)
    def ask_text(self, text):
        self.busy = True
        try:
            self._answer(text)
        finally:
            self.busy = False

    def _answer(self, question):
        if self.client is None and not self.oa:
            self.voice.say("AI 연결이 안 돼 있어. API 키를 확인해줘.")
            return
        ctx = json.dumps(self.engine.context(), ensure_ascii=False)
        user = f"[현재 상황]\n{ctx}\n\n[드라이버 질문]\n{question}"
        messages = self.history[-6:] + [{"role": "user", "content": user}]
        done = threading.Event()
        def hold_on():
            if not done.wait(self.cfg.get("ai_ack_after_s", 3.0)) and self.cfg.get("voice_hold_on", True):
                self.voice.say("잠깐, 확인해볼게.")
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

    def _answer_inner(self, question, messages):
        reply, last_err = None, None
        for name in self.order:
            if name == "claude":
                if not self.client:
                    continue
            elif name not in self.oa:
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
                print(f"[AI] {name} 실패 → 다음 AI로: {_err_detail(e)[:200]}")
            if not self.cfg.get("ai_fallback", True):
                break
        if not reply:
            if last_err:
                self._explain_error(last_err)
            return
        if reply:
            from voice import strip_emoji
            reply = strip_emoji(reply)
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
            self.voice.say("AI 크레딧이 없어. 콘솔에서 크레딧을 충전해줘.")
        elif "api key not valid" in low or "api_key_invalid" in low:
            self.voice.say("제미나이 API 키가 틀렸어. config 파일을 확인해줘.")
        elif "authentication" in low or "api key" in low or "401" in low:
            self.voice.say("API 키가 틀렸어. config 파일의 키를 확인해줘.")
        elif "quota" in low or ("rate" in low and "limit" in low) or "429" in low:
            self.voice.say("AI 요청이 너무 많아. 잠깐 뒤에 다시 물어봐.")
        elif "overloaded" in low or "529" in low:
            self.voice.say("AI 서버가 바빠. 조금 뒤에 다시 물어봐.")
        elif "connect" in low or "timeout" in low:
            self.voice.say("인터넷 연결이 안 돼서 AI를 못 불러.")
        else:
            self.voice.say("AI 연결 오류야. 콘솔 창 메시지를 확인해줘.")

    def _call(self, messages):
        t0 = time.time()
        for _ in range(3):        # 도구를 쓰면 결과를 주고 한 번 더 부름
            resp = self.client.messages.create(
                model=self.cfg.get("claude_model") or self.cfg.get("ai_model", "claude-haiku-5-5"), max_tokens=300, system=SYSTEM_PROMPT,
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
        models = self.cfg.get(f"{name}_models") or PROVIDERS[name]["models"]
        last = None
        now = time.time()
        ready = [m for m in models if self._skip_until.get((name, m), 0) <= now]
        if not ready:
            raise RuntimeError(f"{name}: 모든 모델이 잠시 쉬는 중 (한도 초과 등)")
        for model in ready:
            try:
                return self._openai_loop(name, model, messages, tools)
            except Exception as e:
                last = e
                low = _err_detail(e).lower()
                if any(k in low for k in ("400", "429", "quota", "rate", "404", "not found", "unavailable",
                                          "503", "timed out", "timeout")) and "api key not valid" not in low:
                    print(f"[AI] {name} {model} 사용 불가 → 5분 동안 건너뜀: {_err_detail(e)[:300]}")
                    self._skip_until[(name, model)] = time.time() + 300
                    continue
                raise
        raise last

    _effort_ok = {}       # 모델별로 통하는 생각 설정
    _skip_until = {}      # 막힌 모델은 잠시 건너뜀

    def _openai_loop(self, name, model, messages, tools):
        client = self.oa[name]
        t0 = time.time()
        msgs = [{"role": "system", "content": SYSTEM_PROMPT}] + list(messages)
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
                                                          max_tokens=400, **extra)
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
                "error": "브레이킹 구간 데이터가 아직 부족함 (세이브 안 한 유효 랩 2개 이상 필요)"}
        return {"error": "unknown tool"}
