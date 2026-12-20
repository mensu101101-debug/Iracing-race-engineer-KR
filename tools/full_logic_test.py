# -*- coding: utf-8 -*-
"""모든 기능 점검 (화면 없이 돌아가는 부분).
src를 임시 폴더에 복사해서 돌리므로 진짜 config.json·기록은 안 건드림.
  python tools/full_logic_test.py            (Linux · Windows 둘 다)
문제가 하나라도 있으면 끝에 목록을 보여 주고 1로 끝남."""
import io
import json
import os
import py_compile
import random
import shutil
import socket
import sys
import tempfile
import threading
import time
import traceback
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

REPO = Path(__file__).resolve().parent.parent
WORK = Path(tempfile.mkdtemp(prefix="re_full_"))
shutil.copytree(REPO / "src", WORK / "src", ignore=shutil.ignore_patterns("__pycache__", "data", "config.json"))
for f in ("config.example.json", "corners.json"):
    shutil.copy(REPO / f, WORK / f)
shutil.copytree(REPO / "assets", WORK / "assets")
SRC = WORK / "src"
sys.path.insert(0, str(SRC))
os.chdir(SRC)
for k in ("ANTHROPIC_API_KEY", "GROQ_API_KEY", "GEMINI_API_KEY", "OPENROUTER_API_KEY", "OPENAI_API_KEY"):
    os.environ.pop(k, None)

PROBLEMS = []
NOTES = []


def bad(msg):
    PROBLEMS.append(msg)
    print("  ❌", msg, flush=True)


def ok(msg):
    print("  ✅", msg, flush=True)


def section(name):
    print(f"\n===== {name} =====", flush=True)


def guard(name):
    """with guard('이름'): 안에서 오류가 나면 문제로 기록하고 계속."""
    class G:
        def __enter__(self):
            section(name)

        def __exit__(self, et, ev, tb):
            if et is not None:
                bad(f"{name}: {et.__name__}: {ev}")
                traceback.print_exception(et, ev, tb)
            return True
    return G()


# ------------------------------------------------------------------ 1. 문법
with guard("1. 모든 파일 문법 검사"):
    n = 0
    for p in sorted(SRC.glob("*.py")):
        py_compile.compile(str(p), doraise=True)
        n += 1
    ok(f"{n}개 파일 통과")

# ------------------------------------------------------------------ 2. 설정
with guard("2. 설정 파일 · 예전 설정 이어받기"):
    ex = json.loads((WORK / "config.example.json").read_text(encoding="utf-8"))
    for k in ("groq_api_key", "gemini_api_key", "anthropic_api_key", "openai_api_key"):
        if ex.get(k):
            bad(f"config.example.json에 키 값이 들어 있음: {k}")
    old = {"groq_api_key": "gsk_old", "hotkeys": {"ask": "f13", "strategy_push": "f15", "briefing": "f14"},
           "relative_columns": ["pos", "name", "gap"], "fuel_rows": ["fuel", "laps"], "overlay_alpha": 0.8}
    (SRC / "config.json").write_text(json.dumps(old), encoding="utf-8")
    import main as main_mod
    cfg = main_mod.load_config()
    for k in ("mic_silence_seconds", "mic_max_seconds", "pit_loss_s", "tie_seconds", "panel_port"):
        if k not in cfg:
            bad(f"예전 설정에 기본값이 안 채워짐: {k}")
    if cfg.get("hotkeys_v051"):
        bad("기본값 채우기가 단축키 이전 표시까지 채움")
    cfg = main_mod.migrate_hotkeys(cfg)
    if cfg["hotkeys"].get("ask") != "f5" or "strategy_push" in cfg["hotkeys"]:
        bad(f"단축키 이전 실패: {cfg['hotkeys']}")
    disk = json.loads((SRC / "config.json").read_text(encoding="utf-8"))
    if disk.get("groq_api_key") != "gsk_old":
        bad("단축키 이전하면서 키가 사라짐")
    import ovcfg
    rel = ovcfg.get(cfg, "relative")
    on = [it["id"] for it in rel["content"] if it.get("on")]
    if not ("pos" in on and "name" in on and "gap" in on):
        bad(f"예전 Relative 열 설정이 안 이어짐: {on}")
    fuel_oc = ovcfg.get(cfg, "fuel")
    if fuel_oc.get("opacity") != 80:
        bad(f"예전 투명도가 안 이어짐: {fuel_oc.get('opacity')}")
    for oid in ("fuel", "relative", "radio", "spotter"):
        oc = ovcfg.get(cfg, oid)
        cleaned = ovcfg.clean(oid, {"opacity": 999, "scale": -5, "ahead": 99, "behind": -3, "range_m": 1e9})
        for k, v in cleaned.items():
            if isinstance(v, (int, float)) and abs(v) > 1e6:
                bad(f"ovcfg.clean이 범위를 안 막음: {oid}.{k}={v}")
        for view in ({"connected": False}, {"connected": True, "driving": False, "in_garage": True},
                     {"connected": True, "driving": True, "session_type": "Race"},
                     {"connected": True, "driving": True, "session_type": "Practice"},
                     {"connected": True, "driving": True, "session_type": "Lone Qualify"}):
            ovcfg.should_show(oc, view)
            if "content" in oc:
                ovcfg.visible_items(oc, ovcfg.session_kind(view.get("session_type")))
    if ovcfg.get({}, "relative").get("show_disconnected") is not True:
        bad("Relative 기본값: iRacing 꺼져 있을 때도 보이기가 꺼져 있음")
    sp = ovcfg.get({}, "spotter")
    if sp.get("always_visible") is not True:
        bad("스포터 기본값: 항상 보이기가 꺼져 있음")
    ok("설정 이어받기 · 오버레이 설정 범위 검사 끝")

# ------------------------------------------------------------------ 3. 가짜 AI 서버
FAKE = {"mode": "ok", "calls": 0, "tool_first": True, "last_body": None}


class FakeAI(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _json(self, code, obj):
        b = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        body = json.loads(self.rfile.read(n) or b"{}")
        FAKE["calls"] += 1
        FAKE["last_body"] = body
        mode = FAKE["mode"]
        if mode == "429":
            return self._json(429, {"error": {"message": "Rate limit reached. Please try again in 1.5s",
                                              "type": "rate_limit"}})
        if mode == "401":
            return self._json(401, {"error": {"message": "Invalid API Key", "type": "invalid_request_error"}})
        if mode == "credit":
            return self._json(400, {"type": "error", "error": {"type": "invalid_request_error",
                                    "message": "Your credit balance is too low to access the Anthropic API."}})
        if mode == "slow":
            time.sleep(4)
        msgs = body.get("messages") or []
        if self.path.endswith("/messages"):                      # Anthropic
            has_result = any(isinstance(m.get("content"), list) and any(
                c.get("type") == "tool_result" for c in m["content"]) for m in msgs)
            if FAKE["tool_first"] and not has_result and body.get("tools"):
                content = [{"type": "tool_use", "id": "tu_1", "name": "set_strategy", "input": {"key": "auto"}}]
                stop = "tool_use"
            else:
                content = [{"type": "text", "text": "**풀푸시** 추천해. 다음 피트는 13랩 뒤야. (이모지는 제외)"}]
                stop = "end_turn"
            return self._json(200, {"id": "msg_1", "type": "message", "role": "assistant", "model": body.get("model"),
                                    "content": content, "stop_reason": stop, "stop_sequence": None,
                                    "usage": {"input_tokens": 10, "output_tokens": 10}})
        has_tool = any(m.get("role") == "tool" for m in msgs)
        if FAKE["tool_first"] and not has_tool and body.get("tools"):
            msg = {"role": "assistant", "content": None, "tool_calls": [{
                "id": "call_1", "type": "function",
                "function": {"name": "plan_fuel_saving", "arguments": json.dumps({"liters_per_lap": 0.2})}}]}
            fr = "tool_calls"
        else:
            msg = {"role": "assistant", "content": "## 전략\n* **풀푸시** 추천.\n* 피트는 13랩 뒤. 😀 연료는 충분해. 걱정 마. 더 할 말 있어."}
            fr = "stop"
        return self._json(200, {"id": "c1", "object": "chat.completion", "created": 1, "model": body.get("model"),
                                "choices": [{"index": 0, "message": msg, "finish_reason": fr}],
                                "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}})


ai_srv = ThreadingHTTPServer(("127.0.0.1", 0), FakeAI)
threading.Thread(target=ai_srv.serve_forever, daemon=True).start()
AI_URL = f"http://127.0.0.1:{ai_srv.server_address[1]}"

# ------------------------------------------------------------------ 4. 가짜 레이스 전체
SAID = []
import voice as voice_mod
import telemetry
import engine as engine_mod
import ai_engineer
import quick
import hazard

real_time = time.time
CLOCK = [real_time()]


def FAST_MODS():
    out = []
    for name in ("telemetry", "engine", "hazard", "fuel", "lapstats", "spotter", "relative", "strategy"):
        m = sys.modules.get(name)
        if m is not None and hasattr(m, "time"):
            out.append(m)
    return out


class Clock:
    """엔진·가짜 레이스가 쓰는 시계만 빨리 돌림 (네트워크·스레드는 진짜 시계)."""
    def time(self):
        return CLOCK[0]

    def __getattr__(self, k):
        return getattr(time, k)


QUESTIONS = ["라디오 체크", "전략 어떻게 할까?", "앞차랑 몇 초야?", "뒤차 간격은?", "트랙 위 바로 앞 차 간격",
             "전체 앞차 몇 초?", "선두랑 몇 랩 차이야?", "앞차 페이스 어때?", "뒤차가 빨라?", "21번 페이스 어때?",
             "데미지 어때?", "인시던트 몇 개야?", "연료 몇 랩 남았어?", "다음 피트 언제야?", "세이브 어떻게 해?",
             "왜 그 전략이야?", "푸시로 바꿔", "랩당 0.2리터 아끼려면 어디서 리프트해?", "", "ㅁㄴㅇㄹ"]

with guard("3. 가짜 레이스 3시간 (엔진 · 연료 · 전략 · 간격 · 스포터 · 알림)"):
    cfg = main_mod.load_config()
    cfg.update({"groq_api_key": "gsk_test", "groq_base_url": AI_URL + "/v1", "gemini_api_key": "",
                "openrouter_api_key": "", "anthropic_api_key": "", "voice_hold_on": True, "ai_ack_after_s": 3.0,
                "voice_auto_pit": True, "voice_auto_low_fuel": True, "voice_auto_save_feedback": True,
                "voice_auto_strategy_change": True, "voice_auto_incidents": True, "voice_auto_incident_ahead": True})
    v = voice_mod.Voice(cfg, enabled=False, on_say=lambda t: SAID.append((CLOCK[0], t)))
    random.seed(7)
    for mod in FAST_MODS():
        mod.time = Clock()
    reader = telemetry.SimReader(speed=10.0)
    eng = engine_mod.Engine(reader, cfg, v)
    from spotter import SpotterTracker
    eng.spot_tracker = SpotterTracker()
    ai = ai_engineer.AIEngineer(eng, v, cfg)
    if "groq" not in ai.oa:
        bad("가짜 AI(Groq) 연결이 안 만들어짐")
    t_start = real_time()
    ticks = 0
    spot_active = 0
    asked = 0
    slow = []
    end_at = CLOCK[0] + 3 * 3600 / 10 + 60            # 3시간 레이스 (10배속) + 여유
    while CLOCK[0] < end_at:
        CLOCK[0] += 0.1
        t0 = real_time()
        eng.tick()
        eng._spot()
        dt = (real_time() - t0) * 1000
        if dt > 150:
            slow.append(dt)
        ticks += 1
        if eng.spotter and eng.spotter.get("active"):
            spot_active += 1
        if ticks % 400 == 0:
            ctx = eng.context()
            json.dumps(ai_engineer.compact_context(ctx), ensure_ascii=False)
            eng.view(); eng.briefing(); eng.damage_report(); eng.gap_trend(); eng.track_trend()
            eng.save_options_for(0.2); eng.team_info()
            for q in QUESTIONS:
                quick.answer(q, ctx)
        if ticks % 2000 == 0:
            for key in ("push", "save", None, "stop1", "stop5", "nonsense"):
                eng.set_strategy(key, announce=True)
            eng.set_strategy(None, announce=False)
            q = QUESTIONS[asked % len(QUESTIONS)]
            asked += 1
            ai.ask_text(q)
    s = eng.state or {}
    took = real_time() - t_start
    ok(f"{ticks}번 계산 ({took:.0f}초 걸림), 마지막 랩 {s.get('lap')}, 남은 시간 {s.get('time_remain')}")
    if slow:
        bad(f"계산이 150ms 넘게 걸린 적 {len(slow)}번 (최대 {max(slow):.0f}ms)")
    res = eng.result
    if not res.get("ok"):
        bad(f"레이스 끝까지 전략 계산이 안 됨: {res}")
    laps = eng.fuel.valid_laps() if hasattr(eng.fuel, "valid_laps") else []
    ok(f"유효 랩 {len(laps)}개, 연료 평균 {eng.averages.get('avg')}")
    if len(laps) < 10:
        bad(f"유효 랩이 너무 적음: {len(laps)}")
    if spot_active == 0:
        bad("3시간 동안 스포터가 옆 차를 한 번도 안 보여 줌")
    else:
        ok(f"스포터 옆 차 표시 {spot_active}번")
    texts = [t for _, t in SAID]
    pits = [t for t in texts if "박스" in t]
    hz = [t for t in texts if "사고" in t]
    inc = [t for t in texts if "인시던트" in t]
    ok(f"음성 {len(texts)}개 (피트 {len(pits)} · 앞쪽 사고 {len(hz)} · 인시던트 {len(inc)})")
    if not pits:
        bad("피트 알림이 한 번도 없음")
    for t in texts:
        if any(c in t for c in "*#`") or "이모지" in t or "😀" in t:
            bad(f"음성에 기호·이모지가 섞임: {t}")
        if "미터 앞에 사고" in t:
            bad(f"앞쪽 사고 문장이 예전 그대로: {t}")
    if len(hz) > 25:
        bad(f"앞쪽 사고 알림이 너무 잦음: {len(hz)}번 / 3시간")
    # 같은 말이 짧은 간격으로 반복되는지
    last = {}
    for t_at, t in SAID:
        if t in last and t_at - last[t] < 2.0 and "잠깐" not in t and "간다" not in t and "불가능" not in t:
            bad(f"같은 말을 2초 안에 또 함: {t}")
            break
        last[t] = t_at
    print("  음성 예시:", " | ".join(list(dict.fromkeys(texts))[:40]))

# ------------------------------------------------------------------ 5. AI 대답 경로
with guard("4. AI 질문 (도구 사용 · 오류 처리 · 문장 정리)"):
    for mod in FAST_MODS():
        mod.time = time
    SAID.clear()
    FAKE.update(mode="ok", tool_first=True, calls=0)
    ai._skip_until.clear()
    ai.ask_text("세이브 계획 알려줘, 왜 그런지도")
    said = [t for _, t in SAID]
    if FAKE["calls"] < 2:
        bad(f"도구를 쓰고 다시 묻는 과정이 안 됨 (호출 {FAKE['calls']}번)")
    if not said or any(c in said[-1] for c in "*#") or "😀" in said[-1]:
        bad(f"AI 대답 정리가 안 됨: {said}")
    elif len([x for x in said[-1].split(".") if x.strip()]) > 3:
        bad(f"AI 대답이 너무 김: {said[-1]}")
    else:
        ok(f"대답: {said[-1]}")
    body = FAKE["last_body"] or {}
    sys_txt = json.dumps(body.get("messages", [])[:1], ensure_ascii=False)
    for secret in ("gsk_test", "gsk_old"):
        if secret in json.dumps(body, ensure_ascii=False):
            bad("AI에게 보내는 내용에 API 키가 들어감")
    for mode, want in (("429", "한도"), ("401", "키"), ("slow", "잠깐")):
        SAID.clear()
        FAKE.update(mode=mode, tool_first=False)
        ai._skip_until.clear()
        ai.recent.clear()
        ai.ask_text("왜 그 전략이야?")
        said = [t for _, t in SAID]
        if not any(want in t for t in said):
            bad(f"AI {mode} 상황 안내가 이상함: {said}")
        else:
            ok(f"{mode}: {said}")
    FAKE.update(mode="ok")
    # Claude (Anthropic 방식)
    os.environ["ANTHROPIC_BASE_URL"] = AI_URL
    cfg2 = dict(cfg, anthropic_api_key="sk-ant-test", ai_mode="claude")
    ai2 = ai_engineer.AIEngineer(eng, v, cfg2)
    SAID.clear()
    FAKE.update(mode="ok", tool_first=True)
    ai2.ask_text("왜 그 전략이야?")
    said = [t for _, t in SAID]
    if not said or "*" in said[-1]:
        bad(f"Claude 대답 이상: {said}")
    else:
        ok(f"Claude: {said[-1]}")
    SAID.clear()
    FAKE.update(mode="credit")
    ai2._paid_off.clear()
    ai2.ask_text("왜 그 전략이야?")
    said = [t for _, t in SAID]
    if not any("크레딧" in t for t in said):
        bad(f"Claude 크레딧 없음 안내가 없음: {said}")
    else:
        ok(f"크레딧 없음: {said}")
    FAKE.update(mode="ok")
    # 키 없음
    ai3 = ai_engineer.AIEngineer(eng, v, dict(cfg, groq_api_key="", anthropic_api_key="", ai_mode="free"))
    SAID.clear()
    ai3.ask_text("왜 그 전략이야?")
    if not any("API 키" in t for _, t in SAID):
        bad(f"키 없을 때 안내가 없음: {SAID}")
    for txt in ["**풀푸시** 추천.", "# 제목\n- 하나\n- 둘", "좋아 😀 (이모지는 제외)", "", "a" * 2000,
                "1. 첫째. 2. 둘째. 3. 셋째. 4. 넷째."]:
        r = ai_engineer.clean_reply(txt)
        if r and (any(c in r for c in "*#") or "이모지" in r or len(r) > 400):
            bad(f"clean_reply 정리 실패: {txt[:30]!r} → {r[:60]!r}")
    ok("문장 정리 검사 끝")

# ------------------------------------------------------------------ 6. 앞쪽 사고 · 데미지
with guard("5. 앞쪽 사고 알림 · 데미지"):
    hw = hazard.HazardWatch()
    meta = {"track_length_m": 5000}
    base = {"driving": True, "session_state": 4, "session_flags": 0, "speed": 50, "on_pit_road": False}
    out = []
    for k in range(40):
        t = 100 + k * 0.1
        cars = {0: {"pct": 0.10 + k * 0.001, "surface": 3, "pit": False},
                5: {"pct": 0.20, "surface": 3, "pit": False}}
        out += hw.check(dict(base, cars=cars, session_time=t), meta, 0, now=t)
    if out != ["앞에 사고."]:
        bad(f"멈춘 차 알림 문장이 이상함: {out}")
    else:
        ok(f"멈춘 차: {out}")
    hw = hazard.HazardWatch()
    out = []
    for k in range(60):
        t = 100 + k * 0.1
        flags = 0x8 if k > 5 else 0
        cars = {0: {"pct": 0.10 + k * 0.001, "surface": 3, "pit": False}}
        out += hw.check(dict(base, cars=cars, session_flags=flags, session_time=t), meta, 0, now=t)
    if out != ["옐로 플래그. 앞쪽 조심."]:
        bad(f"옐로 플래그 알림이 이상함: {out}")
    else:
        ok(f"옐로: {out}")
    # 이상한 값
    for s in ({}, {"driving": True}, dict(base, cars=None), dict(base, cars={0: {"pct": None}})):
        try:
            hazard.HazardWatch().check(s, meta, 0, now=1)
        except Exception as e:
            bad(f"이상한 데이터에서 사고 감지가 멈춤: {s} → {e}")
    for s in ({}, {"repair_left_s": 35.4, "opt_repair_left_s": 80.2, "engine_warnings": 0x80 | 0x1},
              {"repair_left_s": 0, "opt_repair_left_s": 12, "fast_repairs_left": 1},
              {"repair_left_s": None, "opt_repair_left_s": None}, {"session_flags": 0x100000}):
        d = hazard.damage_info(s)
        txt = hazard.damage_say(d, None) if d is not None else None
        print("   데미지", s, "→", txt)
    d = hazard.damage_info({"repair_left_s": 35.4, "opt_repair_left_s": 80.2, "engine_warnings": 0x1})
    t = hazard.damage_say(d, None)
    if t != "필수 수리 35초, 선택 수리 80초야.":
        bad(f"데미지 문장이 약속과 다름: {t}")

# ------------------------------------------------------------------ 7. 스포터 · 간격
with guard("6. 스포터 · Relative 간격 (경계 값)"):
    from spotter import SpotterTracker
    import relative
    st = SpotterTracker()
    for clr in range(0, 8):
        for pct in ([0.5, 0.5001, 0.4999], [0.0, 0.9999, 0.0002], [0.5, None, -1], [], [0.5]):
            st.update({"my_idx": 0, "track_m": 5000, "pct": pct, "clr": clr, "driving": True,
                       "pit": [False] * len(pct), "surface": [3] * len(pct)}, {})
    st.update({}, None)
    r = st.update({"my_idx": 0, "track_m": 5000, "pct": [0.5, 0.5003], "clr": 2, "driving": True,
                   "pit": [0, 0], "surface": [3, 3]}, {})
    if not r.get("left"):
        bad(f"왼쪽 차가 안 잡힘: {r}")
    else:
        ok(f"왼쪽 차 {r['left'][0].get('d_m')}m")
    snap = reader.snapshot()
    meta = reader.meta()
    for n in (0, 1, 3, 8, 20):
        relative.live_gaps(snap, meta, n_track=n)
    empty = dict(snap, cars={})
    relative.live_gaps(empty, meta, n_track=3)
    ok("간격 계산 경계 값 통과")

# ------------------------------------------------------------------ 8. 목소리 · 용어
with guard("7. 목소리 문장 다듬기 · 음성 인식 용어 고치기"):
    for t in ["1랩 남았어", "3.5초 앞", "12.34리터", "P3", "-0.4초", "**굵게** 😀 #태그", "", "100%"]:
        print("   ", repr(t), "→", repr(voice_mod.fix_numbers(voice_mod.strip_emoji(t))))
    import glossary
    g = glossary.Glossary(cfg)
    for t in ["피트 언제 들어가", "퓨얼 세이브", "인시던트 몇 개", "", "ㅋㅋㅋ"]:
        print("   ", repr(t), "→", repr(g.correct(t)))
    g.stt_prompt(["Max Verstappen", "김민수"])
    glossary.log_transcript("테스트 질문", "test")
    glossary.recent_transcripts(5)
    ok("통과")

# ------------------------------------------------------------------ 9. 팀 모드
with guard("8. 팀 모드 (방 만들기 · 참가 · 데이터 주고받기 · 나가기)"):
    import team
    got_a, got_b = [], []
    base_port = 18700 + random.randint(0, 200)
    a = team.TeamNode({"team_port": base_port, "team_discovery_port": base_port + 50}, "방장",
                      on_message=got_a.append)
    b = team.TeamNode({"team_port": base_port + 1, "team_discovery_port": base_port + 51}, "팀원",
                      on_message=got_b.append)
    if not (a.start() and b.start()):
        bad("팀 서버를 못 켬")
    a.host("TRL", "1234")
    r = b.join("127.0.0.1", base_port, room="TRL", pw="1234")
    time.sleep(1.5)
    sa, sb = a.snapshot(), b.snapshot()
    print("   방장:", sa["role"], len(sa["members"]), "명 /", "팀원:", sb["role"], sb["status"])
    if sb["role"] != "member":
        bad(f"팀원 참가 실패: {sb}")
    b.send({"t": "data", "payload": {"lap": 3}})
    a.send({"t": "cmd", "strategy": "push"})
    time.sleep(1.0)
    if not got_a:
        bad("방장이 팀원 데이터를 못 받음")
    if not got_b:
        bad("팀원이 방장 명령을 못 받음")
    c = team.TeamNode({"team_port": base_port + 2, "team_discovery_port": base_port + 52}, "틀린비번")
    c.start()
    c.join("127.0.0.1", base_port, room="TRL", pw="0000")
    time.sleep(1.0)
    if c.snapshot()["role"] == "member":
        bad("비밀번호가 틀렸는데 들어가짐")
    eng.team = a
    eng.on_team_message({"t": "data", "payload": {}, "frm": "x", "frm_name": "팀원"})
    eng.on_team_message({"t": "cmd", "strategy": "push", "frm": "x", "frm_name": "팀원"})
    eng.on_team_message({"t": "lap", "lap": {"lap": 3, "fuel_used": 4.7, "valid": True}, "frm": "x"})
    eng.on_team_message({"t": "???"})
    eng.context(); eng.team_info()
    eng.team = None
    for n in (a, b, c):
        n.stop()
    ok("팀 모드 통과")

# ------------------------------------------------------------------ 10. 가림막 · 기록 · 업데이트
with guard("9. 방송 가림막 서버 · 기록 · 업데이트 확인"):
    import cover
    cs = cover.CoverServer(dict(cfg, cover_port=18790 + random.randint(0, 50)), lambda: True)
    cs.start()
    time.sleep(0.3)
    for path in ("/cover", "/state", "/image", "/nothing"):
        try:
            r = urllib.request.urlopen(f"http://127.0.0.1:{cs.port}{path}", timeout=3)
            print("   ", path, r.status, r.headers.get("Content-Type"))
        except urllib.error.HTTPError as e:
            print("   ", path, e.code)
            if path != "/nothing":
                bad(f"가림막 서버 {path} → {e.code}")
    import session_log
    m = reader.meta()
    session_log.record(dict(m, session_results=[{"pos": 1, "name": "나"}]), manual=True)
    session_log.previous_events(m.get("track"), m.get("car"))
    try:
        import tkinter  # noqa: F401
        has_tk = True
    except ImportError:
        has_tk = False
        NOTES.append("tkinter가 없어 업데이트 확인은 Windows 테스트에서 봄")
    updater = __import__("updater") if has_tk else None
    for a_, b_ in ([] if not updater else (("v0.4.12", "0.5.0"), ("v0.5.0-test", "0.5.0"), ("0.5.0", "v0.5.1"))):
        print("    버전 비교", a_, b_, updater._ver(a_) < updater._ver(b_))
    if updater and not updater._ver("0.4.12") < updater._ver("0.5.0"):
        bad("버전 비교가 틀림")
    if updater and updater._ver("v0.5.0-test") > updater._ver("0.5.0"):
        bad("테스트 버전이 정식보다 새 버전으로 보임")
    try:
        info = updater.check(timeout=8) if updater else None
        print("    업데이트 확인:", {k: info.get(k) for k in ("latest", "new", "zip_size")} if info else info)
    except Exception as e:
        NOTES.append(f"업데이트 확인은 인터넷 문제로 못 해 봄: {e}")
    ok("통과")

# ------------------------------------------------------------------ 11. 연습·예선 세션
with guard("10. 연습 · 예선 세션 (레이스가 아닐 때)"):
    for st_type in ("Practice", "Lone Qualify", "Offline Testing"):
        for mod in (telemetry, engine_mod, hazard):
            mod.time = Clock()
        r2 = telemetry.SimReader(speed=10.0, session_type=st_type)
        e2 = engine_mod.Engine(r2, cfg, v)
        e2.spot_tracker = SpotterTracker()
        for _ in range(3000):
            CLOCK[0] += 0.1
            e2.tick()
            e2._spot()
        ctx = e2.context()
        for q in QUESTIONS:
            quick.answer(q, ctx)
        e2.briefing()
        ok(f"{st_type}: 랩 {(e2.state or {}).get('lap')}, 전략 {e2.result.get('ok')}")
    for mod in FAST_MODS():
        mod.time = time

# ------------------------------------------------------------------ 결과
print("\n" + "=" * 60)
for n_ in NOTES:
    print("참고:", n_)
print("== 성격 · 유머 · TMI")
try:
    import ai_engineer as _ae
    import tmi as _tmi
    import quick as _q
    for pers, word in (("calm", None), ("hype", "에너지"), ("buddy", "찐친")):
        sp = _ae.system_prompt({"ai_personality": pers})
        if word and word not in sp:
            bad(f"성격 {pers} 문장이 프롬프트에 없음")
        if "유머:" in sp:
            bad(f"유머를 안 켰는데 {pers}에 유머가 들어감")
    if "유머:" not in _ae.system_prompt({"ai_personality": "buddy", "ai_humor": True}):
        bad("유머 켜기가 반영 안 됨")
    if "유머:" not in _ae.system_prompt({"ai_personality": "humor"}):
        bad("예전 '유머 있게' 값이 유머 켜짐으로 안 바뀜")
    if "혐오" not in _ae.system_prompt({"ai_personality": "buddy"}):
        bad("찐친 모드에 혐오 표현 금지가 없음")
    for lv in ("casual", "fan", "driver"):
        facts = _tmi.LEVELS[lv]
        if len(facts) != 50 or len(set(f[0] for f in facts)) != 50 or any(not (k and e) for k, e in facts):
            bad(f"TMI {lv}: 50개 · 중복 없음 · 영어 있음이 아님")
        _tmi._left.pop(lv, None)
        got = {_tmi.pick(lv) for _ in range(50)}
        if len(got) != 50:
            bad(f"TMI {lv}: 50번 뽑았는데 겹침 ({len(got)}개)")
    _tmi.LEVEL = "driver"
    a = _q.answer("심심해", {"connected": True})
    if not a or a not in [k for k, _ in _tmi.FACTS_DRIVER]:
        bad(f"'심심해' → 드라이버 TMI가 아님: {a}")
    if _q.answer("앞차 얘기해줘 몇 초야", {"connected": True}) in [k for k, _ in _tmi.FACTS_DRIVER]:
        bad("앞차 질문이 TMI로 빠짐")
    _tmi.LEVEL = "casual"
    import voice as _v
    print("  성격 3종 · 유머 · TMI 150개 확인")
except Exception as e:
    bad(f"성격 · TMI 테스트 오류: {e}")

if PROBLEMS:
    print(f"문제 {len(PROBLEMS)}개:")
    for p in PROBLEMS:
        print(" -", p)
    sys.exit(1)
print("전부 통과")
