# -*- coding: utf-8 -*-
"""Relative 창: 트랙 위에서 내 앞 N대, 나, 뒤 N대를 실시간 간격과 함께 표시.
글자 색 (위에 있는 규칙이 먼저):
- 회색: 피트에 있는 차
- 빨강: 나보다 한 랩 이상 앞선 차 (먼저 보내줘야 할 차) — 다른 클래스여도
- 파랑: 나보다 한 랩 이상 뒤진 차 (백마커) — 다른 클래스여도
- 클래스 색: 같은 랩인 다른 클래스 차 (멀티 클래스)
- 흰색: 같은 랩 · 같은 클래스 (순위 경쟁 상대)
- 왼쪽 색 막대: 클래스 색

설정 패널 → Relative:
  일반 : 앞/뒤 대수, 줄 높이, 줄 구분선, 칸 이름 보이기, 내 줄 강조
  내용 : 보일 칸과 순서, 레이스/퀄리/연습별 보이기
  헤더 : 제목, 세션 표시"""
from i18n import _t, _f  # noqa: E402  (언어: 한국어/English)

import json
import tkinter as tk

import ovcfg
from paths import DATA_DIR
from theme import Themed, class_color as theme_class_color, readable

POS_FILE = DATA_DIR / "relative_pos.json"

# iRacing 라이선스 색 (R 루키 빨강 · D 주황 · C 노랑 · B 초록 · A 파랑 · P 프로 검정)
LIC_COLORS = {"R": ("#D9342B", "#FFFFFF"), "D": ("#F07F1A", "#000000"), "C": ("#F2C21B", "#000000"),
              "B": ("#2FA84F", "#FFFFFF"), "A": ("#1F73D9", "#FFFFFF"), "P": ("#1C1C1C", "#FFFFFF"),
              "W": ("#1C1C1C", "#FFFFFF")}
# 칸: id → (글자 크기, 굵게, 폭(글자 수), 정렬, 칸 이름)
CELL = {"pos": (10, True, 4, "e", _t('순위')), "class_bar": (10, False, 1, "w", ""), "num": (10, False, 4, "e", "#"),
        "name": (10, False, 18, "w", _t('이름')), "lic": (8, True, 6, "center", "SR"), "ir": (9, False, 5, "e", "iR"),
        "gap": (11, True, 6, "e", _t('간격')), "last": (9, False, 8, "e", _t('지난 랩')), "best": (9, False, 8, "e", _t('베스트')),
        "pit": (8, True, 4, "center", "")}
ROW_PAD = {"compact": 0, "normal": 1, "wide": 3}

# 예전 버전과 호환 (설정 패널 v0.5.0)
COLUMNS = [(k, n, k in ovcfg.RELATIVE_ON) for k, n in ovcfg.RELATIVE_ITEMS]
DEFAULT_COLUMNS = [k for k, _, on in COLUMNS if on]


def lic_parts(lic):
    """'A 3.12' → ('A', '3.12'), 'Pro/WC 4.99' → ('P', '4.99')"""
    parts = (lic or "").split()
    if not parts:
        return None, ""
    return parts[0][:1].upper(), (parts[1] if len(parts) > 1 else "")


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
        self.F = F = ScaledFonts(load_layout("relative").get("scale", cfg.get("overlay_scale", 1.0)))
        self.win = win = tk.Toplevel(master)
        win.overrideredirect(True)
        win.attributes("-topmost", True)
        win.attributes("-alpha", cfg.get("overlay_alpha", 0.88))
        T.reg(win, bg="bg")
        x, y = cfg.get("overlay_x", 60), cfg.get("overlay_y", 60) + 470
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
        self.title_lbl = T.reg(tk.Label(head, text="RELATIVE", font=F(9, "bold"), pady=0), fg="accent", bg="bg")
        self.status = T.reg(tk.Label(head, text="", font=F(8), pady=0), fg="label", bg="bg")
        from credits import SHORT
        self.credit = T.reg(tk.Label(frame, text=SHORT, fg="#5A5A5A", font=F(6), anchor="w", pady=0), bg="bg")
        self.rows, self.names_row, self.lines = [], {}, []
        self._sig = None
        self._drag = (0, 0)
        self.grip = proportional_grip(win, frame, F, "relative", T.c("bg"), T.c("label"))
        T.reg(self.grip, bg="bg", fg="label")
        for w in (win, frame, head, self.title_lbl, self.status, self.credit):
            self._bind(w)
        self.rebuild()
        win.after(200, self.refresh)

    # ---------------------------------------------------------------- 설정
    def oc(self):
        return ovcfg.get(self.cfg, "relative")

    def columns(self):
        s = (self.engine.state or {}) if hasattr(self.engine, "state") else {}
        return ovcfg.visible_items(self.oc(), s.get("session_type")) or ["name", "gap"]

    def layout_columns(self):          # 예전 이름 (설정 패널 v0.5.0)
        self.rebuild()

    def _bind(self, w):
        w.bind("<ButtonPress-1>", self._start_move)
        w.bind("<B1-Motion>", self._move)
        w.bind("<ButtonRelease-1>", self._save_pos)
        w.bind("<Button-3>", lambda e: self.menu.tk_popup(e.x_root, e.y_root))

    def rebuild(self):
        """설정(앞뒤 대수 · 칸 · 줄 높이 등)이 바뀌면 줄을 다시 만듦."""
        oc = self.oc()
        cols = self.columns()
        sig = (tuple(cols), oc["ahead"], oc["behind"], oc["row_height"], oc["row_lines"], oc["column_names"],
               oc["header_title"], oc["header_session"])
        if sig == self._sig:
            return
        self._sig = sig
        F, T, frame = self.F, self.T, self.frame
        for cells in self.rows:
            for w in cells.values():
                w.destroy()
        for w in list(self.names_row.values()) + self.lines:
            w.destroy()
        self.rows, self.names_row, self.lines = [], {}, []
        self.cols = cols
        self.n_ahead, self.n_behind = oc["ahead"], oc["behind"]
        pad = ROW_PAD.get(oc["row_height"], 1)
        r = 0
        # 헤더
        for w in self.head.winfo_children():
            w.pack_forget()
        if oc["header_title"] or oc["header_session"]:
            self.head.grid(row=r, column=0, columnspan=len(cols), sticky="we")
            if oc["header_title"]:
                self.title_lbl.pack(side="left")
            if oc["header_session"]:
                self.status.pack(side="right")
            r += 1
        else:
            self.head.grid_forget()
        if oc["column_names"]:
            for c, key in enumerate(cols):
                size, bold, width, anchor, title = CELL[key]
                lbl = T.reg(tk.Label(frame, text=title, font=F(7, "bold"), width=width, anchor=anchor, pady=0),
                            fg="label", bg="bg")
                lbl.grid(row=r, column=c, sticky="we", padx=(0, 3))
                self._bind(lbl)
                self.names_row[key] = lbl
            r += 1
        for i in range(self.n_ahead + 1 + self.n_behind):
            cells = {}
            for c, key in enumerate(cols):
                size, bold, width, anchor, _title = CELL[key]
                w = tk.Label(frame, text="", font=F(size, "bold" if bold else "normal"), width=width, anchor=anchor,
                             pady=pad)
                if key != "lic":
                    T.reg(w, fg="text", bg="bg")
                w.grid(row=r, column=c, sticky="we", padx=(0, 3), pady=0)
                self._bind(w)
                cells[key] = w
            self.rows.append(cells)
            r += 1
            if oc["row_lines"] and i < self.n_ahead + self.n_behind:
                ln = T.reg(tk.Frame(frame, height=1), bg="label")
                ln.grid(row=r, column=0, columnspan=len(cols), sticky="we")
                self.lines.append(ln)
                r += 1
        self.credit.grid(row=r, column=0, columnspan=max(1, len(cols)), sticky="w")
        try:
            self.grip.lift()
        except tk.TclError:
            pass

    # ---------------------------------------------------------------- 창
    def _start_move(self, e):
        self._drag = (e.x_root - self.win.winfo_x(), e.y_root - self.win.winfo_y())

    def _move(self, e):
        self.win.geometry(f"+{e.x_root - self._drag[0]}+{e.y_root - self._drag[1]}")

    def _save_pos(self, _e=None):
        try:
            POS_FILE.parent.mkdir(exist_ok=True)
            POS_FILE.write_text(json.dumps({"x": self.win.winfo_x(), "y": self.win.winfo_y()}))
        except Exception:
            pass

    # ---------------------------------------------------------------- 표시
    def refresh(self):
        try:
            self.rebuild()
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
        hl = me and self.oc().get("highlight_me", True)
        bg = self.T.c("me_bg") if hl else self.T.c("bg")
        if car is None:
            for k, w in cells.items():
                w.configure(text="", bg=self.T.c("bg") if k == "class_bar" else bg)
            return
        color, cls = self.car_color(car, me)
        label = self.T.c("label")
        for k, w in cells.items():
            if k == "pos":
                p = car.get("class_pos")
                w.configure(text=f"P{p}" if p else "", fg=color, bg=bg)
            elif k == "class_bar":
                w.configure(text="", bg=cls)
            elif k == "num":
                w.configure(text=f"#{car.get('car_number') or ''}", fg=color, bg=bg)
            elif k == "name":
                pit = " PIT" if car.get("in_pit") and "pit" not in cells else ""
                w.configure(text=(car.get("name") or "")[:18] + pit, fg=color, bg=bg)
            elif k == "ir":
                w.configure(text=short_ir(car.get("irating")), fg=label, bg=bg)
            elif k == "lic":
                lc, sr = lic_parts(car.get("lic"))
                if lc and self.cfg.get("sr_colors", True) and lc in LIC_COLORS:
                    lbg, lfg = LIC_COLORS[lc]
                    w.configure(text=f"{lc} {sr}".strip(), bg=lbg, fg=lfg)
                else:
                    w.configure(text=f"{lc or ''} {sr}".strip(), bg=bg, fg=label)
            elif k == "gap":
                w.configure(text="" if me else f"{car.get('gap_s', 0.0):.1f}", fg=color, bg=bg)
            elif k == "last":
                w.configure(text=lap_str(car.get("last_lap_s")), fg=label, bg=bg)
            elif k == "best":
                w.configure(text=lap_str(car.get("best_lap_s")), fg=label, bg=bg)
            elif k == "pit":
                w.configure(text="PIT" if car.get("in_pit") else "", fg=self.T.c("pit"), bg=bg)

    def _refresh(self):
        v = self.engine.view()
        live, s = v["live"], v["state"]
        if not live:
            self.status.configure(text=_t('데이터 대기'))
            for cells in self.rows:
                self._set(cells, None)
            return
        self.status.configure(text=f"{s.get('session_type', '')}" if s else "")
        na, nb = self.n_ahead, self.n_behind
        ahead = list(reversed((live.get("on_track_ahead") or [])[:na]))       # 먼 차가 위
        behind = (live.get("on_track_behind") or [])[:nb]
        cars = [None] * (na - len(ahead)) + ahead + [live.get("me")] + behind + [None] * (nb - len(behind))
        for i, (cells, car) in enumerate(zip(self.rows, cars)):
            self._set(cells, car, me=(i == na))
