# -*- coding: utf-8 -*-
"""v0.5 Windows 테스트: 가짜 레이스로 프로그램을 켜고
1) 설정 패널 API로 오버레이 상태를 바꿔 보며 클릭 통과(WS_EX_TRANSPARENT)가 맞게 켜지고 꺼지는지
2) 오버레이 화면 · 설정 패널(Edge) 화면을 찍어 로그로 보냄"""
import base64
import ctypes
import ctypes.wintypes as wt
import io
import json
import os
import re
import subprocess
import sys
import time
import urllib.request

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
ROOT = os.path.join(os.path.dirname(__file__), "..")
SRC = os.path.join(ROOT, "src")
cfg = json.load(open(os.path.join(ROOT, "config.example.json"), encoding="utf-8"))
cfg.update(setup_shown=True, check_updates=False, panel_on_start=False, language="ko")
json.dump(cfg, open(os.path.join(SRC, "config.json"), "w", encoding="utf-8"), ensure_ascii=False)

app = subprocess.Popen([sys.executable, "-u", "main.py", "--sim", "--no-voice", "--no-ai", "--speed", "20"], cwd=SRC,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
BASE = "http://127.0.0.1:8793"
for _ in range(60):
    try:
        urllib.request.urlopen(BASE + "/api/ping", timeout=1)
        break
    except Exception:
        time.sleep(0.5)
page = urllib.request.urlopen(BASE + "/panel").read().decode("utf-8")
token = re.search(r'const TOKEN="([^"]+)"', page).group(1)


def post(path, body):
    req = urllib.request.Request(BASE + path, data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json", "X-Panel-Token": token})
    return json.loads(urllib.request.urlopen(req).read())


u = ctypes.windll.user32
WS_EX_TRANSPARENT = 0x20


def windows_of(pid):
    out = []

    @ctypes.WINFUNCTYPE(ctypes.c_bool, wt.HWND, wt.LPARAM)
    def cb(h, _):
        p = wt.DWORD()
        u.GetWindowThreadProcessId(h, ctypes.byref(p))
        if p.value == pid and u.IsWindowVisible(h):
            buf = ctypes.create_unicode_buffer(200)
            u.GetWindowTextW(h, buf, 200)
            r = wt.RECT()
            u.GetWindowRect(h, ctypes.byref(r))
            ex = u.GetWindowLongW(h, -20)
            out.append((buf.value, r.right - r.left, r.bottom - r.top, bool(ex & WS_EX_TRANSPARENT)))
        return True
    u.EnumWindows(cb, 0)
    return out


def shot(name):
    from PIL import ImageGrab
    img = ImageGrab.grab()
    img = img.convert("RGB").resize((img.width // 2, img.height // 2))
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=55)
    print(f"IMG-BEGIN {name} " + base64.b64encode(buf.getvalue()).decode() + " IMG-END", flush=True)


time.sleep(4)
# 스탠딩은 기본 꺼짐 → 확인용으로 켜고 iR 예상 변화도 켬
post("/api/overlay", {"id": "standings", "action": "set", "state": "on"})
_cont = [{"id": i, "on": i in ("pos", "class_bar", "num", "flag", "name", "lic", "ir", "ir_delta", "car", "interval",
                               "last", "best", "tire")} for i in ("pos", "class_bar", "num", "flag", "name", "lic", "ir",
                                                                  "ir_delta", "car", "interval", "last", "best", "tire")]
post("/api/overlay_cfg", {"id": "standings", "values": {"content": _cont, "around": 2, "x": 700, "y": 60}})
time.sleep(2)
print("state", [(o["id"], o["state"]) for o in json.loads(urllib.request.urlopen(BASE + "/api/state").read())["overlays"]])
print("ON  windows (제목, 폭, 높이, 클릭통과):", windows_of(app.pid))
print("이미지 크기 제한 때문에 화면은 작게 찍음", flush=True)
shot("overlays_on")
post("/api/overlay", {"action": "move_all"})
time.sleep(1.5)
print("MOVE windows:", windows_of(app.pid))
shot("overlays_move")
post("/api/overlay", {"action": "move_all"})
post("/api/overlay", {"id": "radio", "action": "set", "state": "off"})
time.sleep(1)
print("radio off:", windows_of(app.pid))
print("relative cfg", post("/api/overlay_cfg", {"id": "relative", "values": {"ahead": 4, "column_names": True, "opacity": 80}})["ahead"])
post("/api/overlay_cfg", {"id": "spotter", "values": {"style": "bar"}})
post("/api/overlay", {"id": "spotter", "action": "set", "state": "move"})
time.sleep(1.5)
print("bar spotter windows:", windows_of(app.pid))
shot("spotter_bar")
post("/api/overlay_cfg", {"id": "spotter", "values": {"style": "radar"}})
time.sleep(1)
shot("spotter_radar")
print("cycle_all ->", [o["state"] for o in post("/api/overlay", {"action": "cycle_all"})["overlays"]])
time.sleep(1)

edge = None
for base in (os.environ.get("PROGRAMFILES(X86)"), os.environ.get("PROGRAMFILES")):
    p = os.path.join(base or "", "Microsoft", "Edge", "Application", "msedge.exe")
    if os.path.exists(p):
        edge = p
if edge:
    out = os.path.abspath("panel.png")
    subprocess.run([edge, "--headless=new", "--disable-gpu", f"--screenshot={out}", "--window-size=1180,820",
                    "--virtual-time-budget=4000", BASE + "/panel#relative"], timeout=60)
    if os.path.exists(out):
        from PIL import Image
        buf = io.BytesIO()
        im = Image.open(out).convert("RGB")
        im.resize((im.width * 3 // 4, im.height * 3 // 4)).save(buf, "JPEG", quality=60)
        print("IMG-BEGIN panel " + base64.b64encode(buf.getvalue()).decode() + " IMG-END", flush=True)
print("edge:", edge)
# 설정 창 X 버튼 → '종료할까요?' → 아니요(안 꺼짐) → 다시 X → 예(전부 꺼짐)
import ctypes
import ctypes.wintypes as wt
u = ctypes.windll.user32
TITLE = "Race Engineer KR · 설정"


def find_win(title, cls=None):
    out = []

    @ctypes.WINFUNCTYPE(ctypes.c_bool, wt.HWND, wt.LPARAM)
    def cb(h, _):
        if u.IsWindowVisible(h):
            b = ctypes.create_unicode_buffer(256)
            u.GetWindowTextW(h, b, 256)
            c = ctypes.create_unicode_buffer(64)
            u.GetClassNameW(h, c, 64)
            if b.value == title and (cls is None or c.value == cls):
                out.append((h, c.value))
        return True
    u.EnumWindows(cb, 0)
    return out


def wait_win(title, cls=None, sec=20):
    for _ in range(sec * 4):
        w = find_win(title, cls)
        if w:
            return w[0]
        time.sleep(0.25)
    return None


def answer(button_id):
    dlg = wait_win("Race Engineer KR", "#32770", 10)
    if not dlg:
        return False
    shot("quit_dialog")
    btn = u.GetDlgItem(dlg[0], button_id)
    u.SendMessageW(btn, 0x00F5, 0, 0)             # BM_CLICK
    return True


main_w = wait_win(TITLE, None, 30)
print("설정 창:", main_w)
ok_all = True
if not main_w:
    print("설정 창을 못 찾음 (실패)")
    ok_all = False
else:
    pid = wt.DWORD()
    u.GetWindowThreadProcessId(main_w[0], ctypes.byref(pid))
    pname = subprocess.run(["tasklist", "/FI", f"PID eq {pid.value}", "/FO", "CSV", "/NH"], capture_output=True,
                           text=True, errors="replace").stdout.strip()
    print("설정 창 종류:", main_w[1], pname[:60])
    native = "msedge.exe" not in pname.lower()
    print("전용 창(WebView2) 사용:", native)
    time.sleep(3)
    shot("panel_window")
    u.PostMessageW(main_w[0], 0x0010, 0, 0)        # WM_CLOSE (X 버튼과 같음)
    if native:
        r1 = answer(7)                              # 아니요
        time.sleep(2)
        still = bool(find_win(TITLE)) and app.poll() is None
        print("물어보는 창 나옴:", r1, "· 아니요 → 설정 창 그대로:", still)
        ok_all = ok_all and r1 and still
        u.PostMessageW(main_w[0], 0x0010, 0, 0)
        r2 = answer(6)                              # 예
        print("다시 X → 예 누름:", r2)
        ok_all = ok_all and r2
gone = None
for i in range(20):
    time.sleep(1)
    if app.poll() is not None:
        gone = i + 1
        break
print("설정 창 닫은 뒤 앱 종료:", f"{gone}초 만에 꺼짐" if gone else "안 꺼짐 (실패)")
if gone is None:
    post("/api/action", {"name": "quit"})
    time.sleep(1)
    app.kill()
if not ok_all:
    gone = None
log = app.stdout.read()
print("---- app log ----")
print(log[-3000:])
if gone is None:
    sys.exit(1)
