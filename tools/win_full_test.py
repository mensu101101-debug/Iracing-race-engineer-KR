# -*- coding: utf-8 -*-
"""전체 기능 Windows 테스트 (가짜 레이스로 진짜 프로그램을 켜서)
1) 설정 패널 API 전부: 설정 저장 · 키 저장(가림 표시) · 키 테스트 · 오버레이 4개 상태/설정 · 미리듣기 ·
   마이크 · 용어 고치기 · 단축키 잡기 · 휠 · 가림막 · 모든 동작 버튼 · 토큰/호스트 보호
2) 단축키 F6을 실제로 눌러서 오버레이가 켜짐 → 이동 → 꺼짐으로 바뀌는지
3) 설정 창을 Edge로 열어 모든 메뉴 · 모든 탭 · 스위치 · 선택 상자를 눌러 보며 화면 오류(자바스크립트) 확인
4) 프로그램 기록에 오류(Traceback)가 없는지
문제가 있으면 마지막에 목록을 보여 주고 1로 끝남."""
import ctypes
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
ROOT = os.path.join(os.path.dirname(__file__), "..")
SRC = os.path.join(ROOT, "src")
cfg = json.load(open(os.path.join(ROOT, "config.example.json"), encoding="utf-8"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from credits import VERSION as _VER
cfg.update(setup_shown=True, check_updates=False, welcome_v05_done=True, seen_version=_VER, language="ko")
json.dump(cfg, open(os.path.join(SRC, "config.json"), "w", encoding="utf-8"), ensure_ascii=False)

PROBLEMS = []


def bad(msg):
    PROBLEMS.append(msg)
    print("  ❌", msg, flush=True)


def ok(msg):
    print("  ✅", msg, flush=True)


os.environ["PYTHONIOENCODING"] = "utf-8"
app = subprocess.Popen([sys.executable, "-u", "main.py", "--sim", "--no-voice", "--no-ai", "--speed", "20"], cwd=SRC,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
LOG = []
import threading as _th
# 프로그램 출력을 계속 읽어 줌 (안 읽으면 출력 통로가 가득 차서 프로그램이 멈춤 — 테스트 쪽 문제)
_th.Thread(target=lambda: [LOG.append(l) for l in app.stdout], daemon=True).start()
BASE = "http://127.0.0.1:8793"
for _ in range(80):
    try:
        urllib.request.urlopen(BASE + "/api/ping", timeout=1)
        break
    except Exception:
        time.sleep(0.5)
page = urllib.request.urlopen(BASE + "/panel").read().decode("utf-8")
token = re.search(r'const TOKEN="([^"]+)"', page).group(1)


def call(method, path, body=None, tok=True, host=None, raw=None, headers=None):
    h = {"Content-Type": "application/json"}
    if tok:
        h["X-Panel-Token"] = token
    if host:
        h["Host"] = host
    h.update(headers or {})
    data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
    req = urllib.request.Request(BASE + path, data=data, headers=h, method=method)
    try:
        r = urllib.request.urlopen(req, timeout=20)
        b = r.read()
        return r.status, (json.loads(b) if r.headers.get_content_type().endswith("json") else b)
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read())
        except Exception:
            return e.code, None


def post(path, body=None, **kw):
    return call("POST", path, body or {}, **kw)


def get(path, **kw):
    return call("GET", path, **kw)


def alive(where):
    if app.poll() is not None:
        bad(f"{where} 뒤에 프로그램이 꺼짐 (코드 {app.returncode})")
        return False
    return True


print("== 1. 보호 (토큰 · 호스트)")
for p in ("/api/settings", "/api/devices", "/api/wheel", "/api/transcripts"):
    st, _ = get(p, tok=False)
    (ok if st == 403 else bad)(f"토큰 없이 {p} → {st}")
st, _ = post("/api/settings", {"tts_rate": 1}, tok=False)
(ok if st == 403 else bad)(f"토큰 없이 설정 저장 → {st}")
st, _ = get("/api/state", host="evil.example.com")
(ok if st == 403 else bad)(f"다른 주소(Host)로 접근 → {st}")
st, _ = post("/api/settings", raw=b"{not json")
(ok if st == 400 else bad)(f"깨진 JSON → {st}")
st, _ = post("/api/nothing")
(ok if st == 404 else bad)(f"없는 주소 → {st}")
for p, typ in (("/icon.png", bytes), ("/favicon.ico", bytes), ("/manifest.webmanifest", dict)):
    st, b = get(p)
    (ok if st == 200 and isinstance(b, typ) and b else bad)(f"{p} → {st}")

print("== 2. 읽기 API")
for p in ("/api/ping", "/api/state", "/api/settings", "/api/devices", "/api/edge_voices", "/api/mic_level",
          "/api/transcripts", "/api/wheel"):
    st, b = get(p)
    (ok if st == 200 else bad)(f"GET {p} → {st}" + ("" if st == 200 else f" {b}"))
st, S = get("/api/settings")
values = S.get("values", {})
print("  설정 항목 수:", len(values), "· 오버레이:", list((S.get("overlays") or {}).keys()))

print("== 3. 설정 저장 (그대로 다시 저장 → 바꿔서 저장 → 디스크 확인)")
plain = {k: v for k, v in values.items() if k not in ("hotkeys", "auto", "colors_now") and not isinstance(v, dict)}
st, r = post("/api/settings", plain)
(ok if st == 200 else bad)(f"전체 설정 다시 저장 → {st} {'' if st == 200 else r}")
st, r = post("/api/settings", {"voice_auto_incident_ahead": False, "cover_size": 80})
disk = json.load(open(os.path.join(SRC, "config.json"), encoding="utf-8-sig"))
(ok if st == 200 and disk.get("voice_auto_incident_ahead") is False else bad)(f"설정 하나 바꿔 저장 → 파일에 반영 {disk.get('voice_auto_incident_ahead')}")
post("/api/settings", {"voice_auto_incident_ahead": True})
st, r = post("/api/settings", {"hotkeys": dict(values.get("hotkeys") or {}, briefing="f13")})
disk = json.load(open(os.path.join(SRC, "config.json"), encoding="utf-8-sig"))
(ok if (disk.get("hotkeys") or {}).get("briefing") == "f13" else bad)(f"단축키 저장 → {disk.get('hotkeys')}")
post("/api/settings", {"hotkeys": values.get("hotkeys")})
st, r = post("/api/settings", {"ai_personality": "buddy", "ai_humor": True, "tmi_level": "driver"})
disk = json.load(open(os.path.join(SRC, "config.json"), encoding="utf-8-sig"))
(ok if st == 200 and disk.get("ai_personality") == "buddy" and disk.get("ai_humor") is True and disk.get("tmi_level") == "driver"
 else bad)(f"성격 · 유머 · TMI 난이도 저장 → {disk.get('ai_personality')} {disk.get('ai_humor')} {disk.get('tmi_level')}")
post("/api/settings", {"ai_personality": "calm", "ai_humor": False, "tmi_level": "casual"})
st, r = post("/api/settings", {"auto": {"voice_auto_incidents": False}})
(ok if st == 200 else bad)(f"자동 알림 묶음 저장 → {st}")
post("/api/settings", {"auto": {"voice_auto_incidents": True}})
st, r = post("/api/settings", {"definitely_not_a_setting": 1, "cover_size": "이상한 값", "mic_silence_seconds": None, "check_updates": "false"})
disk = json.load(open(os.path.join(SRC, "config.json"), encoding="utf-8-sig"))
(ok if st == 200 and disk.get("cover_size") == 80 and isinstance(disk.get("mic_silence_seconds"), (int, float))
 and disk.get("check_updates") is False and alive("이상한 값") else bad)(
    f"이상한 값 저장 → {st} (cover_size {disk.get('cover_size')}, mic {disk.get('mic_silence_seconds')}, 업데이트 {disk.get('check_updates')})")
alive("설정 저장")

print("== 4. API 키 (저장해도 화면엔 가려서)")
st, r = post("/api/keys", {"groq_api_key": "gsk_TEST_secret_abcd1234", "not_a_key": "x"})
shown = json.dumps(r, ensure_ascii=False)
(ok if st == 200 and "secret" not in shown and "1234" in shown else bad)(f"키 저장 → 화면엔 {r.get('keys', {}).get('groq_api_key')}")
st, S2 = get("/api/settings")
(ok if "gsk_TEST_secret" not in json.dumps(S2, ensure_ascii=False) else bad)("설정 읽기에 키 원문이 없음")
(ok if "gsk_TEST_secret" not in urllib.request.urlopen(BASE + "/panel").read().decode() else bad)("패널 페이지에 키 원문이 없음")
st, r = post("/api/test_key", {"key": "groq_api_key", "value": "gsk_wrong_key"})
(ok if st == 200 and r.get("ok") is False else bad)(f"틀린 키 테스트 → {st} {r}")
st, r = post("/api/test_key", {"key": "anthropic_api_key", "value": ""})
(ok if st == 200 else bad)(f"빈 키 테스트 → {r}")
post("/api/keys", {"groq_api_key": ""})
alive("키")

print("== 5. 오버레이 4개 상태 (켜짐 · 이동 · 꺼짐 · 돌리기 · 전체)")
ids = ["fuel", "relative", "standings", "radio", "spotter"]
for oid in ids:
    for s in ("off", "move", "on"):
        st, r = post("/api/overlay", {"id": oid, "action": "set", "state": s})
        got = {o["id"]: o["state"] for o in (r or {}).get("overlays", [])}.get(oid)
        if st != 200 or got != s:
            bad(f"{oid} → {s} 했는데 {got} ({st})")
    for _ in range(3):
        post("/api/overlay", {"id": oid, "action": "cycle"})
    ok(f"{oid}: 꺼짐/이동/켜짐/돌리기")
st, r = post("/api/overlay", {"action": "cycle_all"})
st, r = post("/api/overlay", {"action": "move_all"})
st, r = post("/api/overlay", {"action": "move_all"})
st, r = post("/api/overlay", {"id": "nope", "action": "set", "state": "on"})
(ok if alive("없는 오버레이") else bad)(f"없는 오버레이 이름 → {st}")
for oid in ids:
    post("/api/overlay", {"id": oid, "action": "set", "state": "on"})

print("== 6. 오버레이 설정 (모든 항목 · 범위 밖 값)")
st, S = get("/api/settings")
for oid in ids:
    oc = (S.get("overlays") or {}).get(oid) or {}
    vals = {k: v for k, v in oc.items() if k not in ("layout",)}
    st, r = post("/api/overlay_cfg", {"id": oid, "values": vals})
    (ok if st == 200 else bad)(f"{oid}: 지금 설정 그대로 저장 → {st} {'' if st == 200 else r}")
    crazy = {k: (9999 if isinstance(v, (int, float)) and not isinstance(v, bool) else
                 (not v if isinstance(v, bool) else v)) for k, v in vals.items()}
    crazy.update(scale=50, opacity=-5, x=-99999, y=99999)
    st, r = post("/api/overlay_cfg", {"id": oid, "values": crazy})
    (ok if st == 200 and alive(f"{oid} 범위 밖 값") else bad)(f"{oid}: 범위 밖 값 → {st} {'' if st == 200 else r}")
    st, r = post("/api/overlay_cfg", {"id": oid, "values": vals})
    st, r = post("/api/overlay_cfg", {"id": oid, "values": {"x": 200, "y": 200, "scale": 1.0, "opacity": 90}})
for style in ("bar", "radar", "bar", "radar"):
    post("/api/overlay_cfg", {"id": "spotter", "values": {"style": style}})
time.sleep(0.5)
(ok if alive("스포터 모양 바꾸기") else bad)("스포터 바/레이더 여러 번 바꾸기")
st, r = post("/api/overlay_cfg", {"id": "nope", "values": {}})
(ok if st >= 400 else bad)(f"없는 오버레이 설정 → {st}")

print("== 7. 소리 · 마이크 · 용어 · 목소리 목록")
for body in ({}, {"tts_engine": "edge"}, {"tts_engine": "sapi"}, {"tts_rate": 10, "radio_effect": True}):
    st, r = post("/api/preview", body)
    (ok if st == 200 else bad)(f"미리듣기 {body} → {st}")
for eng in ("edge", "sapi", "openai", "elevenlabs", "typecast", "gemini", "없는엔진"):
    st, r = post("/api/tts_voices", {"engine": eng})
    (ok if st in (200, 400) and alive("목소리 목록") else bad)(f"목소리 목록 {eng} → {st}")
st, r = post("/api/mic_test", {})
time.sleep(4)
st, m = get("/api/mic_level")
(ok if st == 200 and alive("마이크 테스트") else bad)(f"마이크 테스트 (CI엔 마이크 없음) → {m.get('msg') if isinstance(m, dict) else m}")
st, r = post("/api/glossary_try", {"text": "피트 인 할까 박스 박스", "terms": ["피트인"], "fixes": {"박스 박스": "박스박스"}})
(ok if st == 200 and "out" in r else bad)(f"용어 고치기 → {r}")
st, r = post("/api/glossary_try", {"text": ""})
(ok if st == 200 else bad)("빈 문장 용어 고치기")

print("== 8. 단축키 잡기 (키를 실제로 눌러서)")
import threading
box = {}
th = threading.Thread(target=lambda: box.update(r=post("/api/hotkey_capture")), daemon=True)
th.start()
time.sleep(1.5)
KEYEVENTF_KEYUP = 2


def press(vk):
    """진짜 키보드처럼 스캔 코드까지 넣어서 누름."""
    sc = ctypes.windll.user32.MapVirtualKeyW(vk, 0)
    ctypes.windll.user32.keybd_event(vk, sc, 0, 0)
    time.sleep(0.05)
    ctypes.windll.user32.keybd_event(vk, sc, KEYEVENTF_KEYUP, 0)
VK_F9 = 0x78
press(VK_F9)
th.join(15)
print("  단축키 잡기 결과:", box.get("r"))
r = (box.get("r") or (0, {}))[1] or {}
(ok if "f9" in json.dumps(r).lower() else bad)(f"F9 눌러서 잡기 → {r}")

print("== 9. 단축키 F6 실제로 눌러서 오버레이 전체 바꾸기")
VK_F6 = 0x75


def states():
    return [o["state"] for o in get("/api/state")[1].get("overlays", [])]


seen = [states()]
for _ in range(3):
    press(VK_F6)
    time.sleep(1.2)
    seen.append(states())
print("  F6 누를 때마다:", seen)
if len({tuple(x) for x in seen}) < 3:
    try:
        import keyboard
        for _ in range(3):
            keyboard.send("f6")
            time.sleep(1.2)
            seen.append(states())
        print("  keyboard.send로 다시:", seen[-3:])
    except Exception as e:
        print("  keyboard 모듈:", e)
(ok if len({tuple(s) for s in seen}) >= 3 else bad)("F6으로 켜짐 → 이동 → 꺼짐이 바뀜")
for oid in ids:
    post("/api/overlay", {"id": oid, "action": "set", "state": "on"})
print("  단축키를 눌러 본 뒤 설정 저장 → 화면 · 단축키 그대로인지")
for i in range(5):
    st, r = post("/api/settings", {"hotkeys": dict(values.get("hotkeys") or {}, briefing=("f13" if i % 2 else "f14"))})
    if st != 200 or get("/api/state")[0] != 200:
        bad(f"키 누른 뒤 설정 저장 {i}번째에 멈춤 ({st})")
        break
    press(VK_F6)
    time.sleep(0.6)
press(VK_F6)
time.sleep(1.0)
after = states()
print("  저장 뒤 F6:", after)
for oid in ids:
    post("/api/overlay", {"id": oid, "action": "set", "state": "on"})
before = states()
press(VK_F6)
time.sleep(1.2)
(ok if states() != before else bad)(f"설정 저장을 여러 번 한 뒤에도 F6 동작 ({before} → {states()})")
for oid in ids:
    post("/api/overlay", {"id": oid, "action": "set", "state": "on"})

print("== 10. 휠 · 가림막 · 그림 올리기")
st, r = post("/api/wheel_capture", {"action": "ask"})
(ok if st == 200 and alive("휠 잡기") else bad)(f"휠 잡기 (CI엔 휠 없음) → {r}")
st, r = post("/api/wheel_clear", {"action": "ask"})
(ok if st == 200 else bad)(f"휠 버튼 지우기 → {st}")
png = urllib.request.urlopen(BASE + "/icon.png").read()
st, r = post("/api/cover_image", raw=png, headers={"X-Filename": "test%20%EA%B7%B8%EB%A6%BC.png", "Content-Type": "image/png"})
(ok if st == 200 else bad)(f"가림막 그림 올리기 → {st} {r}")
st, r = post("/api/cover_image", raw=b"not an image", headers={"X-Filename": "bad.png"})
(ok if st in (200, 400) and alive("이상한 그림") else bad)(f"그림 아닌 파일 → {st}")
st, r = post("/api/cover_default")
(ok if st == 200 else bad)("가림막 기본 그림으로")
try:
    c = urllib.request.urlopen("http://127.0.0.1:8790/cover", timeout=5)
    (ok if c.status == 200 else bad)("OBS 가림막 주소 열림")
except Exception as e:
    bad(f"OBS 가림막 주소: {e}")

print("== 10-2. iRating 예상 맞추기 (가짜 결과 파일)")
lines = ["Start Time,Track", "2026-12-19,Test", "",
         '"Fin Pos","Car Class ID","Team ID","Cust ID","Name","Out","Laps Comp","Old iRating","New iRating"']
import math as _m
_irs = [2100, 1900, 2500, 1700, 1600, 2000]
for n, ir in enumerate(_irs):
    lines.append(f'"{n + 1}","1","{9000 + n}","{9000 + n}","T{n}","Running","10","{ir}","{ir + 40 - n * 15}"')
st, r = post("/api/ir_results", raw="\n".join(lines).encode(), headers={"X-Filename": "eventresult_123456789_0.csv"})
(ok if st == 200 and r.get("ok") and r.get("filled") == 6 else bad)(f"결과 파일 넣기 → {st} {r.get('msg') or r.get('filled')}")
st, r = get("/api/ir_status")
(ok if st == 200 and r.get("logged", 0) >= 1 else bad)(f"iR 상태 → {r}")
st, r = post("/api/ir_results", raw=b"garbage", headers={"X-Filename": "x.csv"})
(ok if st == 200 and not r.get("ok") else bad)(f"이상한 파일 → {r.get('msg')}")
post("/api/ir_reset", {})

print("== 11. 동작 버튼 전부")
for name, args in (("cover_test", [2]), ("cover_toggle", []), ("cover_toggle", []), ("mute", []), ("mute", []),
                   ("refresh", []), ("save_results", []), ("team", []), ("settings", []), ("없는동작", [])):
    st, r = post("/api/action", {"name": name, "args": args})
    want = 404 if name == "없는동작" else 200
    time.sleep(0.8)
    sst = get("/api/state")[0]
    (ok if st == want and alive(name) and sst == 200 else bad)(f"동작 {name} → {st} (그 뒤 상태 {sst})")

print("== 12. 설정 창 화면 (Edge로 모든 메뉴 · 탭 · 스위치)")
errors = []
try:
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        br = pw.chromium.launch(channel="msedge", headless=True)
        pg = br.new_page(viewport={"width": 1200, "height": 850})
        pg.on("pageerror", lambda e: errors.append(f"페이지 오류: {e}"))
        pg.on("console", lambda m: errors.append(f"콘솔 {m.type}: {m.text}")
              if m.type == "error" and "status of 400" not in m.text else None)
        pg.on("dialog", lambda d: d.dismiss())
        def on_resp(r):
            if r.status >= 500:
                try:
                    body = r.text()[:200]
                except Exception:
                    body = ""
                req = r.request.post_data or ""
                errors.append(f"서버 {r.status}: {r.url} 보낸 것 {req[:200]} → {body}")
        pg.on("response", on_resp)
        # 언어 고르기 창 (language가 없을 때 = 처음 · 업데이트 후)
        post("/api/settings", {"language": None})
        pg.goto(BASE + "/panel?native=1")
        pg.wait_for_timeout(2500)
        lv = pg.is_visible("#langbox")
        (ok if lv else bad)(f"언어 고르기 창 보임: {lv}")
        if lv:
            pg.click("#langKo")
            pg.wait_for_timeout(1000)
        disk = json.load(open(os.path.join(SRC, "config.json"), encoding="utf-8-sig"))
        (ok if disk.get("language") == "ko" and not pg.is_visible("#langbox") else bad)(
            f"'한국어' → 닫힘 · 저장 {disk.get('language')} · 프로그램 그대로 켜짐 {app.poll() is None}")
        # 업데이트 후 '새로 추가된 것' 알림
        post("/api/settings", {"seen_version": "0.4.12"})
        pg.goto(BASE + "/panel?native=1")
        pg.wait_for_timeout(2500)
        nv = pg.is_visible("#news")
        body = pg.inner_text("#newsBody") if nv else ""
        (ok if nv and len(body) > 50 else bad)(f"업데이트 알림 보임: {nv} · 내용 {len(body)}자")
        pg.click("#newsOk")
        pg.wait_for_timeout(800)
        disk = json.load(open(os.path.join(SRC, "config.json"), encoding="utf-8-sig"))
        (ok if disk.get("seen_version") == _VER else bad)(f"'확인했어요' → 본 버전 저장 {disk.get('seen_version')}")
        post("/api/settings", {"welcome_v05_done": False})
        pg.goto(BASE + "/panel")
        pg.wait_for_timeout(2500)
        vis = pg.is_visible("#welcome")
        n_steps = pg.locator("#wSteps .step").count()
        (ok if vis and n_steps == 5 else bad)(f"첫 실행 안내 창 보임: {vis} · 단계 {n_steps}개")
        pg.click("#wDone")
        pg.wait_for_timeout(800)
        disk = json.load(open(os.path.join(SRC, "config.json"), encoding="utf-8-sig"))
        (ok if not pg.is_visible("#welcome") and disk.get("welcome_v05_done") is True else bad)(
            f"'다 했어요' → 닫힘 · 저장 {disk.get('welcome_v05_done')}")
        pg.evaluate("QUITTING=true")         # 일반 브라우저의 '나가시겠어요?' 확인창 끄고 새로고침
        pg.reload()
        pg.wait_for_timeout(2000)
        (ok if not pg.is_visible("#welcome") else bad)("다시 열어도 안내 창 안 나옴")
        navs = pg.eval_on_selector_all(".nav button[data-p]", "els=>els.map(e=>e.dataset.p)")
        print("  메뉴:", navs)
        clicked = 0
        for p in navs:
            st0, b0 = get("/api/state")
            if st0 != 200:
                errors.append(f"'{p}' 화면 전에 이미 상태 읽기 실패 {st0} {b0}")
                break
            pg.click(f'.nav button[data-p="{p}"]', timeout=8000)
            pg.wait_for_timeout(500)
            tabn = pg.eval_on_selector_all(".tabs button", "els=>els.length")
            for t in range(max(tabn, 1)):
                if tabn:
                    pg.locator(".tabs button").nth(t).click()
                    pg.wait_for_timeout(400)
                text = pg.inner_text("#page")
                if not text.strip():
                    errors.append(f"빈 화면: {p} 탭 {t}")
                for kind in ("input[type=checkbox]", "select", "input[type=range]"):
                    n = pg.locator(f"#page {kind}").count()
                    for i in range(min(n, 12)):
                        el = pg.locator(f"#page {kind}").nth(i)
                        try:
                            if kind == "select":
                                pg.evaluate("""el=>{const o=el.value;if(el.options.length>1){el.selectedIndex=(el.selectedIndex+1)%el.options.length;
                                    el.dispatchEvent(new Event('change',{bubbles:true}));}el.value=o;el.dispatchEvent(new Event('change',{bubbles:true}))}""",
                                            el.element_handle())
                            elif kind == "input[type=range]":
                                pg.evaluate("el=>{el.dispatchEvent(new Event('input',{bubbles:true}));el.dispatchEvent(new Event('change',{bubbles:true}))}",
                                            el.element_handle())
                            else:
                                pg.evaluate("el=>{el.click();el.click()}", el.element_handle())
                            clicked += 1
                        except Exception as e:
                            if "detached" not in str(e) and "not attached" not in str(e):
                                errors.append(f"{p}/{t} {kind}#{i}: {str(e)[:120]}")
                        pg.wait_for_timeout(120)
                    sx = get("/api/state")
                    if sx[0] != 200:
                        sel_info = pg.evaluate("()=>[...document.querySelectorAll('#page select')].map(s=>s.value)")
                        errors.append(f"'{p}' 탭 {t}의 {kind} 조작 뒤 프로그램 화면이 멈춤: {sx} · 선택 상자 값 {sel_info}")
                        raise RuntimeError("멈춤")
            if app.poll() is not None:
                errors.append(f"{p} 화면 조작 뒤 프로그램 꺼짐")
                break
        print(f"  스위치 · 선택 · 슬라이더 {clicked}개 눌러 봄")
        pg.screenshot(path="full_last.png")
        br.close()
except Exception as e:
    errors.append(f"화면 테스트 실행 실패: {e}")
for e in errors:
    bad(e)
if not errors:
    ok("설정 창 모든 메뉴 · 탭 오류 없음")
alive("설정 창 화면 테스트")

print("== 13. 1분 동안 가짜 레이스 돌리며 상태 확인")
for i in range(12):
    time.sleep(5)
    st, s = get("/api/state")
    if st != 200 or not alive("가짜 레이스"):
        bad(f"상태 읽기 실패 {st}")
        break
print("  마지막 상태:", {k: s.get(k) for k in ("connected", "track", "session")})

print("== 14. 언어 English로 바꾸기 → 자동으로 다시 켜짐")
_d = json.load(open(os.path.join(SRC, "config.json"), encoding="utf-8-sig"))
_kept = {k: _d.get(k) for k in ("language", "welcome_v05_done", "seen_version")}
(ok if _kept["language"] == "ko" and _kept["welcome_v05_done"] is True and len(_d) > 30 else bad)(
    f"화면을 마구 눌러도 config.json이 안 지워짐: {_kept} · 항목 {len(_d)}개")
post("/api/settings", {"language": "en"})
post("/api/action", {"name": "restart"})
for _ in range(20):
    time.sleep(1)
    if app.poll() is not None:
        break
(ok if app.poll() is not None else bad)("바꾸면 지금 프로그램이 꺼짐 (다시 켜려고)")
time.sleep(1)
log = "".join(LOG)
new_up = False
for _ in range(90):
    try:
        page = urllib.request.urlopen(BASE + "/panel", timeout=2).read().decode("utf-8")
        new_up = True
        break
    except Exception:
        time.sleep(1)
(ok if new_up else bad)("새 프로그램이 다시 켜짐")
if new_up:
    token = re.search(r'const TOKEN="([^"]+)"', page).group(1)
    st, sv = get("/api/settings")
    en_page = '<html lang="en">' in page and "Do this before you drive" in page and "Show on monitor" in page
    (ok if st == 200 and sv["meta"].get("lang") == "en" and en_page else bad)(
        f"영어로 켜짐: lang={sv['meta'].get('lang') if st == 200 else st} · 설정 창 영어 {en_page}")
    hang = re.findall(r"[가-힣]+", re.sub(r"/\*.*?\*/|//[^\n]*", "", page, flags=re.S))
    print("  영어 화면에 남은 한글(언어 고르기 창 등):", sorted(set(hang))[:30])
    vs = sv.get("values", {}).get("edge_voice") if st == 200 else None
    (ok if str(vs).startswith("en-") else bad)(f"영어 Edge 목소리 {vs}")
    sn = get("/api/state")
    (ok if sn[0] == 200 else bad)(f"영어 모드 상태 읽기 {sn[0]}")
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p2:
            br2 = p2.chromium.launch(channel="msedge", headless=True)
            pg2 = br2.new_page()
            errs2 = []
            pg2.on("pageerror", lambda e: errs2.append(str(e)))
            pg2.goto(BASE + "/panel?native=1")
            pg2.wait_for_timeout(2500)
            print("  영어 창 처음: 언어", pg2.is_visible("#langbox"), "· 알림", pg2.is_visible("#news"),
                  "· 안내", pg2.is_visible("#welcome"), pg2.evaluate("JSON.stringify({w:SET.values.welcome_v05_done,s:SET.values.seen_version})"))
            if pg2.is_visible("#newsOk"):
                pg2.click("#newsOk")
                pg2.wait_for_timeout(600)
            if pg2.is_visible("#welcome"):
                (ok if "Do this before you drive" in pg2.inner_text("#welcome") else bad)("영어 안내 창 글자")
                pg2.click("#wLater")
                pg2.wait_for_timeout(400)
            navs2 = pg2.eval_on_selector_all(".nav button[data-p]", "els=>els.map(e=>e.dataset.p)")
            for p_ in navs2:
                pg2.click(f'.nav button[data-p="{p_}"]', timeout=8000)
                pg2.wait_for_timeout(400)
                if not pg2.inner_text("#page").strip():
                    errs2.append(f"빈 화면 {p_}")
            pg2.screenshot(path="full_en.png")
            br2.close()
        (ok if not errs2 else bad)(f"영어 설정 창 모든 메뉴 {len(navs2)}개 열어 봄 · 오류 {errs2[:3]}")
    except Exception as e:
        bad(f"영어 화면 테스트 실패: {e}")

print("== 15. 끝내기 버튼")
post("/api/action", {"name": "quit"})
down = False
for _ in range(15):
    time.sleep(1)
    try:
        urllib.request.urlopen(BASE + "/api/ping", timeout=1)
    except Exception:
        down = True
        break
(ok if down else bad)("끝내기 버튼으로 프로그램이 꺼짐")
if app.poll() is None:
    app.kill()
cfg_end = json.load(open(os.path.join(SRC, "config.json"), encoding="utf-8-sig"))
cfg_end["language"] = "ko"
json.dump(cfg_end, open(os.path.join(SRC, "config.json"), "w", encoding="utf-8"), ensure_ascii=False)
tb = [m.start() for m in re.finditer("Traceback", log)]
if tb:
    for p in tb[:5]:
        bad("프로그램 기록에 오류:\n" + log[p:p + 900])
else:
    ok("프로그램 기록에 Traceback 없음")
print("---- 기록 중 [패널]/[진단]/[설정] 오류 ----")
for line in log.splitlines():
    if any(k in line for k in ("[패널]", "[진단]", "오류", "실패")) or line.startswith(("  File", "    ")):
        print(line[:300])
print("---- 기록 끝부분 ----")
print(log[-2500:])
print("=" * 60)
if PROBLEMS:
    print(f"문제 {len(PROBLEMS)}개:")
    for p in PROBLEMS:
        print(" -", p.splitlines()[0])
    sys.exit(1)
print("문제 없음")
