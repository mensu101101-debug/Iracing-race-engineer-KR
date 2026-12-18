# -*- coding: utf-8 -*-
"""스포터 창: 내 차를 가운데 두고 왼쪽·오른쪽 옆 차와 같은 줄 앞·뒤 차를 그림 + 몇 미터인지.

- 옆 차가 겹쳐 있으면 빨간 차 + "1.8m 겹침", 막 벗어났으면 노란 차 + "앞 0.6m"
- 창 가장자리에 세로 막대: 눈 끝으로도 '옆에 차 있음'을 알 수 있게
- 같은 줄 앞·뒤 차는 가운데 줄에 흐리게 + 거리
- 아무도 가까이 없으면 투명해짐 (설정: spotter_autohide). 이동 모드에서는 항상 보임
- 1 칸 = 1 m 비율로 그려서 거리가 눈에 바로 들어오게 (위·아래 9 m까지)"""

import json
import tkinter as tk

from paths import DATA_DIR
from scaling import ScaledFonts, load_layout, proportional_grip
from spotter import CAR_LEN_M, SIDE_RANGE_M
from theme import Themed

POS_FILE = DATA_DIR / "spotter_pos.json"
BASE_W, BASE_H = 250, 260
RANGE_M = SIDE_RANGE_M + 1.0
OVERLAP = "#FF3B30"
NEAR = "#FFC233"


class SpotterWindow:
    def __init__(self, master, engine, cfg):
        self.engine, self.cfg = engine, cfg
        self.T = T = Themed(cfg)
        self.F = F = ScaledFonts(load_layout("spotter").get("scale", 1.0))
        self.state = "on"
        self.win = win = tk.Toplevel(master)
        win.overrideredirect(True)
        win.attributes("-topmost", True)
        self.alpha = cfg.get("overlay_alpha", 0.88)
        win.attributes("-alpha", self.alpha)
        T.reg(win, bg="bg")
        x, y = cfg.get("overlay_x", 60) + 720, cfg.get("overlay_y", 60) + 60
        try:
            pos = json.loads(POS_FILE.read_text())
            x, y = pos["x"], pos["y"]
        except Exception:
            pass
        win.geometry(f"+{x}+{y}")
        self.frame = frame = T.reg(tk.Frame(win, highlightthickness=2), bg="bg", highlightbackground="accent")
        frame.pack(fill="both", expand=True)
        self.cv = cv = tk.Canvas(frame, highlightthickness=0, bd=0)
        T.reg(cv, bg="bg")
        cv.pack()
        for w in (win, frame, cv):
            w.bind("<ButtonPress-1>", self._start_move)
            w.bind("<B1-Motion>", self._move)
            w.bind("<ButtonRelease-1>", self._save_pos)
        self._drag = (0, 0)
        self.grip = proportional_grip(win, frame, F, "spotter", T.c("bg"), T.c("label"))
        T.reg(self.grip, bg="bg", fg="label")
        self._last = None
        self._hidden = False
        win.after(100, self._tick)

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

    def on_mode(self, st):
        self.state = st
        try:
            self.frame.configure(highlightthickness=3 if st == "move" else 2)
            if st == "move":
                self.grip.place(relx=1.0, rely=1.0, anchor="se")
                self.grip.lift()
            else:
                self.grip.place_forget()
        except tk.TclError:
            pass
        self._last = None

    def set_alpha(self, a):
        self.alpha = a
        if not self._hidden:
            self.win.attributes("-alpha", a)

    # ---------------------------------------------------------------- 그리기
    def _tick(self):
        try:
            self._draw()
        except Exception as e:
            print(f"[스포터 창] {e}")
        self.win.after(33, self._tick)

    def _draw(self):
        if self.state == "off":
            return
        sp = self.engine.spotter
        if self.state == "move" and not (sp and sp.get("active")):
            sp = DEMO                                   # 이동 모드에서는 예시 그림
        s = self.F.scale
        key = (repr(sp), round(s, 3), self.state, self.T.c("bg"))
        if key == self._last:
            return
        self._last = key
        idle = not sp or not (sp.get("active") or _close(sp.get("ahead")) or _close(sp.get("behind")))
        hide = idle and self.state == "on" and self.cfg.get("spotter_autohide", True)
        if hide != self._hidden:
            self._hidden = hide
            self.win.attributes("-alpha", 0.0 if hide else self.alpha)
        W, H = int(BASE_W * s), int(BASE_H * s)
        cv = self.cv
        if int(cv.cget("width")) != W or int(cv.cget("height")) != H:
            cv.configure(width=W, height=H)
        cv.delete("all")
        c = self.T.c
        cx, cy = W / 2, H / 2 + 6 * s
        ppm = (H - 40 * s) / (2 * RANGE_M)              # 1 m당 픽셀
        car_w, car_h = 26 * s, CAR_LEN_M * ppm
        lane = 46 * s
        # 1 m 눈금선 (흐리게) + 제목
        for m in range(-int(RANGE_M), int(RANGE_M) + 1, 2):
            y = cy - m * ppm
            cv.create_line(cx - lane - car_w, y, cx + lane + car_w, y, fill=_mix(c("bg"), c("label"), 0.12))
        cv.create_text(12 * s, 6 * s, text="SPOTTER", anchor="nw", fill=c("accent"),
                       font=("Malgun Gothic", max(6, int(8 * s)), "bold"))
        if self.state == "move":
            cv.create_text(W - 8 * s, 6 * s, text="이동 모드", anchor="ne", fill=c("accent"),
                           font=("Malgun Gothic", max(6, int(7 * s)), "bold"))

        def car(x, d_m, color, outline=None, num=None, dim=False):
            y = cy - max(-RANGE_M, min(RANGE_M, d_m)) * ppm
            cv.create_rectangle(x - car_w / 2, y - car_h / 2, x + car_w / 2, y + car_h / 2,
                                fill=color, outline=outline or color, width=max(1, int(2 * s)))
            if num:
                cv.create_text(x, y, text=str(num), fill="#000000" if not dim else c("bg"),
                               font=("Malgun Gothic", max(6, int(8 * s)), "bold"))
            return y

        def label(x, y, text, color, anchor):
            cv.create_text(x, y, text=text, anchor=anchor, fill=color,
                           font=("Malgun Gothic", max(7, int(11 * s)), "bold"))

        # 같은 줄 앞·뒤
        for k in ("ahead", "behind"):
            o = (sp or {}).get(k)
            if not o:
                continue
            if abs(o["d_m"]) <= RANGE_M:
                car(cx, o["d_m"], _mix(c("bg"), c("text"), 0.35), num=o.get("num"), dim=True)
            ty = 22 * s if k == "ahead" else H - 10 * s
            if _close(o):
                label(cx, ty, f"{'앞' if k == 'ahead' else '뒤'} {o['gap_m']:.1f}m", c("text"), "center")
        # 내 차
        car(cx, 0, c("accent"))
        # 옆 차
        for side, sign in (("left", -1), ("right", 1)):
            cars = (sp or {}).get(side) or []
            x = cx + sign * lane
            edge = 3 * s if sign < 0 else W - 3 * s
            if cars:
                worst = OVERLAP if any(o["overlap"] for o in cars) else NEAR
                cv.create_rectangle(edge - 3 * s, 4 * s, edge + 3 * s, H - 4 * s, fill=worst, outline=worst)
            for o in cars:
                col = OVERLAP if o["overlap"] else NEAR
                y = car(x, o["d_m"], col, num=o.get("num"))
                txt = f"{o['gap_m']:.1f}m\n겹침" if o["overlap"] else f"{'앞' if o['d_m'] > 0 else '뒤'}\n{o['gap_m']:.1f}m"
                tx = x + sign * (car_w / 2 + 4 * s)
                label(tx, y, txt, col, "w" if sign > 0 else "e")


def _close(o, m=10.0):
    return bool(o) and abs(o["d_m"]) - CAR_LEN_M <= m


def _mix(a, b, t):
    try:
        a, b = a.lstrip("#"), b.lstrip("#")
        ra, ga, ba = int(a[0:2], 16), int(a[2:4], 16), int(a[4:6], 16)
        rb, gb, bb = int(b[0:2], 16), int(b[2:4], 16), int(b[4:6], 16)
        return "#%02x%02x%02x" % (round(ra + (rb - ra) * t), round(ga + (gb - ga) * t), round(ba + (bb - ba) * t))
    except Exception:
        return b if isinstance(b, str) and b.startswith("#") else "#444444"


DEMO = {"active": True, "left": [{"idx": 1, "num": "21", "d_m": -2.4, "overlap": True, "gap_m": 2.2}],
        "right": [{"idx": 2, "num": "8", "d_m": 5.3, "overlap": False, "gap_m": 0.7}],
        "ahead": {"idx": 3, "num": "44", "d_m": 11.0, "overlap": False, "gap_m": 6.4}, "behind": None}
