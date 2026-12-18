# -*- coding: utf-8 -*-
"""설정 패널 (웹 화면 앱 창).

- 이 프로그램이 내 PC 안에만 작은 웹서버를 열고(127.0.0.1:8793), Edge '앱 창'으로 띄움
  (주소창 없는 프로그램 창처럼 보임. Edge가 없으면 기본 브라우저)
- 오버레이 카드의 버튼: 꺼짐 → 켜짐(클릭 통과) → 이동 모드 → 꺼짐
- 구성(Relative 열 · 연료 창 줄 · SR 색 · 투명도), 스포터, 자동 음성, 고급 설정(예전 설정 창)
- 안전: 127.0.0.1에서만 열리고, 바꾸는 요청은 이번 실행에서만 쓰는 비밀 토큰이 있어야 받음
  (다른 웹사이트가 몰래 설정을 바꾸지 못하게). API 키는 이 패널로 주고받지 않음"""

import json
import os
import queue
import secrets
import subprocess
import sys
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

APP_ID = "trl-race-engineer-panel"
DEFAULT_PORT = 8793

# 패널에서 바꿀 수 있는 설정 (여기 없는 키는 무시)
EDITABLE = {"relative_columns", "fuel_rows", "sr_colors", "spotter_autohide", "overlay_alpha",
            "panel_on_start", "voice_auto_briefing_s"}


def edge_path():
    if sys.platform != "win32":
        return None
    cands = []
    for env in ("PROGRAMFILES(X86)", "PROGRAMFILES", "LOCALAPPDATA"):
        base = os.environ.get(env)
        if base:
            cands.append(os.path.join(base, "Microsoft", "Edge", "Application", "msedge.exe"))
            cands.append(os.path.join(base, "Google", "Chrome", "Application", "chrome.exe"))
    for c in cands:
        if os.path.exists(c):
            return c
    return None


def open_app_window(url, data_dir):
    """주소창 없는 앱 창으로 열기. 안 되면 기본 브라우저."""
    exe = edge_path()
    if exe:
        try:
            prof = os.path.join(str(data_dir), "panel_browser")
            subprocess.Popen([exe, f"--app={url}", "--window-size=1180,820", f"--user-data-dir={prof}",
                              "--no-first-run", "--no-default-browser-check", "--disable-features=Translate"],
                             close_fds=True)
            return True
        except Exception as e:
            print(f"[패널] 앱 창 열기 실패 → 브라우저로: {e}")
    webbrowser.open(url)
    return True


def try_existing(port, data_dir):
    """이미 실행 중이면 그 프로그램의 패널을 열고 True (이번 실행은 끝내면 됨)."""
    import urllib.request
    try:
        r = urllib.request.urlopen(f"http://127.0.0.1:{port}/api/ping", timeout=0.6)
        info = json.loads(r.read().decode("utf-8"))
        if info.get("app") == APP_ID:
            open_app_window(f"http://127.0.0.1:{port}/panel", data_dir)
            return True
    except Exception:
        pass
    return False


class UiBridge:
    """웹서버 스레드 → tkinter 메인 스레드로 일을 넘김 (tkinter는 메인 스레드에서만 만져야 함)."""

    def __init__(self, root):
        self.root = root
        self.q = queue.Queue()
        root.after(40, self._pump)

    def _pump(self):
        try:
            while True:
                fn, box, ev = self.q.get_nowait()
                try:
                    box["v"] = fn()
                except Exception as e:
                    box["e"] = e
                ev.set()
        except queue.Empty:
            pass
        self.root.after(40, self._pump)

    def call(self, fn, timeout=3.0):
        box, ev = {}, threading.Event()
        self.q.put((fn, box, ev))
        if not ev.wait(timeout):
            raise TimeoutError("화면이 바빠서 응답이 늦어요")
        if "e" in box:
            raise box["e"]
        return box.get("v")


class Panel:
    def __init__(self, cfg, ov, engine, voice, actions, version, save_cfg, data_dir):
        self.cfg, self.ov, self.engine, self.voice = cfg, ov, engine, voice
        self.actions = actions            # 이름 → 함수 (메인 스레드에서 실행)
        self.version = version
        self.save_cfg = save_cfg
        self.data_dir = data_dir
        self.port = int(cfg.get("panel_port", DEFAULT_PORT) or DEFAULT_PORT)
        self.token = secrets.token_urlsafe(18)
        self.ui = UiBridge(ov.root)
        self.httpd = None

    @property
    def url(self):
        return f"http://127.0.0.1:{self.port}/panel"

    def open(self):
        open_app_window(self.url, self.data_dir)

    # ------------------------------------------------------------ 데이터
    def state(self):
        from overlay import FUEL_ROWS
        from relative_window import COLUMNS, DEFAULT_COLUMNS
        from setup_wizard import SetupWizard
        v = self.engine.view()
        meta, s = v.get("meta") or {}, v.get("state") or {}
        c = self.cfg
        return {
            "app": APP_ID, "version": self.version,
            "connected": bool(v.get("connected")), "driving": bool(s.get("driving")),
            "track": meta.get("track"), "car": meta.get("car"), "session": s.get("session_type"),
            "muted": bool(getattr(self.voice, "muted", False)),
            "overlays": self.ui.call(self.ov.modes.list),
            "config": {
                "relative_columns": c.get("relative_columns") or DEFAULT_COLUMNS,
                "fuel_rows": c.get("fuel_rows") or [k for k, _, _ in FUEL_ROWS],
                "sr_colors": c.get("sr_colors", True),
                "spotter_autohide": c.get("spotter_autohide", True),
                "overlay_alpha": c.get("overlay_alpha", 0.88),
                "panel_on_start": c.get("panel_on_start", True),
                "voice_auto_briefing_s": int(c.get("voice_auto_briefing_s", 0) or 0),
                "auto": {k: bool(c.get(k, d)) for k, _, _, d in SetupWizard.AUTO_ITEMS},
                "hotkeys": dict({"panel": "f20", "overlay_move": "f21"}, **(c.get("hotkeys") or {})),
            },
            "meta": {
                "columns": [{"id": k, "name": n} for k, n, _ in COLUMNS],
                "fuel_rows": [{"id": k, "name": n} for k, n, _ in FUEL_ROWS],
                "auto": [{"id": k, "name": n, "desc": d} for k, n, d, _ in SetupWizard.AUTO_ITEMS],
            },
        }

    def set_config(self, values):
        from setup_wizard import SetupWizard
        auto_keys = {k for k, _, _, _ in SetupWizard.AUTO_ITEMS}
        clean = {}
        for k, val in (values or {}).items():
            if k in EDITABLE or k in auto_keys:
                clean[k] = val
        if "overlay_alpha" in clean:
            clean["overlay_alpha"] = max(0.3, min(1.0, float(clean["overlay_alpha"])))
        if "voice_auto_briefing_s" in clean:
            clean["voice_auto_briefing_s"] = max(0, min(1800, int(clean["voice_auto_briefing_s"])))
        if not clean:
            return {}
        self.cfg.update(clean)
        self.save_cfg(clean)

        def apply():
            ov = self.ov
            if "relative_columns" in clean:
                ov.relative.layout_columns()
            if "fuel_rows" in clean:
                ov.layout_rows()
            if "overlay_alpha" in clean:
                ov.set_alpha(clean["overlay_alpha"])
            if "spotter_autohide" in clean:
                ov.spotter._last = None
        self.ui.call(apply)
        return clean

    # ------------------------------------------------------------ 서버
    def start(self):
        panel = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _send(self, code, body, ctype="application/json; charset=utf-8"):
                if isinstance(body, (dict, list)):
                    body = json.dumps(body, ensure_ascii=False)
                if isinstance(body, str):
                    body = body.encode("utf-8")
                self.send_response(code)
                self.send_header("Content-Type", ctype)
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def _host_ok(self):
                host = (self.headers.get("Host") or "").split(":")[0]
                return host in ("127.0.0.1", "localhost")

            def do_GET(self):
                if not self._host_ok():
                    return self._send(403, {"error": "host"})
                path = self.path.split("?")[0]
                if path in ("/", "/panel"):
                    from panel_page import PAGE
                    return self._send(200, PAGE.replace("__TOKEN__", panel.token), "text/html; charset=utf-8")
                if path == "/api/ping":
                    return self._send(200, {"app": APP_ID, "version": panel.version})
                if path == "/api/state":
                    try:
                        return self._send(200, panel.state())
                    except Exception as e:
                        return self._send(500, {"error": str(e)})
                return self._send(404, {"error": "not found"})

            def do_POST(self):
                if not self._host_ok() or self.headers.get("X-Panel-Token") != panel.token:
                    return self._send(403, {"error": "token"})
                try:
                    n = int(self.headers.get("Content-Length") or 0)
                    data = json.loads(self.rfile.read(n).decode("utf-8") or "{}") if n else {}
                except Exception:
                    return self._send(400, {"error": "json"})
                path = self.path.split("?")[0]
                try:
                    if path == "/api/overlay":
                        oid, act = data.get("id"), data.get("action", "cycle")
                        m = panel.ov.modes
                        if act == "cycle":
                            panel.ui.call(lambda: m.cycle(oid))
                        elif act == "set":
                            panel.ui.call(lambda: m.set(oid, data.get("state")))
                        elif act == "move_all":
                            panel.ui.call(m.move_all)
                        return self._send(200, {"overlays": panel.ui.call(m.list)})
                    if path == "/api/config":
                        return self._send(200, {"saved": panel.set_config(data)})
                    if path == "/api/action":
                        name = data.get("name")
                        fn = panel.actions.get(name)
                        if not fn:
                            return self._send(404, {"error": "unknown action"})
                        panel.ui.call(lambda: fn(*(data.get("args") or [])))
                        return self._send(200, {"ok": True})
                except Exception as e:
                    return self._send(500, {"error": str(e)})
                return self._send(404, {"error": "not found"})

        try:
            self.httpd = ThreadingHTTPServer(("127.0.0.1", self.port), Handler)
        except OSError as e:
            print(f"[패널] 포트 {self.port}을 열 수 없음: {e}")
            return False
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()
        print(f"[패널] 설정 패널: {self.url}")
        return True
