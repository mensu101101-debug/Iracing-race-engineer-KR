# -*- coding: utf-8 -*-
"""업데이트 확인 · 자동 업데이트.
- 켤 때 GitHub에서 최신 릴리스 버전을 확인 (5초 안에 답이 없으면 그냥 넘어감)
- 지금 버전보다 높으면 알림 창: [지금 업데이트] [다운로드 페이지] [나중에]
- 지금 업데이트 (EXE 버전만): 새 zip을 받아 풀고 → 프로그램을 끈 뒤 파일을 바꾸고 → 다시 켬
  config.json(키·설정)과 data 폴더(주행 기록)는 그대로 둠"""

import json
import os
import subprocess
import sys
import tempfile
import threading
import tkinter as tk
import urllib.request
import webbrowser
import zipfile
from pathlib import Path

from credits import APP_NAME, EXE_NAME, GITHUB_REPO, VERSION
from paths import APP_DIR, FROZEN

API = f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest"
PAGE = f"https://github.com/{GITHUB_REPO}/releases/latest"


def _ver(text):
    """'v0.2.0' → (0, 2, 0)"""
    try:
        return tuple(int(x) for x in str(text).lstrip("vV").split("."))
    except Exception:
        return (0,)


def check(timeout=5):
    """최신 릴리스 정보. 새 버전이 없거나 확인 실패면 None."""
    req = urllib.request.Request(API, headers={"User-Agent": f"iRacing-Race-Engineer/{VERSION}",
                                               "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        rel = json.loads(r.read().decode("utf-8"))
    latest = rel.get("tag_name", "")
    zips = [a for a in rel.get("assets", []) if a.get("name", "").lower().endswith(".zip")]
    info = {"latest": latest, "current": f"v{VERSION}", "page": rel.get("html_url") or PAGE,
            "notes": (rel.get("body") or "").strip(),
            "zip_url": zips[0]["browser_download_url"] if zips else None,
            "zip_size": zips[0].get("size", 0) if zips else 0}
    return info if _ver(latest) > _ver(VERSION) else None


def check_async(on_new):
    """백그라운드에서 확인하고, 새 버전이 있으면 on_new(info) 호출."""
    def run():
        try:
            info = check()
            if info:
                print(f"[업데이트] 새 버전 {info['latest']} 있음 (지금 {info['current']})")
                on_new(info)
            else:
                print(f"[업데이트] 최신 버전이야 (v{VERSION})")
        except Exception as e:
            print(f"[업데이트] 확인 실패 (인터넷 확인): {str(e)[:80]}")
    threading.Thread(target=run, daemon=True).start()


def download_and_install(info, progress=None):
    """새 zip을 받아서 풀고, 프로그램이 꺼진 뒤 파일을 바꿔 다시 켜는 스크립트를 실행. 성공하면 True."""
    tmp = Path(tempfile.gettempdir()) / "trl_engineer_update"
    if tmp.exists():
        import shutil
        shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(parents=True)
    zpath = tmp / "update.zip"
    req = urllib.request.Request(info["zip_url"], headers={"User-Agent": f"iRacing-Race-Engineer/{VERSION}"})
    with urllib.request.urlopen(req, timeout=30) as r, open(zpath, "wb") as f:
        total = int(r.headers.get("Content-Length") or info.get("zip_size") or 0)
        done = 0
        while True:
            chunk = r.read(1 << 20)
            if not chunk:
                break
            f.write(chunk)
            done += len(chunk)
            if progress and total:
                progress(done / total)
    out = tmp / "new"
    with zipfile.ZipFile(zpath) as z:
        z.extractall(out)
    # zip 안의 실행 파일이 있는 폴더 찾기
    exe = next(out.rglob(f"{EXE_NAME}.exe"), None)
    if exe is None:
        raise RuntimeError(f"받은 파일 안에 {EXE_NAME}.exe가 없음")
    src = exe.parent
    bat = tmp / "apply_update.bat"
    log = tmp / "update_log.txt"
    bat.write_text(make_script(src, APP_DIR, os.getpid(), log), encoding="utf-8")
    subprocess.Popen(["cmd", "/c", str(bat)], creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0))
    return True


def make_script(src, app_dir, pid, log):
    """프로그램이 꺼질 때까지 기다렸다가 새 파일로 바꾸고 다시 켜는 배치 파일 내용.
    - 내 프로그램(pid)이 꺼질 때까지 최대 60초 기다림 (안 꺼져도 60초 뒤엔 진행)
    - 앱 폴더 맨 위의 config.json(키·설정)과 data 폴더(주행 기록)는 건드리지 않음
      (이름이 같은 파일·폴더가 프로그램 부품 안에 있어도 그건 정상적으로 바뀜)
    - 파일이 잠겨 있으면 1초 간격으로 5번만 다시 시도 (예전엔 끝없이 기다릴 수 있었음)
    - 복사에 실패하면 창을 닫지 않고 안내를 보여 줌"""
    exe = Path(app_dir) / f"{EXE_NAME}.exe"
    return (
        "@echo off\r\n"
        "chcp 65001 >nul\r\n"
        f"echo {APP_NAME} 업데이트 중... 이 창은 자동으로 닫혀요.\r\n"
        "set n=0\r\n"
        ":wait\r\n"
        f'tasklist /FI "PID eq {pid}" /NH 2>nul | find " {pid} " >nul\r\n'
        "if errorlevel 1 goto copy\r\n"
        "set /a n+=1\r\n"
        "if %n% GEQ 60 goto copy\r\n"
        "ping -n 2 127.0.0.1 >nul\r\n"
        "goto wait\r\n"
        ":copy\r\n"
        f'echo %date% %time% 복사 시작 >> "{log}"\r\n'
        f'robocopy "{src}" "{app_dir}" /E /R:5 /W:1 /XF "{Path(src) / "config.json"}" /XD "{Path(src) / "data"}" '
        f'/NP /NDL /NJH >> "{log}"\r\n'
        "if errorlevel 8 goto fail\r\n"
        f'echo %date% %time% 복사 끝 >> "{log}"\r\n'
        f'start "" "{exe}"\r\n'
        "exit\r\n"
        ":fail\r\n"
        f'echo %date% %time% 복사 실패 >> "{log}"\r\n'
        "echo.\r\n"
        "echo 업데이트 파일을 복사하지 못했어요. (프로그램이 아직 켜져 있거나 백신이 막았을 수 있어요)\r\n"
        "echo 깃허브 Releases 페이지에서 새 zip을 받아 직접 덮어써 주세요. config.json과 data 폴더는 그대로 두세요.\r\n"
        f'echo 기록: "{log}"\r\n'
        "pause\r\n"
        "exit\r\n")


class UpdateDialog:
    """새 버전 알림 창."""

    def __init__(self, master, info, on_quit):
        self.info, self.on_quit = info, on_quit
        F = lambda s, w="normal": ("Malgun Gothic", s, w)
        w = self.win = tk.Toplevel(master)
        w.title("업데이트")
        w.configure(bg="#151515")
        w.attributes("-topmost", True)
        w.resizable(False, False)
        tk.Label(w, text="새 버전이 있어요", fg="#FF7500", bg="#151515", font=F(14, "bold")).pack(
            anchor="w", padx=20, pady=(16, 0))
        tk.Label(w, text=f"지금 {info['current']}  →  최신 {info['latest']}", fg="#F2F2F2", bg="#151515",
                 font=F(11)).pack(anchor="w", padx=20, pady=(4, 6))
        notes = info["notes"][:600] or "(변경 내용 없음)"
        t = tk.Text(w, width=60, height=8, bg="#1F1F1F", fg="#CFCFCF", relief="flat", font=F(9), wrap="word")
        t.insert("1.0", notes)
        t.configure(state="disabled")
        t.pack(padx=20)
        self.status = tk.Label(w, text="config.json(키·설정)과 주행 기록은 그대로 남아요.", fg="#9A9A9A",
                               bg="#151515", font=F(9))
        self.status.pack(anchor="w", padx=20, pady=(6, 0))
        b = tk.Frame(w, bg="#151515")
        b.pack(fill="x", padx=20, pady=14)
        can_auto = FROZEN and info.get("zip_url") and sys.platform == "win32"
        self.go = tk.Button(b, text="지금 업데이트" if can_auto else "다운로드 페이지 열기",
                            command=self.update if can_auto else self.open_page,
                            bg="#FF7500", fg="black", relief="flat", font=F(10, "bold"), padx=14, pady=3)
        self.go.pack(side="right")
        if can_auto:
            tk.Button(b, text="다운로드 페이지", command=self.open_page, bg="#333333", fg="#F2F2F2",
                      relief="flat", font=F(9), padx=10, pady=3).pack(side="right", padx=6)
        tk.Button(b, text="나중에", command=w.destroy, bg="#333333", fg="#F2F2F2", relief="flat",
                  font=F(9), padx=10, pady=3).pack(side="right")

    def open_page(self):
        webbrowser.open(self.info["page"])
        self.win.destroy()

    def update(self):
        self.go.configure(state="disabled")
        self.status.configure(text="받는 중... 0%", fg="#FF7500")

        def prog(p):
            self.win.after(0, lambda: self.status.configure(text=f"받는 중... {int(p * 100)}%"))

        def run():
            try:
                download_and_install(self.info, prog)
                self.win.after(0, lambda: self.status.configure(text="설치 준비 끝. 프로그램을 껐다가 새 버전으로 다시 켤게요."))
                self.win.after(1500, self.on_quit)
            except Exception as e:
                msg = f"업데이트 실패: {str(e)[:80]} → '다운로드 페이지'에서 직접 받아주세요."
                self.win.after(0, lambda: (self.status.configure(text=msg, fg="#FF4D4D"),
                                           self.go.configure(state="normal")))
        threading.Thread(target=run, daemon=True).start()
