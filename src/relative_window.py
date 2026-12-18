# -*- coding: utf-8 -*-
"""Relative 창: 트랙 위에서 내 앞 3대, 나, 뒤 3대를 실시간 간격과 함께 표시.
글자 색 (위에 있는 규칙이 먼저):
- 회색: 피트에 있는 차
- 빨강: 나보다 한 랩 이상 앞선 차 (먼저 보내줘야 할 차) — 다른 클래스여도
- 파랑: 나보다 한 랩 이상 뒤진 차 (백마커) — 다른 클래스여도
- 클래스 색: 같은 랩인 다른 클래스 차 (멀티 클래스)
- 흰색: 같은 랩 · 같은 클래스 (순위 경쟁 상대)
- 왼쪽 색 막대: 클래스 색
색은 설정 창 '오버레이 색' 탭에서 바꿀 수 있음.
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


from theme import Themed, class_color as theme_class_color, readable


# 보여 줄 수 있는 열 (설정 패널 '구성'에서 고름): id → (이름, 기본으로 보임)
COLUMNS = [("pos", "순위", True), ("num", "차 번호", True), ("name", "이름", True), ("ir", "iRating", True),
           ("lic", "라이선스 (SR 색)", True), ("last", "지난 랩", False), ("gap", "간격", True)]
DEFAULT_COLUMNS = [c for c, _, on in COLUMNS if on]

# iRacing 라이선스 색 (R 루키 빨강 · D 주황 · C 노랑 · B 초록 · A 파랑 · P 프로 검정)
LIC_COLORS = {"R": ("#D9342B", "#FFFFFF"), "D": ("#F07F1A", "#000000"), "C": ("#F2C21B", "#000000"),
              "B": ("#2FA84F", "#FFFFFF"), "A": ("#1F73D9", "#FFFFFF"), "P": ("#1C1C1C", "#FFFFFF"),
              "W": ("#1C1C1C", "#FFFFFF")}


def lic_parts(lic):
    """'A 3.12' → ('A', '3.12'), 'Pro/WC 4.99' → ('P', '4.99')"""
    parts = (lic or "").split()
    if not parts:
        return None, ""
    cls = parts[0][:1].upper()
    return cls, (parts[1] if len(parts) > 1 else "")


def lap_str(t):
    if not t:
        return ""
    m, sec = divmod(t, 60)
    return f"{int(m)}:{sec:06.3f}" if m else f"{sec:.3f}"


def short_ir(v):
    if not v:
        return ""
    return f"{v / 1000:.1f}k"


class RelativeWindow:
    def __init__(self, master, engine, cfg, menu):
        self.engine = engine
        self.cfg = cfg
        self.T = T = Themed(cfg)
        from scaling import ScaledFonts, load_layout, proportional_grip
        F = ScaledFonts(load_layout("relative").get("scale", cfg.get("overlay_scale", 1.0)))
        self.F = F
        self.win = win = tk.Toplevel(master)
        win.overrideredirect(True)
        win.attributes("-topmost", True)
        win.attributes("-alpha", cfg.get("overlay_alpha", 0.88))
        T.reg(win, bg="bg")
        x, y = cfg.get("overlay_x", 60), cfg.get("overlay_y", 60) + 330
        try:
            pos = json.loads(POS_FILE.read_text())
            x, y = pos["x"], pos["y"]
        except Exception:
            pass
        win.geometry(f"+{x}+{y}")
        self.menu = menu

        self.frame = frame = F.pad(T.reg(tk.Frame(win, highlightthickness=2), bg="bg", highlightbackground="accent"),
                                   padx=6, pady=3)
        frame.pack()
        self.head = head = T.reg(tk.Frame(frame), bg="bg")
        head.grid(row=0, column=0, columnspan=6, sticky="we")
        T.reg(tk.Label(head, text="RELATIVE", font=F(9, "bold"), pady=0), fg="accent", bg="bg").pack(side="left")
        self.status = T.reg(tk.Label(head, text="", font=F(8), pady=0), fg="label", bg="bg")
        self.status.pack(side="right")

        from credits import SHORT
        T.reg(tk.Label(frame, text=SHORT, fg="#5A5A5A", font=F(6), anchor="w", pady=0), bg="bg").grid(
            row=ROWS + 1, column=0, columnspan=6, sticky="w")
        self.rows = []
        for r in range(ROWS):
            cells = {
                "bar": T.reg(tk.Label(frame, text=" ", width=1, font=F(10)), bg="bg"),
                "pos": T.reg(tk.Label(frame, text="", font=F(10, "bold"), width=4, anchor="e"), fg="text", bg="bg"),
                "num": T.reg(tk.Label(frame, text="", font=F(10), width=4, anchor="e"), fg="text", bg="bg"),
                "name": T.reg(tk.Label(frame, text="", font=F(10), width=18, anchor="w"), fg="text", bg="bg"),
                "ir": T.reg(tk.Label(frame, text="", font=F(9), width=5, anchor="e"), fg="label", bg="bg"),
                "lic": tk.Label(frame, text="", font=F(8, "bold"), width=6, anchor="center"),
                "last": T.reg(tk.Label(frame, text="", font=F(9), width=8, anchor="e"), fg="label", bg="bg"),
                "gap": T.reg(tk.Label(frame, text="", font=F(11, "bold"), width=6, anchor="e"), fg="text", bg="bg"),
            }
            for w in cells.values():
                w.configure(pady=0)
            self.rows.append(cells)
        self.layout_columns()

        widgets = [win, frame, head] + list(frame.children.values()) + list(head.children.values())
        for w in widgets:
            w.bind("<ButtonPress-1>", self._start_move)
            w.bind("<B1-Motion>", self._move)
            w.bind("<ButtonRelease-1>", self._save_pos)
            w.bind("<Button-3>", lambda e: self.menu.tk_popup(e.x_root, e.y_root))
        self._drag = (0, 0)
        self.grip = proportional_grip(win, frame, F, "relative", T.c("bg"), T.c("label"))
        T.reg(self.grip, bg="bg", fg="label")
        self.visible = cfg.get("relative_enabled", True)
        if not self.visible:
            win.withdraw()
        win.after(200, self.refresh)

    def columns(self):
        cols = self.cfg.get("relative_columns") or DEFAULT_COLUMNS
        return [c for c, _, _ in COLUMNS if c in cols] or DEFAULT_COLUMNS

    def layout_columns(self):
        """설정에서 고른 열만 다시 배치."""
        order = ["bar"] + self.columns()
        for r, cells in enumerate(self.rows):
            for key, w in cells.items():
                w.grid_forget()
            for c, key in enumerate(order):
                cells[key].grid(row=r + 1, column=c, sticky="we", padx=(0, 3), pady=0)
        self.head.grid_configure(columnspan=len(order))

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


    # ---------------------------------------------------------------- 표시
    def refresh(self):
        try:
            self._refresh()
        except Exception as e:
            print(f"[Relative] {e}")
        self.win.after(200, self.refresh)

    def car_color(self, car, me=False):
        """글자 색: 내 차 > 피트 > 랩 앞섬(빨강) > 백마커(파랑) > 다른 클래스(클래스 색) > 같은 클래스(흰색)."""
        c = self.T.c
        cls = theme_class_color(self.cfg, car.get("class_short"), car.get("class_color"))
        if me:
            return c("accent"), cls
        if car.get("in_pit"):
            return c("pit"), cls
        if car.get("laps", 0) > 0:
            return c("lap_ahead"), cls
        if car.get("laps", 0) < 0:
            return c("lapped"), cls
        if car.get("same_class") is False and self.cfg.get("other_class_text", True):
            return readable(cls), cls
        return c("text"), cls

    def _set(self, cells, car, me=False):
        bg = self.T.c("me_bg") if me else self.T.c("bg")
        if car is None:
            for k, w in cells.items():
                w.configure(text="" if k != "bar" else " ", bg=bg if k != "bar" else self.T.c("bg"))
            return
        color, cls = self.car_color(car, me)
        pos = car.get("class_pos")
        pit = " PIT" if car.get("in_pit") else ""
        cells["bar"].configure(bg=cls)
        cells["pos"].configure(text=f"P{pos}" if pos else "", fg=color, bg=bg)
        cells["num"].configure(text=f"#{car.get('car_number') or ''}", fg=color, bg=bg)
        cells["name"].configure(text=(car.get("name") or "")[:18] + pit, fg=color, bg=bg)
        cells["ir"].configure(text=short_ir(car.get("irating")), bg=bg, fg=self.T.c("label"))
        lc, sr = lic_parts(car.get("lic"))
        if lc and self.cfg.get("sr_colors", True) and lc in LIC_COLORS:
            lbg, lfg = LIC_COLORS[lc]
            cells["lic"].configure(text=f"{lc} {sr}".strip(), bg=lbg, fg=lfg)
        else:
            cells["lic"].configure(text=f"{lc or ''} {sr}".strip(), bg=bg, fg=self.T.c("label"))
        cells["last"].configure(text=lap_str(car.get("last_lap_s")), bg=bg, fg=self.T.c("label"))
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
