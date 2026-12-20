# -*- coding: utf-8 -*-
"""AI 무전 창: 엔지니어가 한 말을 길쭉한 한 줄 창에 보여 줌.
- 왼쪽 클릭으로 끌어서 옮기기, 오른쪽 아래 ◢ 로 크기 조절 (옆 = 길이, 위아래 = 글자 크기)
- 말한 지 오래되면 글자가 흐려짐
- 오른쪽 클릭: 연료 창과 같은 메뉴"""
from i18n import _t, _f  # noqa: E402  (언어: 한국어/English)

import json
import time
import tkinter as tk

from paths import DATA_DIR
from scaling import ScaledFonts, add_grip, load_layout, save_layout
from theme import Themed

POS_FILE = DATA_DIR / "radio_pos.json"
FADE_AFTER_S = 15


class RadioWindow:
    def __init__(self, master, cfg, menu):
        self.cfg, self.menu = cfg, menu
        layout = load_layout("radio")
        self.F = F = ScaledFonts(layout.get("scale", 1.0))
        self.width = int(layout.get("width", 520))
        self.T = T = Themed(cfg)
        self.win = win = tk.Toplevel(master)
        win.overrideredirect(True)
        win.attributes("-topmost", True)
        win.attributes("-alpha", cfg.get("overlay_alpha", 0.88))
        T.reg(win, bg="bg")
        x, y = cfg.get("overlay_x", 60) + 320, cfg.get("overlay_y", 60)
        try:
            pos = json.loads(POS_FILE.read_text())
            x, y = pos["x"], pos["y"]
        except Exception:
            pass
        win.geometry(f"+{x}+{y}")

        self.frame = frame = F.pad(T.reg(tk.Frame(win, highlightthickness=2), bg="bg", highlightbackground="accent"),
                                   padx=8, pady=3)
        frame.pack(fill="both", expand=True)
        self.title_lbl = T.reg(tk.Label(frame, text=_t('무전'), font=F(9, "bold"), padx=0, pady=0), fg="accent", bg="bg")
        self.title_lbl.grid(row=0, column=0, sticky="nw", padx=(0, 8))
        self.text = T.reg(tk.Label(frame, text="", font=F(11, "bold"), anchor="w", justify="left", padx=0, pady=0),
                          fg="text", bg="bg")
        self.text.grid(row=0, column=1, sticky="w")
        self.time_lbl = T.reg(tk.Label(frame, text="", font=F(8), padx=0, pady=0), fg="label", bg="bg")
        self.time_lbl.grid(row=0, column=2, sticky="ne", padx=(8, 12))
        frame.columnconfigure(1, weight=1)

        for w in [win, frame] + list(frame.children.values()):
            w.bind("<ButtonPress-1>", self._start_move)
            w.bind("<B1-Motion>", self._move)
            w.bind("<ButtonRelease-1>", self._save_pos)
            w.bind("<Button-3>", lambda e: self.menu.tk_popup(e.x_root, e.y_root))
        self._drag = (0, 0)
        self.grip = add_grip(win, frame, T.c("bg"), T.c("label"), self._resize, self._resized)
        T.reg(self.grip, bg="bg", fg="label")
        self.said_at = None
        self.show("", initial=True)
        self.visible = cfg.get("radio_enabled", True)
        if not self.visible:
            win.withdraw()
        win.after(1000, self._tick)

    # ---------------------------------------------------------------- 표시
    def show(self, text, initial=False):
        if initial or not text:
            key = str((self.cfg.get("hotkeys") or {}).get("ask") or "").upper()
            self.text.configure(text=_f('엔지니어 대기 중 ({0}로 질문)', key) if key else _t('엔지니어 대기 중'),
                                fg=self.T.c("label"))
            self._apply_width()
            return
        self.said_at = time.time()
        self.text.configure(text=text, fg=self.T.c("text"))
        self.time_lbl.configure(text=_t('방금'))
        self._apply_width()                       # 길이에 맞춰 높이 다시

    def _tick(self):
        import ovcfg
        oc = ovcfg.get(self.cfg, "radio")
        try:
            if oc["header_title"] and not self.title_lbl.winfo_ismapped():
                self.title_lbl.grid(row=0, column=0, sticky="nw", padx=(0, 8))
            elif not oc["header_title"] and self.title_lbl.winfo_ismapped():
                self.title_lbl.grid_forget()
        except tk.TclError:
            pass
        fade = oc.get("fade_s", FADE_AFTER_S)
        if self.said_at:
            age = time.time() - self.said_at
            self.time_lbl.configure(text=_t('방금') if age < 5 else (_f('{0}초 전', int(age)) if age < 60 else _f('{0}분 전', int(age // 60))))
            if age > fade:
                self.text.configure(fg=self.T.c("label"))
        self.win.after(1000, self._tick)


    # ---------------------------------------------------------------- 크기
    def _apply_width(self):
        self.text.configure(wraplength=max(120, self.width - int(110 * self.F.scale)))
        self.win.geometry(f"{self.width}x{max(10, self.frame.winfo_reqheight())}")
        self.win.update_idletasks()
        self.win.geometry(f"{self.width}x{self.frame.winfo_reqheight()}")

    def _resize(self, dx, dy, st):
        if "scale" not in st:
            st["scale"], st["width"] = self.F.scale, self.width
        self.width = max(220, st["width"] + dx)
        h = max(20, st["h"])
        self.F.set_scale(st["scale"] * (h + dy) / h)
        self._apply_width()

    def _resized(self):
        save_layout("radio", scale=round(self.F.scale, 3), width=self.width)

    # ---------------------------------------------------------------- 옮기기
    def _start_move(self, e):
        self._drag = (e.x_root - self.win.winfo_x(), e.y_root - self.win.winfo_y())

    def _move(self, e):
        self.win.geometry(f"+{e.x_root - self._drag[0]}+{e.y_root - self._drag[1]}")

    def _save_pos(self, _e):
        try:
            POS_FILE.parent.mkdir(exist_ok=True)
            POS_FILE.write_text(json.dumps({"x": self.win.winfo_x(), "y": self.win.winfo_y()}))
        except Exception:
            pass
