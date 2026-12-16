# -*- coding: utf-8 -*-
"""오버레이 크기 조절 (마우스로).

창 오른쪽 아래 모서리의 ◢ 를 잡고 끌면 크기가 바뀜:
  - 연료 창 · Relative: 글자와 칸이 같이 커지고 작아짐 (비율 유지)
  - AI 무전 창: 옆으로 끌면 길이, 위아래로 끌면 글자 크기
놓으면 크기가 저장돼서 다음에 켤 때도 그대로."""

import json
import sys
import tkinter as tk
import tkinter.font as tkfont

from paths import DATA_DIR

LAYOUT_FILE = DATA_DIR / "overlay_layout.json"
MIN_SCALE, MAX_SCALE = 0.6, 2.5
FONT = "Malgun Gothic"


def load_layout(name):
    try:
        return json.loads(LAYOUT_FILE.read_text(encoding="utf-8")).get(name, {})
    except Exception:
        return {}


def save_layout(name, **values):
    try:
        data = json.loads(LAYOUT_FILE.read_text(encoding="utf-8"))
    except Exception:
        data = {}
    data.setdefault(name, {}).update(values)
    try:
        LAYOUT_FILE.parent.mkdir(parents=True, exist_ok=True)
        LAYOUT_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    except Exception:
        pass


class ScaledFonts:
    """F(9, "bold") 처럼 부르면 크기 조절되는 글꼴을 돌려줌. set_scale로 한 번에 바꿈."""

    def __init__(self, scale=1.0):
        self.scale = scale
        self.fonts = {}
        self.pads = []                      # (위젯, {옵션: 기본값}) — 여백도 같이 조절

    def __call__(self, size, weight="normal"):
        key = (size, weight)
        if key not in self.fonts:
            self.fonts[key] = tkfont.Font(family=FONT, size=self._px(size), weight=weight)
        return self.fonts[key]

    def _px(self, size):
        return max(5, round(size * self.scale))

    def pad(self, widget, **base):
        """여백도 크기에 맞춰 바뀌게 등록. pad(frame, padx=6, pady=4)"""
        self.pads.append((widget, base))
        self._apply_pad(widget, base)
        return widget

    def _apply_pad(self, widget, base):
        try:
            widget.configure(**{k: max(0, round(v * self.scale)) for k, v in base.items()})
        except Exception:
            pass

    def set_scale(self, scale):
        self.scale = max(MIN_SCALE, min(MAX_SCALE, scale))
        for (size, _w), f in self.fonts.items():
            f.configure(size=self._px(size))
        for w, base in self.pads:
            self._apply_pad(w, base)
        return self.scale


def add_grip(win, parent, bg, fg, on_drag, on_done):
    """오른쪽 아래 ◢ 손잡이. on_drag(dx, dy, start) / on_done()"""
    grip = tk.Label(parent, text="◢", fg=fg, bg=bg, font=(FONT, 8), cursor="size_nw_se" if sys.platform == "win32" else "sizing", padx=0, pady=0)
    grip.place(relx=1.0, rely=1.0, anchor="se")
    state = {}

    def press(e):
        state["x"], state["y"] = e.x_root, e.y_root
        state["w"], state["h"] = win.winfo_width(), win.winfo_height()
        return "break"

    def motion(e):
        if "x" in state:
            on_drag(e.x_root - state["x"], e.y_root - state["y"], state)
        return "break"

    def release(_e):
        state.clear()
        on_done()
        return "break"
    grip.bind("<ButtonPress-1>", press)
    grip.bind("<B1-Motion>", motion)
    grip.bind("<ButtonRelease-1>", release)
    grip.lift()
    return grip


def proportional_grip(win, parent, fonts, name, bg, fg):
    """연료 창 · Relative용: 끈 만큼 비율대로 전체 크기 조절."""
    start = {}

    def drag(dx, dy, st):
        if "scale" not in start:
            start["scale"] = fonts.scale
        w = max(60, st["w"])
        h = max(40, st["h"])
        k = max((w + dx) / w, (h + dy) / h) if abs(dx) * h < abs(dy) * w else (w + dx) / w
        fonts.set_scale(start["scale"] * k)

    def done():
        start.clear()
        save_layout(name, scale=round(fonts.scale, 3))
    return add_grip(win, parent, bg, fg, drag, done)
