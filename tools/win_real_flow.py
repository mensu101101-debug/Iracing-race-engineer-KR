# -*- coding: utf-8 -*-
"""실제 프로그램처럼 연료 창·Relative·무전 창(투명·테두리 없음)을 띄운 다음 설정 창을 열어 화면을 찍음.
--dpi150 : 프로그램을 배율 인식 모드로 바꾸고 150% 배율처럼 키워서 테스트."""
import base64
import io
import json
import os
import sys
import threading

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
SRC = os.path.join(os.path.dirname(__file__), "..", "src")
sys.path.insert(0, SRC)
os.makedirs("shots", exist_ok=True)
import faulthandler
faulthandler.enable()
AWARE = "--aware" in sys.argv or "--dpi150" in sys.argv
SCALE2 = "--scale2" in sys.argv or "--dpi150" in sys.argv
tag = ("aware" if AWARE else "") + ("scale2" if SCALE2 else "") or "real"
if AWARE:
    import ctypes
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception as e:
        print("dpi", e)

from PIL import ImageGrab            # noqa: E402
from engine import Engine            # noqa: E402
from telemetry import SimReader      # noqa: E402
from overlay import Overlay          # noqa: E402
from setup_wizard import SetupWizard  # noqa: E402

cfg = json.load(open(os.path.join(SRC, "..", "config.example.json"), encoding="utf-8"))
cfg["setup_shown"] = True


class V:
    muted = False
    on_say = None

    def say(self, t, u=False):
        pass

    def toggle_mute(self):
        pass


e = Engine(SimReader(speed=20), cfg, V())
threading.Thread(target=e.run, daemon=True).start()
ov = Overlay(e, V(), cfg, on_quit=lambda: os._exit(0))
if SCALE2:
    ov.root.tk.call("tk", "scaling", 2.0)     # 150% 배율과 같은 글자 크기
print(tag, "screen", ov.root.winfo_screenwidth(), ov.root.winfo_screenheight(),
      "scaling", ov.root.tk.call("tk", "scaling"))


def shot(name):
    try:
        _shot(name)
    except BaseException:
        import traceback
        traceback.print_exc()


def _shot(name):
    print("shot", name, flush=True)
    faulthandler.dump_traceback_later(8, exit=True)
    ov.root.update()
    print("updated", name, flush=True)
    img = ImageGrab.grab()
    buf = io.BytesIO()
    img.convert("RGB").resize((img.width * 3 // 4, img.height * 3 // 4)).save(buf, "JPEG", quality=60)
    faulthandler.cancel_dump_traceback_later()
    print(f"IMG-BEGIN {tag}_{name} " + base64.b64encode(buf.getvalue()).decode() + " IMG-END")


def open_settings():
    print("opening", flush=True)
    w = SetupWizard(master=ov.root, tab="ai", on_saved=lambda c: None)
    print("wizard", w.root.winfo_width(), w.root.winfo_height())
    ov.root.after(2500, lambda: shot("ai"))
    ov.root.after(3000, lambda: w.nb.select(w.tabs["sound"]))
    ov.root.after(4500, lambda: shot("sound"))
    ov.root.after(5000, lambda: (w.refresh(), None))
    ov.root.after(6500, lambda: (shot("refreshed"), os._exit(0)))


ov.root.after(1500, open_settings)
ov.run()
