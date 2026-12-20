# -*- coding: utf-8 -*-
"""설정 패널 (웹 화면 앱 창) — 모든 설정이 여기 한곳에.

- 이 프로그램이 내 PC 안에만 작은 웹서버를 열고(127.0.0.1:8793), Edge '앱 창'으로 띄움
  (주소창 없는 프로그램 창처럼 보임. Edge가 없으면 기본 브라우저)
- 왼쪽: 오버레이(연료 계산기 · Relative · AI 무전 · 스포터) + 설정(AI 키 · 목소리 · 단축키 · 마이크 ·
  자동 음성 · 단어집 · 색 · 셋업 가림막 · 팀/도구)
- 오버레이마다 탭: 배치 · 보이기 · 일반 · 내용 · 헤더
- 안전: 127.0.0.1에서만 열리고, 바꾸는 요청은 이번 실행에서만 쓰는 비밀 토큰이 있어야 받음.
  API 키는 패널에 다시 보여 주지 않음 (끝 4자리만). 새 키를 넣을 때만 받음"""
from i18n import _t, _f  # noqa: E402  (언어: 한국어/English)

import asyncio
import json
import os
import queue
import secrets
import subprocess
import sys
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import ovcfg

APP_ID = "trl-race-engineer-panel"
DEFAULT_PORT = 8793

SECRET_KEYS = ["groq_api_key", "gemini_api_key", "anthropic_api_key", "openai_api_key", "elevenlabs_api_key",
               "typecast_api_key"]
# 패널에서 바꿀 수 있는 일반 설정 (여기 없는 키는 무시)
SETTINGS_KEYS = {
    "welcome_v05_done", "seen_version", "language", "ai_personality", "ai_humor", "tmi_level",
    "ai_mode", "claude_model", "openai_models",
    "audio_output_device", "edge_voice", "edge_rate", "output_gain", "radio_effect", "tts_compact",
    "voice_engine", "gemini_voice", "elevenlabs_voice_id", "typecast_voice_id",
    "audio_input_device", "stt_engine", "mic_silence_seconds", "whisper_model",
    "glossary_terms", "glossary_fixes", "glossary_fuzzy",
    "colors", "class_colors", "other_class_text", "sr_colors",
    "cover_mode", "cover_size", "cover_x", "cover_y", "cover_bg", "cover_bg_color", "cover_bg_opacity",
    "hotkeys", "voice_auto_briefing_s", "panel_on_start", "check_updates", "show_console",
}
SAMPLE = _t('이번 랩 박스, 박스. 연료 사십오 리터 넣을 거야. 앞차랑 일 점 이 초.')


def edge_path():
    if sys.platform != "win32":
        return None
    for env in ("PROGRAMFILES(X86)", "PROGRAMFILES", "LOCALAPPDATA"):
        base = os.environ.get(env)
        if not base:
            continue
        for p in (("Microsoft", "Edge", "Application", "msedge.exe"), ("Google", "Chrome", "Application", "chrome.exe")):
            c = os.path.join(base, *p)
            if os.path.exists(c):
                return c
    return None


PANEL_TITLE = _t('Race Engineer KR · 설정')


def open_native_window(url, data_dir):
    """설정 전용 창(WebView2) 띄우기 → 프로세스. 못 쓰면 None."""
    if sys.platform != "win32":
        return None
    try:
        import importlib.util
        if importlib.util.find_spec("webview") is None:
            return None
        frozen = getattr(sys, "frozen", False)
        cmd = [sys.executable] + ([] if frozen else [os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                                                   "main.py")])
        return subprocess.Popen(cmd + ["--panel-window", url, str(data_dir)], close_fds=True,
                                creationflags=0x08000000)       # 검은 창 없이
    except Exception as e:
        print(f"[패널] 전용 창 실패 → Edge로: {e}")
        return None


def open_app_window(url, data_dir):
    """주소창 없는 앱 창으로 열기 → 띄운 프로세스(없으면 None). 안 되면 기본 브라우저."""
    exe = edge_path()
    if exe:
        try:
            prof = os.path.join(str(data_dir), "panel_browser")
            return subprocess.Popen([exe, f"--app={url}", "--window-size=1240,860", f"--user-data-dir={prof}",
                                     "--no-first-run", "--no-default-browser-check", "--disable-features=Translate"],
                                    close_fds=True)
        except Exception as e:
            print(f"[패널] 앱 창 열기 실패 → 브라우저로: {e}")
    webbrowser.open(url)
    return None


def focus_existing_window():
    """이미 떠 있는 설정 패널 창을 앞으로 (Windows). 찾으면 True."""
    if sys.platform != "win32":
        return False
    import ctypes
    import ctypes.wintypes as wt
    u = ctypes.windll.user32
    found = []

    @ctypes.WINFUNCTYPE(ctypes.c_bool, wt.HWND, wt.LPARAM)
    def cb(h, _):
        if u.IsWindowVisible(h):
            buf = ctypes.create_unicode_buffer(256)
            u.GetWindowTextW(h, buf, 256)
            if buf.value.startswith(PANEL_TITLE):
                found.append(h)
                return False
        return True
    u.EnumWindows(cb, 0)
    if not found:
        return False
    h = found[0]
    u.ShowWindow(h, 9)                   # 최소화돼 있으면 되살림
    u.SetForegroundWindow(h)
    return True


def try_existing(port, data_dir):
    """이미 실행 중이면 그 프로그램의 패널을 열고 True (이번 실행은 끝내면 됨)."""
    import urllib.request
    try:
        r = urllib.request.urlopen(f"http://127.0.0.1:{port}/api/ping", timeout=0.6)
        if json.loads(r.read().decode("utf-8")).get("app") == APP_ID:
            if not focus_existing_window():
                urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{port}/api/reopen", data=b"{}",
                                                              method="POST"), timeout=2)
            return True
    except Exception:
        pass
    return False


def _vkey(v):
    try:
        return tuple(int(x) for x in str(v).split("-")[0].split("."))
    except ValueError:
        return (0,)


_PAGE_CACHE = None


def page_html():
    """설정 창 HTML. 영어면 한국어 글자 덩어리를 page_en.json으로 바꿔서 (긴 것부터)."""
    global _PAGE_CACHE
    if _PAGE_CACHE is None:
        from panel_page import PAGE
        from i18n import is_en
        page = PAGE
        if is_en():
            try:
                from paths import resource
                d = json.loads(resource("page_en.json").read_text(encoding="utf-8"))
                import re as _re

                def _sub(m):
                    raw = m.group(0)
                    k = raw.strip()
                    if k not in d:
                        return raw
                    i = raw.index(k)
                    return raw[:i] + d[k] + raw[i + len(k):]
                page = _re.sub("[^\"'`<>{}\n$\\\\]*[\uac00-\ud7a3][^\"'`<>{}\n$\\\\]*", _sub, page)
                page = page.replace('<html lang="ko">', '<html lang="en">')
            except Exception as e:
                print(f"[language] page_en.json: {e}")
        _PAGE_CACHE = page
    return _PAGE_CACHE


def whats_new(version, seen=None):
    """RELEASE_NOTES.md에서 '본 버전(seen)'보다 새 버전들 부분 (업데이트 후 '새로 추가된 것' 알림).
    0.4에서 바로 0.5.1로 오면 0.5.1 + 0.5.0 내용을 같이 보여 줌."""
    try:
        from paths import resource
        from i18n import is_en
        text = resource("RELEASE_NOTES_EN.md" if is_en() else "RELEASE_NOTES.md").read_text(encoding="utf-8")
    except Exception:
        return None
    import re as _re
    parts = []
    for m in _re.finditer(r"^## iRacing Race Engineer KR v([0-9.]+)[^\n]*$", text, _re.M):
        v = m.group(1)
        if _vkey(v) > _vkey(version) or (seen and _vkey(v) <= _vkey(seen)):
            continue
        j = text.find("\n---", m.start())
        body = text[m.start():j if j > 0 else None].strip().splitlines()
        title = body[0].lstrip("# ").strip()
        rest = [l for l in body[1:] if not l.startswith(_t('제작:')) and _t('버그 제보') not in l]
        parts.append((v, title, "\n".join(rest).strip()))
        if len(parts) >= 3:
            break
    if not parts:
        return None
    if len(parts) == 1:
        return {"version": version, "title": parts[0][1], "body": parts[0][2]}
    body = "\n\n".join(f"### ★ v{v} — {t.split('—', 1)[-1].strip()}\n{b}" for v, t, b in parts)
    return {"version": version, "title": _f('v{0} → v{1}에서 바뀐 것', parts[-1][0], version), "body": body}


def mask(v):
    v = (v or "").strip()
    return ("•••• " + v[-4:]) if len(v) > 8 else (_t('설정됨') if v else "")


_EXAMPLE = None


def _typed(values):
    """화면에서 온 값을 config.example.json의 종류(숫자 · 켜기/끄기 · 글자)에 맞춤.
    빈 값(None)이나 숫자가 아닌 숫자 칸은 버림 → 저장 오류·나중에 음성/계산 오류 방지."""
    global _EXAMPLE
    if _EXAMPLE is None:
        try:
            from paths import resource
            _EXAMPLE = json.loads(resource("config.example.json").read_text(encoding="utf-8-sig"))
        except Exception:
            _EXAMPLE = {}
    out = {}
    for k, v in values.items():
        d = _EXAMPLE.get(k)
        if v is None:
            if k not in _EXAMPLE or d is None:
                out[k] = None                 # 예: 장치 '기본값'
            elif isinstance(d, str):
                out[k] = ""
            continue
        try:
            if isinstance(d, bool):
                v = v if isinstance(v, bool) else str(v).strip().lower() in ("1", "true", "on", "yes")
            elif isinstance(d, int):
                v = int(round(float(v)))
            elif isinstance(d, float):
                v = float(v)
                if v != v or v in (float("inf"), float("-inf")):
                    continue
            elif isinstance(d, str) and not isinstance(v, str):
                v = str(v)
        except (TypeError, ValueError):
            continue
        out[k] = v
    return out


class UiBridge:
    """웹서버 스레드 → tkinter 메인 스레드로 일을 넘김 (tkinter는 메인 스레드에서만 만져야 함)."""

    def __init__(self, root):
        self.root = root
        self.q = queue.Queue()
        self.busy = None
        self.last_pump = time.time()
        root.after(40, self._pump)
        threading.Thread(target=self._watch, daemon=True, name="ui_watch").start()

    def _pump(self):
        self.last_pump = time.time()
        try:
            for _ in range(100):
                try:
                    fn, box, ev = self.q.get_nowait()
                except queue.Empty:
                    break
                self.busy = (fn, time.time())
                try:
                    box["v"] = fn()
                except BaseException as e:            # 어떤 오류여도 이 연결 고리는 안 끊기게
                    box["e"] = e if isinstance(e, Exception) else RuntimeError(repr(e))
                    if not isinstance(e, Exception):
                        import traceback
                        print("[패널] 화면 작업 중 큰 오류:", "".join(traceback.format_exception(e)), flush=True)
                finally:
                    self.busy = None
                    ev.set()
        finally:
            try:
                self.root.after(40, self._pump)
            except Exception as e:
                print(f"[패널] 화면 연결 끊김: {e}", flush=True)

    def _watch(self):
        """화면 작업 하나가 5초 넘게 안 끝나면 그 위치를 기록 (원인 찾기용)."""
        import traceback
        reported = None
        while True:
            time.sleep(1)
            b = self.busy
            if b and time.time() - b[1] > 5 and b is not reported:
                reported = b
                frames = sys._current_frames()
                main = frames.get(threading.main_thread().ident)
                where = "".join(traceback.format_stack(main)[-12:]) if main else "?"
                print(f"[패널] 화면 작업이 {time.time() - b[1]:.0f}초째 안 끝남: {getattr(b[0], '__name__', b[0])}\n{where}",
                      flush=True)
            if not b and time.time() - self.last_pump > 5 and self.q.qsize():
                print(f"[패널] 화면 작업 줄이 {self.q.qsize()}개 쌓였는데 처리가 안 됨", flush=True)
                time.sleep(10)

    def call(self, fn, timeout=4.0):
        box, ev = {}, threading.Event()
        self.q.put((fn, box, ev))
        if not ev.wait(timeout):
            raise TimeoutError(_t('화면이 바빠서 응답이 늦어요'))
        if "e" in box:
            raise box["e"]
        return box.get("v")


class Panel:
    def __init__(self, cfg, ov, engine, voice, actions, version, save_cfg, data_dir, hooks=None):
        self.cfg, self.ov, self.engine, self.voice = cfg, ov, engine, voice
        self.actions = actions            # 이름 → 함수 (메인 스레드에서 실행)
        self.version = version
        self.save_cfg = save_cfg
        self.data_dir = data_dir
        self.hooks = hooks or {}          # apply_settings, get_wheel, session_classes, cover_test
        self.port = int(cfg.get("panel_port", DEFAULT_PORT) or DEFAULT_PORT)
        self.token = secrets.token_urlsafe(18)
        self.ui = UiBridge(ov.root)
        self.httpd = None
        self._edge_voices = None
        self._mic = {"running": False, "level": 0, "done": True, "ok": None, "msg": ""}
        # 설정 패널 = 프로그램 본체 창: 패널을 닫으면 프로그램도 끝 (iOverlay처럼)
        self.proc = None
        self.proc_started = 0.0
        self.last_seen = 0.0
        self.closing_at = None
        self.edge_only = False            # 전용 창을 못 쓰면 Edge 앱 창으로
        self.proc_native = False
        self.proc_url = None
        threading.Thread(target=self._watch_window, daemon=True).start()

    @property
    def url(self):
        return f"http://127.0.0.1:{self.port}/panel"

    def open(self, page=None):
        """패널 열기. 이미 떠 있으면 앞으로 가져옴."""
        if self.proc is not None and self.proc.poll() is None and focus_existing_window():
            return
        if focus_existing_window():
            return
        url = self.url + (f"#{page}" if page else "")
        p = None if self.edge_only else open_native_window(url, self.data_dir)
        self.proc_native = p is not None
        if p is None:
            p = open_app_window(url, self.data_dir)
        if p is not None:
            self.proc, self.proc_started, self.proc_url = p, time.time(), url

    def close_window(self):
        """프로그램을 끝낼 때 패널 창도 닫음."""
        try:
            if self.proc is not None and self.proc.poll() is None:
                self.proc.terminate()
        except Exception:
            pass

    def _closed(self, why):
        print(f"[패널] 설정 창이 닫혀서 프로그램을 끝내요 ({why})")
        fn = self.hooks.get("quit")
        if fn:
            fn()

    def _watch_window(self):
        """패널 창(Edge 앱 창)이 닫히면 프로그램도 끝냄.
        - 띄운 Edge 프로세스가 끝나면 (3초 안에 바로 끝나면 이미 떠 있던 창에 넘긴 것이라 무시)
        - 또는 창이 닫힐 때 보내는 신호를 받고 3초 안에 다시 연결이 없으면 (새로고침은 바로 다시 연결됨)"""
        while True:
            time.sleep(1)
            try:
                p = self.proc
                if p is not None and p.poll() is not None:
                    self.proc = None
                    if self.proc_native and p.returncode != 0:      # 전용 창 못 씀/오류 → Edge로 다시
                        print(f"[패널] 전용 설정 창을 못 써서(코드 {p.returncode}) Edge 창으로 열어요")
                        self.edge_only = True
                        q = open_app_window(self.proc_url or self.url, self.data_dir)
                        if q is not None:
                            self.proc, self.proc_started, self.proc_native = q, time.time(), False
                        continue
                    if self.proc_native:                          # 전용 창은 '예'를 눌러야 0으로 닫힘
                        self._closed(_t('설정 창 종료'))
                        return
                    if time.time() - self.proc_started > 3:
                        self._closed(_t('창 닫힘'))
                        return
                if self.closing_at and time.time() - self.closing_at > 3 and self.last_seen < self.closing_at:
                    self._closed(_t('창 닫힘 신호'))
                    return
            except Exception as e:
                print(f"[패널] 창 감시: {e}")

    # ------------------------------------------------------------ 저장 · 적용
    def _save_apply(self, values):
        if not values:
            return {}
        self.cfg.update(values)
        self.save_cfg(values)
        fn = self.hooks.get("apply_settings")
        if fn:
            self.ui.call(lambda: fn(dict(values)), timeout=8)
        return values

    # ------------------------------------------------------------ 데이터
    def state(self):
        v = self.engine.view()
        meta, s = v.get("meta") or {}, v.get("state") or {}
        return {
            "app": APP_ID, "version": self.version,
            "connected": bool(v.get("connected")), "driving": bool(s.get("driving")),
            "track": meta.get("track"), "car": meta.get("car"), "session": s.get("session_type"),
            "muted": bool(getattr(self.voice, "muted", False)),
            "overlays": self.ui.call(self.ov.modes.list),
        }

    def settings(self):
        from setup_wizard import HOTKEYS, PREMIUM, PROVIDERS, SetupWizard, has_any_key
        from theme import COLOR_ROLES, DEFAULT_COLORS, color
        from tts_engines import ENGINES, GEMINI_VOICES
        from cover import cfg_get
        c = self.cfg
        hk = dict({"ask": "f5", "overlay_cycle": "f6", "briefing": "f14", "mute": "f17", "cover_toggle": "f18",
                   "refresh": "f19", "panel": "f20"}, **(c.get("hotkeys") or {}))
        values = {k: c.get(k) for k in SETTINGS_KEYS}
        values.update({
            "hotkeys": hk,
            "auto": {k: bool(c.get(k, d)) for k, _, _, d in SetupWizard.AUTO_ITEMS},
            "colors_now": {k: color(c, k) for k in DEFAULT_COLORS},
            "cover": {k: cfg_get(c, k) for k in ("cover_mode", "cover_size", "cover_x", "cover_y", "cover_bg",
                                                   "cover_bg_color", "cover_bg_opacity", "cover_image", "cover_port")},
        })
        overlays = {}
        for oid in ovcfg.ORDER:
            oc = ovcfg.get(c, oid)
            try:
                oc.update(self.ui.call(lambda o=oid: self.ov.layout_info(o)))
            except Exception:
                pass
            overlays[oid] = oc
        try:
            classes = list(self.hooks["session_classes"]() or []) if self.hooks.get("session_classes") else []
        except Exception:
            classes = []
        return {
            "values": dict(values, edge_voice=__import__("voice").voice_for_lang(values.get("edge_voice")))
            if "edge_voice" in values else values,
            "keys": {k: mask(c.get(k)) for k in SECRET_KEYS},
            "has_key": has_any_key(c),
            "overlays": overlays,
            "wheel": self.wheel_info(),
            "meta": {
                "providers": [{"key": p["key"], "name": p["name"], "url": p["url"], "how": p["how"]} for p in PROVIDERS],
                "premium": [{"id": p["id"], "name": p["name"], "key": p["key"], "url": p["url"], "models": p["models"],
                             "model_key": p["model_key"]} for p in PREMIUM],
                "engines": ENGINES, "gemini_voices": GEMINI_VOICES,
                "hotkeys": HOTKEYS,
                "auto": [{"id": k, "name": n, "desc": d} for k, n, d, _ in SetupWizard.AUTO_ITEMS],
                "color_roles": COLOR_ROLES, "default_colors": DEFAULT_COLORS,
                "classes": classes, "names": ovcfg.NAMES,
                "items": {k: v for k, v in ovcfg.ITEMS.items()},
                "cover_url": f"http://127.0.0.1:{cfg_get(c, 'cover_port')}/cover",
                "overlay_urls": {},
                "lang": __import__("i18n").LANG,
                "whats_new": whats_new(self.version, c.get("seen_version")) if str(c.get("seen_version") or "") != self.version
                else None,
            },
        }

    def wheel_info(self):
        from wheel import describe
        binds = {k: describe(b) for k, b in (self.cfg.get("wheel_buttons") or {}).items() if b}
        devs, status = [], "off"
        gw = self.hooks.get("get_wheel")
        if gw:
            try:
                w = gw()
                if w is None:
                    status = "none"
                elif not getattr(w, "ready", True):
                    status = "loading"
                elif not w.ok:
                    status = "error"
                else:
                    status = "ok"
                    devs = [_f('{0} (버튼 {1}개)', d['name'], d['buttons']) for d in (w.devices or [])]
            except Exception:
                status = "error"
        return {"binds": binds, "devices": devs, "status": status}

    # ------------------------------------------------------------ 동작
    def set_settings(self, values):
        from setup_wizard import SetupWizard
        auto_keys = {k for k, _, _, _ in SetupWizard.AUTO_ITEMS}
        clean = {k: v for k, v in (values or {}).items() if k in SETTINGS_KEYS or k in auto_keys}
        clean = _typed(clean)
        for k in ("cover_size", "cover_x", "cover_y", "cover_bg_opacity", "voice_auto_briefing_s"):
            if k in clean:
                try:
                    clean[k] = int(float(clean[k]))
                except (TypeError, ValueError):
                    clean.pop(k)
        for k, lo, hi in (("output_gain", 0.2, 2.0), ("mic_silence_seconds", 0.4, 2.0)):
            if k in clean:
                try:
                    clean[k] = max(lo, min(hi, float(clean[k])))
                except (TypeError, ValueError):
                    clean.pop(k)
        if "auto" in (values or {}) and isinstance(values["auto"], dict):     # 자동 알림 묶음
            clean.update({k: bool(v) for k, v in values["auto"].items() if k in auto_keys})
        if "hotkeys" in clean:
            hk = {str(k): str(v).lower().strip() for k, v in (clean["hotkeys"] or {}).items() if v is not None}
            dup = [v for v in hk.values() if v and list(hk.values()).count(v) > 1]
            if dup:
                raise ValueError(_f("'{0}' 키가 두 기능에 같이 지정돼 있어요", dup[0]))
            clean["hotkeys"] = hk
        if "ai_mode" in clean and clean["ai_mode"] not in ("free", "claude", "openai"):
            clean["ai_mode"] = "free"
        return self._save_apply(clean)

    def set_keys(self, values):
        clean = {k: str(v).strip() for k, v in (values or {}).items() if k in SECRET_KEYS}
        self._save_apply(clean)
        return {k: mask(self.cfg.get(k)) for k in SECRET_KEYS}

    def set_overlay_cfg(self, oid, values):
        if oid not in ovcfg.DEFAULTS:
            raise ValueError("unknown overlay")
        clean = ovcfg.clean(oid, values)
        layout = {k: clean.pop(k) for k in ("x", "y", "scale") if k in clean}
        if clean:
            allc = dict(self.cfg.get("overlays") or {})
            cur = dict(allc.get(oid) or {})
            cur.update(clean)
            allc[oid] = cur
            self.cfg["overlays"] = allc
            self.save_cfg({"overlays": allc})
        def apply():
            if layout:
                self.ov.set_layout(oid, layout.get("x"), layout.get("y"), layout.get("scale"))
            self.ov.apply_overlay_cfg(oid)
            return self.ov.layout_info(oid)
        info = self.ui.call(apply)
        oc = ovcfg.get(self.cfg, oid)
        oc.update(info or {})
        return oc

    def test_key(self, data):
        from setup_wizard import PREMIUM, PROVIDERS, test_key, test_premium
        name = data.get("key")
        val = (data.get("value") or "").strip() or (self.cfg.get(name) or "").strip()
        if not val:
            return {"ok": False, "msg": _t('키를 먼저 넣어주세요')}
        try:
            p = next((p for p in PROVIDERS if p["key"] == name), None)
            if p:
                ok = test_key(p["base"], val)
            else:
                pr = next(p for p in PREMIUM if p["key"] == name)
                ok = test_premium(pr["id"], val)
            return {"ok": bool(ok), "msg": _t('연결 성공') if ok else _t('모델이 없어요')}
        except Exception as e:
            low = str(e).lower()
            if any(k in low for k in ("401", "403", "invalid", "api key", "authentication", "unauthorized")):
                msg = _t('키가 틀렸어요. 다시 복사해 주세요')
            elif any(k in low for k in ("credit", "quota", "billing", "insufficient")):
                msg = _t('크레딧이 없어요 (API 결제 페이지에서 충전)')
            elif any(k in low for k in ("connect", "timeout", "timed out")):
                msg = _t('인터넷 연결을 확인해 주세요')
            else:
                msg = _f('오류: {0}', str(e)[:80])
            return {"ok": False, "msg": msg}

    def devices(self):
        from audio_devices import list_devices
        return {"output": list_devices("output"), "input": list_devices("input")}

    def edge_voices(self):
        if self._edge_voices is None:
            try:
                import edge_tts
                vs = asyncio.run(edge_tts.list_voices())
                from i18n import is_en
                pre = "en-" if is_en() else "ko-"
                self._edge_voices = [v["ShortName"] for v in vs if v["Locale"].startswith(pre)]
            except Exception:
                from i18n import is_en
                return (["en-US-GuyNeural", "en-US-AndrewMultilingualNeural", "en-GB-RyanNeural", "en-US-AriaNeural"]
                        if is_en() else ["ko-KR-InJoonNeural", "ko-KR-HyunsuMultilingualNeural", "ko-KR-SunHiNeural"])
        return self._edge_voices

    def tts_voices(self, engine):
        from tts_engines import list_eleven_voices, list_typecast_voices
        key = (self.cfg.get(f"{engine}_api_key") or "").strip()
        if not key:
            return {"ok": False, "msg": _t('키를 먼저 넣고 저장해 주세요')}
        try:
            vs = (list_eleven_voices if engine == "elevenlabs" else list_typecast_voices)(key)
            return {"ok": True, "voices": [{"id": vid, "name": label} for vid, label in vs]}
        except Exception as e:
            return {"ok": False, "msg": _f('목록을 못 불러왔어요: {0}', str(e)[:80])}

    def preview(self, overrides):
        settings = dict(self.cfg)
        settings.update({k: v for k, v in (overrides or {}).items() if k in SETTINGS_KEYS})
        if self.voice is not None:
            self.voice.preview(SAMPLE, settings)
        return {"ok": True}

    def mic_start(self, device=None):
        m = self._mic
        if m["running"]:
            return m
        m.update(running=True, done=False, level=0, ok=None, msg=_t('듣는 중... 말해 보세요'))

        def run():
            try:
                import numpy as np
                import sounddevice as sd
                from audio_devices import resolve
                dev = resolve(device or self.cfg.get("audio_input_device"), "input")
                peak = 0.0
                with sd.InputStream(samplerate=16000, channels=1, dtype="float32", device=dev) as st:
                    t0 = time.time()
                    while time.time() - t0 < 3:
                        data, _ = st.read(1600)
                        lv = float(np.sqrt(np.mean(data ** 2)))
                        peak = max(peak, lv)
                        m["level"] = min(100, int(lv * 1000))
                ok = peak > 0.02
                m.update(ok=ok, msg=_t('잘 들려요') if ok else _t('소리가 거의 안 들려요. 다른 마이크를 고르거나 Windows 마이크 볼륨을 올려 보세요.'))
            except Exception as e:
                m.update(ok=False, msg=_f('마이크를 열 수 없어요: {0}', str(e)[:80]))
            m.update(running=False, done=True, level=0)
        threading.Thread(target=run, daemon=True).start()
        return m

    def hotkey_capture(self):
        try:
            import keyboard
        except Exception:
            return {"ok": False, "msg": _t('키 입력 부품이 없어요. 목록에서 골라 주세요')}
        res = {}

        def grab():
            try:
                res["k"] = keyboard.read_hotkey(suppress=False)
            except Exception as e:
                res["e"] = str(e)
        t = threading.Thread(target=grab, daemon=True)
        t.start()
        t.join(6)
        if res.get("k"):
            return {"ok": True, "key": res["k"]}
        return {"ok": False, "msg": _t('키 입력이 없었어요. 다시 해 보세요')}

    def wheel_capture(self, action):
        from wheel import describe, same
        gw = self.hooks.get("get_wheel")
        w = gw() if gw else None
        if w is None or not getattr(w, "ready", True):
            return {"ok": False, "msg": _t('휠·컨트롤러를 찾는 중이에요. 1~2초 뒤에 다시 눌러 주세요')}
        if not w.ok:
            return {"ok": False, "msg": _f('휠 버튼 기능을 켤 수 없어요: {0}', w.error)}
        box, ev = {}, threading.Event()
        w.capture(lambda b: (box.update(b=b), ev.set()), timeout=7)
        ev.wait(8)
        b = box.get("b")
        if not b:
            return {"ok": False, "msg": _t('버튼 입력이 없었어요. 다시 해 보세요')}
        binds = dict(self.cfg.get("wheel_buttons") or {})
        moved = [k for k, x in binds.items() if k != action and same(x, b)]
        for k in moved:
            binds.pop(k)
        binds[action] = b
        self.cfg["wheel_buttons"] = binds
        self.save_cfg({"wheel_buttons": binds})
        msg = describe(b) + (_t('  (다른 기능에 있던 같은 버튼은 지웠어요)') if moved else "")
        return {"ok": True, "msg": msg, "wheel": self.wheel_info()}

    def wheel_clear(self, action):
        binds = dict(self.cfg.get("wheel_buttons") or {})
        binds.pop(action, None)
        self.cfg["wheel_buttons"] = binds
        self.save_cfg({"wheel_buttons": binds})
        return self.wheel_info()

    def cover_image(self, data, filename):
        import shutil  # noqa: F401
        from pathlib import Path
        from paths import APP_DIR, DATA_DIR
        ext = Path(filename or "image.png").suffix.lower()
        if ext not in (".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp"):
            raise ValueError(_t('그림 파일(png · jpg · gif · webp · bmp)만 돼요'))
        if len(data) > 25 * 1024 * 1024:
            raise ValueError(_t('25MB보다 작은 그림을 골라 주세요'))
        d = DATA_DIR / "cover"
        d.mkdir(parents=True, exist_ok=True)
        for old in d.glob("cover_image.*"):
            old.unlink(missing_ok=True)
        dst = d / f"cover_image{ext}"
        dst.write_bytes(data)
        rel = str(dst.relative_to(APP_DIR)) if dst.is_relative_to(APP_DIR) else str(dst)
        self.cfg["cover_image"] = rel
        self.save_cfg({"cover_image": rel})
        return {"ok": True, "name": dst.name}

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
                try:
                    self.wfile.write(body)
                except (ConnectionError, OSError):          # 창이 먼저 닫힘 → 무시
                    pass

            def _host_ok(self):
                return (self.headers.get("Host") or "").split(":")[0] in ("127.0.0.1", "localhost")

            def _authed(self):
                return self._host_ok() and self.headers.get("X-Panel-Token") == panel.token

            def do_GET(self):
                if not self._host_ok():
                    return self._send(403, {"error": "host"})
                path = self.path.split("?")[0]
                try:
                    if path in ("/", "/panel"):
                        return self._send(200, page_html().replace("__TOKEN__", panel.token), "text/html; charset=utf-8")
                    if path in ("/icon.png", "/favicon.ico", "/favicon.png"):
                        from paths import resource
                        name = "assets/icon.ico" if path.endswith(".ico") else "assets/icon.png"
                        try:
                            data = resource(name).read_bytes()
                        except OSError:
                            return self._send(404, {"error": "no icon"})
                        return self._send(200, data, "image/x-icon" if name.endswith(".ico") else "image/png")
                    if path == "/manifest.webmanifest":
                        return self._send(200, {"name": PANEL_TITLE, "short_name": "Race Engineer KR", "display": "standalone",
                                                "background_color": "#0b0d10", "theme_color": "#ff7500",
                                                "icons": [{"src": "/icon.png", "sizes": "256x256", "type": "image/png"}]},
                                          "application/manifest+json")
                    if path == "/api/ping":
                        return self._send(200, {"app": APP_ID, "version": panel.version})
                    if path == "/api/state":
                        panel.last_seen = time.time()
                        return self._send(200, panel.state())
                    # 아래는 설정 값이 담겨서 토큰 필요
                    if not self._authed():
                        return self._send(403, {"error": "token"})
                    if path == "/api/settings":
                        return self._send(200, panel.settings())
                    if path == "/api/devices":
                        return self._send(200, panel.devices())
                    if path == "/api/edge_voices":
                        return self._send(200, {"voices": panel.edge_voices()})
                    if path == "/api/mic_level":
                        return self._send(200, panel._mic)
                    if path == "/api/transcripts":
                        from glossary import recent_transcripts
                        return self._send(200, {"rows": recent_transcripts(40)})
                    if path == "/api/wheel":
                        return self._send(200, panel.wheel_info())
                    if path == "/api/ir_status":
                        import irlog
                        return self._send(200, irlog.status(panel.cfg))
                except Exception as e:
                    return self._send(500, {"error": str(e)})
                return self._send(404, {"error": "not found"})

            def do_POST(self):
                path = self.path.split("?")[0]
                if path == "/api/closing" and self._host_ok() and ("t=" + panel.token) in self.path:
                    panel.closing_at = time.time()          # 창이 닫히는 중 (새로고침이면 곧 다시 연결)
                    return self._send(200, {"ok": True})
                if path == "/api/reopen" and self._host_ok():
                    panel.ui.call(panel.open)                 # 프로그램을 한 번 더 실행 → 패널 다시 열기
                    return self._send(200, {"ok": True})
                if not self._authed():
                    return self._send(403, {"error": "token"})
                n = int(self.headers.get("Content-Length") or 0)
                if n > 30 * 1024 * 1024:
                    return self._send(413, {"error": "too large"})
                raw = self.rfile.read(n) if n else b""
                if path == "/api/ir_results":                  # iRacing 결과 파일 넣기 → 실제 변화 채우고 공식 맞추기
                    try:
                        import irlog
                        r = irlog.import_results(raw, self.headers.get("X-Filename") or "")
                        if r.get("ok"):
                            r["fit"] = irlog.fit(panel.cfg, panel.save_cfg)
                        r["status"] = irlog.status(panel.cfg)
                        return self._send(200, r)
                    except Exception as e:
                        return self._send(400, {"error": str(e)})
                if path == "/api/ir_reset":
                    import irlog
                    panel.cfg["ir_model"] = {}
                    panel.save_cfg({"ir_model": {}})
                    return self._send(200, irlog.status(panel.cfg))
                if path == "/api/cover_image":
                    try:
                        from urllib.parse import unquote
                        return self._send(200, panel.cover_image(raw, unquote(self.headers.get("X-Filename") or "")))
                    except Exception as e:
                        return self._send(400, {"error": str(e)})
                try:
                    data = json.loads(raw.decode("utf-8") or "{}") if raw else {}
                except Exception:
                    return self._send(400, {"error": "json"})
                m = panel.ov.modes
                try:
                    if path == "/api/overlay":
                        oid, act = data.get("id"), data.get("action", "cycle")
                        if act == "cycle":
                            panel.ui.call(lambda: m.cycle(oid))
                        elif act == "set":
                            panel.ui.call(lambda: m.set(oid, data.get("state")))
                        elif act == "move_all":
                            panel.ui.call(m.move_all)
                        elif act == "cycle_all":
                            panel.ui.call(m.cycle_all)
                        return self._send(200, {"overlays": panel.ui.call(m.list)})
                    if path == "/api/overlay_cfg":
                        return self._send(200, panel.set_overlay_cfg(data.get("id"), data.get("values") or {}))
                    if path == "/api/settings":
                        try:
                            return self._send(200, {"saved": panel.set_settings(data)})
                        except ValueError as e:                 # 잘못된 값 (예: 같은 키를 두 기능에)
                            return self._send(400, {"error": str(e)})
                    if path == "/api/keys":
                        return self._send(200, {"keys": panel.set_keys(data)})
                    if path == "/api/test_key":
                        return self._send(200, panel.test_key(data))
                    if path == "/api/tts_voices":
                        return self._send(200, panel.tts_voices(data.get("engine")))
                    if path == "/api/preview":
                        return self._send(200, panel.preview(data))
                    if path == "/api/mic_test":
                        return self._send(200, panel.mic_start(data.get("device")))
                    if path == "/api/glossary_try":
                        from glossary import Glossary
                        g = Glossary(dict(panel.cfg, glossary_terms=data.get("terms", panel.cfg.get("glossary_terms")),
                                          glossary_fixes=data.get("fixes", panel.cfg.get("glossary_fixes"))))
                        return self._send(200, {"out": g.correct(data.get("text") or "")})
                    if path == "/api/hotkey_capture":
                        return self._send(200, panel.hotkey_capture())
                    if path == "/api/wheel_capture":
                        return self._send(200, panel.wheel_capture(data.get("action")))
                    if path == "/api/wheel_clear":
                        return self._send(200, panel.wheel_clear(data.get("action")))
                    if path == "/api/cover_default":
                        panel.cfg["cover_image"] = ""
                        panel.save_cfg({"cover_image": ""})
                        return self._send(200, {"ok": True})
                    if path == "/api/action":
                        fn = panel.actions.get(data.get("name"))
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
