# -*- coding: utf-8 -*-
"""0.4.12(정식) → 0.5.0(테스트) 자동 업데이트를 실제로 해 보는 테스트.
1) 정식 최신 릴리스(0.4.12)를 받아 설치 + 예전 형식 config.json(F13 질문, 키, Relative 열) + data 기록
2) 0.4.12의 업데이트 방식으로 0.5.0-test zip을 받아 덮어쓰기
3) 새 EXE를 --sim으로 켜서: 설정 패널이 뜨는지, 키·설정이 그대로인지, F13 → F5로 바뀌었는지"""
import json
import os
import subprocess
import sys
import time
import urllib.request
import zipfile
from pathlib import Path

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
REPO = "mensu101101-debug/Iracing-race-engineer-KR"
root = Path(r"C:\업그레이드 테스트")
root.mkdir(exist_ok=True)


def get(url, dest=None):
    req = urllib.request.Request(url, headers={"User-Agent": "test"})
    data = urllib.request.urlopen(req, timeout=120).read()
    if dest:
        Path(dest).write_bytes(data)
    return data


rel = json.loads(get(f"https://api.github.com/repos/{REPO}/releases/latest"))
old_zip = [a for a in rel["assets"] if a["name"].endswith(".zip")][0]
print("설치할 정식 버전:", rel["tag_name"])
get(old_zip["browser_download_url"], root / "old.zip")
zipfile.ZipFile(root / "old.zip").extractall(root)
app = root / "iRacing_Race_Engineer"
(app / "config.json").write_text(json.dumps({
    "groq_api_key": "gsk_keep_me_1234", "hotkeys": {"ask": "f13", "briefing": "f14", "strategy_push": "f15"},
    "relative_columns": ["pos", "name", "gap"], "setup_shown": True, "check_updates": False}), encoding="utf-8")
(app / "data").mkdir(exist_ok=True)
(app / "data" / "keep.txt").write_text("기록", encoding="utf-8")

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from credits import VERSION as _V
test = json.loads(get(f"https://api.github.com/repos/{REPO}/releases/tags/v{_V}-test"))
z = sorted([a for a in test["assets"] if a["name"].endswith(".zip")], key=lambda a: a["updated_at"])[-1]
print("업데이트할 테스트 버전:", test["tag_name"], z["size"])

# 0.4.12에 들어 있는 업데이트 코드 그대로 사용 (src는 지금 브랜치지만 updater.py는 0.4.12 이후 안 바뀜)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import updater  # noqa: E402
dummy = subprocess.Popen(["ping", "-n", "4", "127.0.0.1"], stdout=subprocess.DEVNULL)
os.getpid = lambda: dummy.pid
updater.APP_DIR = app
updater.download_and_install({"latest": f"v{_V}-test", "zip_url": z["browser_download_url"], "zip_size": z["size"]},
                             lambda p: None)
exe = app / "iRacing_Race_Engineer.exe"
t0 = time.time()
old_size = exe.stat().st_size
for _ in range(120):
    time.sleep(1)
    if exe.stat().st_mtime > t0 - 60 and subprocess.run(["tasklist", "/FI", "IMAGENAME eq iRacing_Race_Engineer.exe"],
                                                        capture_output=True, text=True, encoding="cp949",
                                                        errors="replace").stdout.count("iRacing_Race_Engineer.exe"):
        break
time.sleep(6)
subprocess.run(["taskkill", "/IM", "iRacing_Race_Engineer.exe", "/F"], capture_output=True)
subprocess.run(["taskkill", "/IM", "msedge.exe", "/F"], capture_output=True)
time.sleep(2)
cfg = json.loads((app / "config.json").read_text(encoding="utf-8-sig"))
print("업데이트 후 키 그대로:", cfg.get("groq_api_key") == "gsk_keep_me_1234")
print("업데이트 후 data 그대로:", (app / "data" / "keep.txt").exists())
print("단축키 바뀜:", cfg.get("hotkeys"), "v051:", cfg.get("hotkeys_v051"))

# 새 버전을 가짜 레이스로 켜서 설정 패널 확인
p = subprocess.Popen([str(exe), "--sim", "--no-voice", "--no-ai"], cwd=str(app))
ok = False
for _ in range(40):
    time.sleep(1)
    try:
        info = json.loads(urllib.request.urlopen("http://127.0.0.1:8793/api/ping", timeout=1).read())
        print("새 버전 실행 · 설정 패널 응답:", info)
        ok = True
        break
    except Exception:
        pass
time.sleep(6)
# EXE에서 설정 창이 전용 창(WebView2)으로 떴는지
import ctypes
import ctypes.wintypes as wt
u = ctypes.windll.user32
found = []


@ctypes.WINFUNCTYPE(ctypes.c_bool, wt.HWND, wt.LPARAM)
def _cb(h, _):
    if u.IsWindowVisible(h):
        b = ctypes.create_unicode_buffer(256)
        u.GetWindowTextW(h, b, 256)
        c = ctypes.create_unicode_buffer(64)
        u.GetClassNameW(h, c, 64)
        if b.value.startswith("Race Engineer KR · 설정"):
            found.append(c.value)
    return True


for _ in range(20):
    u.EnumWindows(_cb, 0)
    if found:
        break
    time.sleep(1)
native_ok = any(c.startswith("WindowsForms") for c in found)
print("EXE 설정 창:", found, "→ 전용 창" if native_ok else "→ 전용 창 아님(실패)")
st = json.loads(urllib.request.urlopen("http://127.0.0.1:8793/api/state", timeout=3).read()) if ok else {}
print("오버레이:", [(o["id"], o["state"]) for o in st.get("overlays", [])])
news_ok = False
try:
    import re as _re
    page = urllib.request.urlopen("http://127.0.0.1:8793/panel", timeout=3).read().decode("utf-8")
    tok = _re.search(r'const TOKEN="([^"]+)"', page).group(1)
    req = urllib.request.Request("http://127.0.0.1:8793/api/settings", headers={"X-Panel-Token": tok})
    sset = json.loads(urllib.request.urlopen(req, timeout=10).read())
    wn = (sset.get("meta") or {}).get("whats_new")
    news_ok = bool(wn and wn.get("body"))
    print("업데이트 알림(새로 추가된 것):", (wn or {}).get("title"), f"{len((wn or {}).get('body') or '')}자")
    news_ok = news_ok and (wn or {}).get("version") == _V
except Exception as e:
    print("업데이트 알림 확인 실패:", e)
log = app / "data" / "console_log.txt"
print("콘솔 기록 파일:", log.exists())
if log.exists():
    print(log.read_text(encoding="utf-8", errors="replace")[-1500:])
p.kill()
subprocess.run(["taskkill", "/IM", "msedge.exe", "/F"], capture_output=True)
cfg2 = json.loads((app / "config.json").read_text(encoding="utf-8-sig"))
print("새 버전 실행 후 단축키:", cfg2.get("hotkeys"), "v051:", cfg2.get("hotkeys_v051"))
good = (ok and native_ok and news_ok and cfg2.get("groq_api_key") == "gsk_keep_me_1234" and cfg2.get("hotkeys", {}).get("ask") == "f5"
        and "strategy_push" not in cfg2.get("hotkeys", {}))
print("결과:", "성공" if good else "실패")
sys.exit(0 if good else 1)
