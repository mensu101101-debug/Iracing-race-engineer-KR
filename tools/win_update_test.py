# -*- coding: utf-8 -*-
"""자동 업데이트 실제 테스트 (Windows CI).
한글·띄어쓰기 들어간 폴더에 '옛 버전'을 만들어 두고, 최신 릴리스 zip으로 업데이트가 되는지 확인:
  - 프로그램(가짜 프로세스)이 꺼질 때까지 기다리는지
  - 새 EXE로 바뀌는지, config.json(키)·data(주행 기록)는 그대로인지
  - 다 바꾼 뒤 새 EXE가 켜지는지
--old : 옛날(v0.4.8까지) 업데이트 스크립트로도 같은 테스트"""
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
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import updater  # noqa: E402

OLD = "--old" in sys.argv
app = Path(r"C:\테스트 폴더\iRacing 엔지니어" + (" old" if OLD else "")) / "iRacing_Race_Engineer"
app.mkdir(parents=True, exist_ok=True)
(app / "iRacing_Race_Engineer.exe").write_bytes(b"old exe")
(app / "config.json").write_text(json.dumps({"marker": "내 키 그대로", "groq_api_key": "gsk_test"}), encoding="utf-8")
(app / "data").mkdir(exist_ok=True)
(app / "data" / "keep.txt").write_text("주행 기록", encoding="utf-8")

rel = json.loads(urllib.request.urlopen(urllib.request.Request(
    updater.API, headers={"User-Agent": "test"}), timeout=20).read())
zips = [a for a in rel["assets"] if a["name"].endswith(".zip")]
info = {"latest": rel["tag_name"], "zip_url": zips[0]["browser_download_url"], "zip_size": zips[0]["size"]}
print("테스트할 릴리스:", info["latest"], zips[0]["name"], zips[0]["size"])

dummy = subprocess.Popen(["ping", "-n", "8", "127.0.0.1"], stdout=subprocess.DEVNULL)
t_dummy = time.time()
os.getpid = lambda: dummy.pid            # '내 프로그램' 대신 7초 뒤 꺼지는 가짜 프로세스
updater.APP_DIR = app

if OLD:                                    # v0.4.8까지 쓰던 스크립트 (지금 사용자 PC에 있는 것)
    def old_script(src, app_dir, pid, log):
        return ("@echo off\r\nchcp 65001 >nul\r\n:wait\r\n"
                f'tasklist /FI "PID eq {pid}" 2>nul | find "{pid}" >nul\r\n'
                "if not errorlevel 1 (timeout /t 1 /nobreak >nul & goto wait)\r\n"
                f'robocopy "{src}" "{app_dir}" /E /XF config.json /XD data /NFL /NDL /NJH /NJS /NP >nul\r\n'
                f'start "" "{Path(app_dir) / "iRacing_Race_Engineer.exe"}"\r\nexit\r\n')
    updater.make_script = old_script

t0 = time.time()
updater.download_and_install(info, lambda p: None)
print(f"받기·풀기 {time.time() - t0:.0f}초")

new = Path(updater.tempfile.gettempdir()) / "trl_engineer_update" / "new"
skipped = [str(p.relative_to(new)) for p in new.rglob("*")
           if (p.name == "config.json" and p.is_file()) or (p.name == "data" and p.is_dir())]
print("zip 안에서 이름이 config.json/data인 것:", skipped or "없음")

exe = app / "iRacing_Race_Engineer.exe"
ok_swap = False
for _ in range(120):
    if exe.stat().st_size > 1000:
        ok_swap = True
        break
    time.sleep(1)
t_swap = time.time()
time.sleep(5)
running = "iRacing_Race_Engineer.exe" in subprocess.run(
    ["tasklist", "/FI", "IMAGENAME eq iRacing_Race_Engineer.exe"], capture_output=True, text=True,
    encoding="cp949", errors="replace").stdout
cfg = json.loads((app / "config.json").read_text(encoding="utf-8"))
log = Path(updater.tempfile.gettempdir()) / "trl_engineer_update" / "update_log.txt"
print("EXE 바뀜:", ok_swap, f"(가짜 프로그램 꺼진 뒤 {t_swap - t_dummy - 7:.0f}초)")
print("가짜 프로그램 기다렸나:", dummy.poll() is not None)
print("config.json 그대로:", cfg.get("marker") == "내 키 그대로" and cfg.get("groq_api_key") == "gsk_test")
print("data 그대로:", (app / "data" / "keep.txt").exists())
print("_internal 있음:", (app / "_internal").exists(), " 사용법.txt:", (app / "사용법.txt").exists())
print("새 EXE 켜짐:", running)
if log.exists():
    print("---- update_log ----")
    print(log.read_text(encoding="utf-8", errors="replace")[-1500:])
subprocess.run(["taskkill", "/IM", "iRacing_Race_Engineer.exe", "/F"], capture_output=True)
result = ok_swap and cfg.get("marker") == "내 키 그대로" and (app / "data" / "keep.txt").exists() and running
print("결과:", "성공" if result else "실패")
