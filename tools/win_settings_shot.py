# -*- coding: utf-8 -*-
"""GitHub Actions(Windows)에서 설정 창이 제대로 그려지는지 화면을 찍어 확인 (빌드 결과물에는 안 들어감).
찍은 사진은 Actions 실행 결과의 'settings-screenshots'에 올라감."""
import os
import sys

for _s in (sys.stdout, sys.stderr):          # 윈도우 콘솔이 한국어를 못 찍어서 멈추는 것 방지
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
os.makedirs("shots", exist_ok=True)

import tkinter as tk                     # noqa: E402
from PIL import ImageGrab                # noqa: E402
from setup_wizard import SetupWizard     # noqa: E402

import ctypes  # noqa: E402


def dpi_state(tag):
    """지금 프로세스의 화면 배율(DPI) 처리 방식: 0 = 모름(배율 무시), 1 = 시스템, 2 = 모니터별."""
    try:
        v = ctypes.c_int()
        ctypes.windll.shcore.GetProcessDpiAwareness(None, ctypes.byref(v))
        ctx = ctypes.windll.user32.GetThreadDpiAwarenessContext()
        aw = ctypes.windll.user32.GetAwarenessFromDpiAwarenessContext(ctx)
        print(f"DPI {tag}: process={v.value} thread={aw}")
    except Exception as e:
        print(f"DPI {tag}: ? {e}")


dpi_state("start")
root = tk.Tk()
root.withdraw()
dpi_state("after Tk")
if "--wheel" in sys.argv:                    # 실제 프로그램처럼 휠 입력(pygame/SDL)을 먼저 켬
    from wheel import WheelInput   # noqa: E402
    WheelInput({})
    import time as _t
    _t.sleep(1.5)
    dpi_state("after wheel (pygame)")
print("screen", root.winfo_screenwidth(), root.winfo_screenheight(), "scaling", root.tk.call("tk", "scaling"))
w = SetupWizard(master=root, tab="ai", on_saved=lambda c: None)
plan = [("ai", 2500), ("sound", 1500), ("colors", 1500), ("ai", 1500)]


def grab(name):
    w.root.update()
    x, y = w.root.winfo_rootx(), w.root.winfo_rooty()
    ww, hh = w.root.winfo_width(), w.root.winfo_height()
    img = ImageGrab.grab(bbox=(max(0, x - 10), max(0, y - 40), x + ww + 10, y + hh + 10))
    img.save(f"shots/{name}.png")
    # 로그로 사진 내보내기 (작은 JPEG → base64). 빈칸 비율도 같이
    import base64
    import io
    px = img.convert("RGB").resize((img.width // 4, img.height // 4)).getdata()
    blank = sum(1 for p in px if max(p) < 40) / max(1, len(px))
    buf = io.BytesIO()
    img.convert("RGB").resize((img.width * 3 // 4, img.height * 3 // 4)).save(buf, "JPEG", quality=60)
    print("shot", name, ww, hh, f"dark={blank:.2f}")
    print(f"IMG-BEGIN {name} " + base64.b64encode(buf.getvalue()).decode() + " IMG-END")


def run(i=0):
    if i >= len(plan):
        w.refresh()
        root.after(1200, lambda: (grab("after_refresh"), root.destroy()))
        return
    tab, wait = plan[i]
    w.nb.select(w.tabs[tab])
    root.after(wait, lambda: (grab(f"{i}_{tab}"), run(i + 1)))


root.after(500, run)
root.mainloop()
