# -*- coding: utf-8 -*-
"""진단 기록 (data/diag.txt).

화면이 멈추거나(그리기가 늦음) 느려질 때 언제, 얼마나, 무엇 때문인지 적어 둠.
문제가 생기면 이 파일 하나만 보내 주면 원인을 찾을 수 있음.
(API 키 같은 비밀 정보는 절대 적지 않음)"""
from i18n import _t, _f  # noqa: E402  (언어: 한국어/English)

import os
import platform
import sys
import threading
import time

from paths import DATA_DIR

DIAG_FILE = DATA_DIR / "diag.txt"
MAX_BYTES = 300_000
_lock = threading.Lock()
_t0 = time.perf_counter()


def log(msg):
    line = f"{time.strftime('%m-%d %H:%M:%S')} [{time.perf_counter() - _t0:7.1f}s] {msg}\n"
    with _lock:
        try:
            DIAG_FILE.parent.mkdir(parents=True, exist_ok=True)
            if DIAG_FILE.exists() and DIAG_FILE.stat().st_size > MAX_BYTES:
                old = DIAG_FILE.read_text(encoding="utf-8", errors="replace")
                DIAG_FILE.write_text(old[-MAX_BYTES // 3:], encoding="utf-8")
            with open(DIAG_FILE, "a", encoding="utf-8") as f:
                f.write(line)
        except Exception:
            pass


class timer:
    """with diag.timer("설정 창 열기"): ...  → limit_ms보다 오래 걸리면 기록 (always=True면 항상)."""

    def __init__(self, what, limit_ms=0, always=False):
        self.what, self.limit, self.always = what, limit_ms, always

    def __enter__(self):
        self.t = time.perf_counter()
        return self

    def __exit__(self, *a):
        self.ms = (time.perf_counter() - self.t) * 1000
        if self.always or self.ms >= self.limit:
            log(f"{self.what}: {self.ms:.0f}ms")


def startup_info(version):
    log("=" * 60)
    log(f"시작 v{version} · {platform.platform()} · Python {sys.version.split()[0]} · "
        f"CPU {os.cpu_count()}개 · EXE={getattr(sys, 'frozen', False)}")
    try:
        import yaml
        fast = hasattr(yaml, "CSafeLoader")
        log(f"세션 정보 읽기 부품(YAML): {_t('빠른 C 버전') if fast else _t('느린 파이썬 버전')}")
    except Exception as e:
        log(f"YAML 확인 실패: {e}")
    if sys.platform == "win32":
        try:
            import ctypes
            aw = ctypes.c_int(-1)
            ctypes.windll.shcore.GetProcessDpiAwareness(None, ctypes.byref(aw))
            log(f"화면 배율 인식 모드: {aw.value} (0=배율 모름, 1·2=배율 앎)")
        except Exception:
            pass


def screen_info(root):
    try:
        w, h = root.winfo_screenwidth(), root.winfo_screenheight()
        dpi = root.winfo_fpixels("1i")
        log(f"화면 {w}x{h} · DPI {dpi:.0f} (배율 약 {dpi / 96 * 100:.0f}%) · Tk scaling {root.tk.call('tk', 'scaling'):.2f}")
    except Exception as e:
        log(f"화면 정보 실패: {e}")


def watch_ui(root, every_ms=100, limit_ms=400):
    """화면(Tk) 멈춤 감시: 100ms마다 깨어나야 하는데 늦게 깨어나면 그동안 화면이 멈췄던 것."""
    state = {"last": time.perf_counter(), "worst": 0.0, "count": 0, "since": time.perf_counter()}

    def tick():
        now = time.perf_counter()
        late = (now - state["last"]) * 1000 - every_ms
        state["last"] = now
        if late >= limit_ms:
            state["count"] += 1
            state["worst"] = max(state["worst"], late)
            log(f"화면 멈춤 {late:.0f}ms (스레드 {threading.active_count()}개)")
        if now - state["since"] > 600:            # 10분마다 요약
            if state["count"]:
                log(f"최근 10분 화면 멈춤 {state['count']}번, 가장 길게 {state['worst']:.0f}ms")
            state.update(worst=0.0, count=0, since=now)
        try:
            root.after(every_ms, tick)
        except Exception:
            pass
    root.after(every_ms, tick)

    def stuck_watch():
        """화면이 5초 넘게 완전히 멈추면 그때 무엇을 하고 있었는지(모든 스레드 위치)를 기록 → 원인 찾기용."""
        import traceback
        dumped = 0.0
        while True:
            time.sleep(1)
            gap = time.perf_counter() - state["last"]
            if gap > 5 and state["last"] != dumped:
                dumped = state["last"]
                names = {t.ident: t.name for t in threading.enumerate()}
                lines = [_f('화면이 {0:.0f}초째 멈춤 — 스레드 위치:', gap)]
                for tid, frame in sys._current_frames().items():
                    lines.append(f"--- {names.get(tid, tid)}")
                    lines.extend(l.rstrip() for l in traceback.format_stack(frame)[-8:])
                text = "\n".join(lines)
                log(text)
                print("[진단] " + text, flush=True)
    threading.Thread(target=stuck_watch, daemon=True, name="stuck_watch").start()


def open_file():
    log(_t('진단 기록 열기'))
    try:
        if sys.platform == "win32":
            os.startfile(str(DIAG_FILE))       # noqa
        else:
            print(DIAG_FILE)
    except Exception as e:
        print(f"[진단] 열기 실패: {e}")
