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

root = tk.Tk()
root.withdraw()
print("screen", root.winfo_screenwidth(), root.winfo_screenheight(), "scaling", root.tk.call("tk", "scaling"))
w = SetupWizard(master=root, tab="ai", on_saved=lambda c: None)
plan = [("ai", 2500), ("sound", 1500), ("colors", 1500), ("ai", 1500)]


def grab(name):
    w.root.update()
    x, y = w.root.winfo_rootx(), w.root.winfo_rooty()
    ww, hh = w.root.winfo_width(), w.root.winfo_height()
    ImageGrab.grab(bbox=(max(0, x - 10), max(0, y - 40), x + ww + 10, y + hh + 10)).save(f"shots/{name}.png")
    print("shot", name, ww, hh)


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
