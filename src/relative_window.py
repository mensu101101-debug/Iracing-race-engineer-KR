# -*- coding: utf-8 -*-
"""Relative 창: 트랙 위에서 내 앞 3대, 나, 뒤 3대를 실시간 간격과 함께 표시.
- 흰색: 같은 랩 (순위 경쟁 상대)
- 빨강: 나보다 한 랩 이상 앞선 차 (먼저 보내줘야 할 차)
- 파랑: 나보다 한 랩 이상 뒤진 차 (랩다운)
- 회색: 피트에 있는 차
- 왼쪽 색 막대: 클래스 색
왼쪽 클릭으로 끌어서 옮기기 (위치 자동 저장), 오른쪽 클릭은 연료 창과 같은 메뉴."""

import json
import tkinter as tk
from pathlib import Path

ORANGE = "#FF7500"
BG = "#111111"
ME_BG = "#3A2412"
FG = "#F2F2F2"
DIM = "#7A7A7A"
AHEAD_LAP = "#FF6B6B"
BEHIND_LAP = "#5FA8FF"
from paths import DATA_DIR

POS_FILE = DATA_DIR / "relative_pos.json"
ROWS = 7          # 앞 3 + 나 + 뒤 3


def class_color(v):
    """iRacing 클래스 색 '0xff7500' → '#ff7500'."""
    try:
        n = int(str(v), 16) if isinstance(v, str) else int(v)
        return f"#{n & 0xFFFFFF:06x}"
    except Exception:
        return "#555555"


def short_ir(v):
    if not v:
        return ""
    return f"{v / 1000:.1f}k"


class RelativeWindow:
    def __init__(self, master, engine, cfg, menu):
        self.engine = engine
        sc = cfg.get("overlay_scale", 1.0)
        self.win = win = tk.Toplevel(master)
        win.overrideredirect(True)
        win.attributes("-topmost", True)
        win.attributes("-alpha", cfg.get("overlay_alpha", 0.88))
        win.configure(bg=BG)
        x, y = cfg.get("overlay_x", 60), cfg.get("overlay_y", 60) + 330
        try:
            pos = json.loads(POS_FILE.read_text())
            x, y = pos["x"], pos["y"]
        except Exception:
            pass
        win.geometry(f"+{x}+{y}")
        self.menu = menu

        font = "Malgun Gothic"
        F = lambda size, w="normal": (font, int(size * sc), w)
        frame = tk.Frame(win, bg=BG, padx=int(8 * sc), pady=int(6 * sc),
                         highlightthickness=2, highlightbackground=ORANGE)
        frame.pack()
        head = tk.Frame(frame, bg=BG)
        head.grid(row=0, column=0, columnspan=6, sticky="we")
        tk.Label(head, text="RELATIVE", fg=ORANGE, bg=BG, font=F(10, "bold")).pack(side="left")
        self.status = tk.Label(head, text="", fg=DIM, bg=BG, font=F(9))
        self.status.pack(side="right")

        from credits import SHORT
        tk.Label(frame, text=SHORT, fg="#5A5A5A", bg=BG, font=F(7), anchor="e").grid(
            row=ROWS + 1, column=0, columnspan=6, sticky="e", pady=(int(3 * sc), 0))
        self.rows = []
        for r in range(ROWS):
            cells = {
                "bar": tk.Label(frame, text=" ", bg=BG, width=1, font=F(10)),
                "pos": tk.Label(frame, text="", fg=FG, bg=BG, font=F(10, "bold"), width=4, anchor="e"),
                "num": tk.Label(frame, text="", fg=FG, bg=BG, font=F(10), width=4, anchor="e"),
                "name": tk.Label(frame, text="", fg=FG, bg=BG, font=F(10), width=18, anchor="w"),
                "ir": tk.Label(frame, text="", fg=DIM, bg=BG, font=F(9), width=9, anchor="w"),
                "gap": tk.Label(frame, text="", fg=FG, bg=BG, font=F(11, "bold"), width=6, anchor="e"),
            }
            for c, key in enumerate(["bar", "pos", "num", "name", "ir", "gap"]):
                cells[key].grid(row=r + 1, column=c, sticky="we", padx=(0, int(4 * sc)), pady=1)
            self.rows.append(cells)

        widgets = [win, frame, head] + list(frame.children.values()) + list(head.children.values())
        for w in widgets:
            w.bind("<ButtonPress-1>", self._start_move)
            w.bind("<B1-Motion>", self._move)
            w.bind("<ButtonRelease-1>", self._save_pos)
            w.bind("<Button-3>", lambda e: self.menu.tk_popup(e.x_root, e.y_root))
        self._drag = (0, 0)
        self.visible = cfg.get("relative_enabled", True)
        if not self.visible:
            win.withdraw()
        win.after(200, self.refresh)

    # ---------------------------------------------------------------- 창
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

    def toggle(self):
        self.visible = not self.visible
        (self.win.deiconify if self.visible else self.win.withdraw)()

    # ---------------------------------------------------------------- 표시
    def refresh(self):
        try:
            self._refresh()
        except Exception as e:
            print(f"[Relative] {e}")
        self.win.after(200, self.refresh)

    def _set(self, cells, car, me=False):
        bg = ME_BG if me else BG
        if car is None:
            for k, w in cells.items():
                w.configure(text="" if k != "bar" else " ", bg=bg)
            return
        if car.get("in_pit"):
            color = DIM
        elif car.get("laps", 0) > 0:
            color = AHEAD_LAP
        elif car.get("laps", 0) < 0:
            color = BEHIND_LAP
        else:
            color = ORANGE if me else FG
        pos = car.get("class_pos")
        lic = (car.get("lic") or "").split(" ")[0]
        pit = " PIT" if car.get("in_pit") else ""
        cells["bar"].configure(bg=class_color(car.get("class_color")))
        cells["pos"].configure(text=f"P{pos}" if pos else "", fg=color, bg=bg)
        cells["num"].configure(text=f"#{car.get('car_number') or ''}", fg=color, bg=bg)
        cells["name"].configure(text=(car.get("name") or "")[:18] + pit, fg=color, bg=bg)
        cells["ir"].configure(text=f"{short_ir(car.get('irating'))} {lic}".strip(), bg=bg)
        gap = car.get("gap_s", 0.0)
        cells["gap"].configure(text="" if me else f"{gap:.1f}", fg=color, bg=bg)

    def _refresh(self):
        e = self.engine
        v = e.view()
        live, s = v["live"], v["state"]
        if not live:
            self.status.configure(text="데이터 대기")
            for cells in self.rows:
                self._set(cells, None)
            return
        self.status.configure(text=f"{s.get('session_type', '')}" if s else "")
        ahead = list(reversed(live.get("on_track_ahead", [])))        # 먼 차가 위
        behind = live.get("on_track_behind", [])
        ahead = [None] * (3 - len(ahead)) + ahead
        behind = behind + [None] * (3 - len(behind))
        cars = ahead[-3:] + [live.get("me")] + behind[:3]
        for i, (cells, car) in enumerate(zip(self.rows, cars)):
            self._set(cells, car, me=(i == 3))          # 위 = 앞차, 아래 = 뒤차 (숫자는 초)
