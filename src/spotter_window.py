# -*- coding: utf-8 -*-
"""스포터 창 — 두 가지 모양 (설정 패널 → 스포터 → 일반 → 모양)

1) 레이더: 둥근 캡슐 안에 내 차(가운데)와 왼쪽·오른쪽 옆 차, 같은 줄 앞·뒤 차를 1 m 비율로 그림
   - 겹침: 빨강 + "2.2m 겹침" / 막 벗어남: 노랑 + "앞 0.7m"
   - 옆에 차가 있으면 그쪽 가장자리가 빛남
2) 바: 화면 왼쪽·오른쪽에 세로 막대 두 개 (미러 근처에 두기 좋음)
   - 평소엔 흐린 회색 막대, 옆에 차가 오면 그 차가 있는 앞뒤 구간이 주황(겹침은 빨강)으로 채워짐
   - 막대 가운데 흰 눈금 두 개 = 내 차의 앞·뒤 끝. 아래에 거리(m)

'항상 보이기'(기본): 옆에 차가 없어도 흐리게 보임. 끄면 차가 가까이 올 때만 보임.
iRacing은 옆 차 '있음'만 알려 주고 거리는 안 줘서, 차마다 트랙 위치로 앞뒤 거리를 계산해 합침."""
from i18n import _t, _f  # noqa: E402  (언어: 한국어/English)

import json
import sys
import tkinter as tk

import ovcfg
from paths import DATA_DIR
from scaling import ScaledFonts, load_layout, proportional_grip, save_layout
from spotter import CAR_LEN_M
from theme import Themed

POS_FILE = DATA_DIR / "spotter_pos.json"
BARS_FILE = DATA_DIR / "spotter_bars.json"
KEY = "#010203"                 # 이 색은 투명하게 (Windows) → 네모 상자 없이 둥근 모양만 보임
OVERLAP = "#FF4136"
NEAR = "#FFB020"
TRACK = "#3A4049"
FONT = "Malgun Gothic"


def _transparent(win):
    if sys.platform == "win32":
        try:
            win.attributes("-transparentcolor", KEY)
            return True
        except tk.TclError:
            pass
    return False


def rounded(cv, x1, y1, x2, y2, r, **kw):
    r = max(0, min(r, (x2 - x1) / 2, (y2 - y1) / 2))
    pts = [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y2 - r, x2, y2, x2 - r, y2, x1 + r, y2, x1, y2,
           x1, y2 - r, x1, y1 + r, x1, y1]
    return cv.create_polygon(pts, smooth=True, **kw)


def _mix(a, b, t):
    try:
        a, b = a.lstrip("#"), b.lstrip("#")
        ca = [int(a[i:i + 2], 16) for i in (0, 2, 4)]
        cb = [int(b[i:i + 2], 16) for i in (0, 2, 4)]
        return "#%02x%02x%02x" % tuple(round(x + (y - x) * t) for x, y in zip(ca, cb))
    except Exception:
        return "#444444"


def _close(o, m=10.0):
    return bool(o) and abs(o["d_m"]) - CAR_LEN_M <= m


DEMO = {"active": True, "left": [{"idx": 1, "num": "21", "d_m": -2.4, "overlap": True, "gap_m": 2.2}],
        "right": [{"idx": 2, "num": "8", "d_m": 5.3, "overlap": False, "gap_m": 0.7}],
        "ahead": {"idx": 3, "num": "44", "d_m": 11.0, "overlap": False, "gap_m": 6.4}, "behind": None}


class _Movable:
    """끌어서 옮기기 + 위치 저장."""

    def _make_movable(self, win, widgets, save):
        st = {}

        def press(e):
            st["d"] = (e.x_root - win.winfo_x(), e.y_root - win.winfo_y())

        def motion(e):
            if "d" in st:
                win.geometry(f"+{e.x_root - st['d'][0]}+{e.y_root - st['d'][1]}")

        def release(_e):
            st.clear()
            save()
        for w in widgets:
            w.bind("<ButtonPress-1>", press)
            w.bind("<B1-Motion>", motion)
            w.bind("<ButtonRelease-1>", release)


class SpotterWindow(_Movable):
    def __init__(self, master, engine, cfg):
        self.engine, self.cfg = engine, cfg
        self.T = Themed(cfg)
        self.F = ScaledFonts(load_layout("spotter").get("scale", 1.0))
        self.state = "on"
        self.alpha = 0.9
        self._hidden = False
        self._last = None
        sw, sh = master.winfo_screenwidth(), master.winfo_screenheight()

        # ---- 레이더 창
        self.win = win = tk.Toplevel(master)
        win.overrideredirect(True)
        win.attributes("-topmost", True)
        win.configure(bg=KEY)
        self.keyed = _transparent(win)
        # 처음 켤 때(위치 저장 전)는 화면 오른쪽 가장자리 가운데 → 운전 시야를 안 가림
        self._sw, self._sh = sw, sh
        x, y = sw - int(230 * self.F.scale) - 24, sh // 2 - int(250 * self.F.scale) // 2
        self._auto_place = True
        try:
            pos = json.loads(POS_FILE.read_text())
            x, y = pos["x"], pos["y"]
            self._auto_place = False
        except Exception:
            pass
        win.geometry(f"+{x}+{y}")
        self.cv = tk.Canvas(win, highlightthickness=0, bd=0, bg=KEY if self.keyed else "#0d0f12")
        self.cv.pack()
        self.grip = proportional_grip(win, win, self.F, "spotter", "#1b2027", "#8a94a3")
        self._make_movable(win, [win, self.cv], lambda: self._save(POS_FILE, win))

        # ---- 바 창 2개 (왼쪽 · 오른쪽)
        bars = {}
        try:
            bars = json.loads(BARS_FILE.read_text())
        except Exception:
            pass
        self.bars = {}
        for side, dx in (("left", -340), ("right", 340)):
            b = tk.Toplevel(master)
            b.overrideredirect(True)
            b.attributes("-topmost", True)
            b.configure(bg=KEY)
            _transparent(b)
            cv = tk.Canvas(b, highlightthickness=0, bd=0, bg=KEY if self.keyed else "#0d0f12")
            cv.pack()
            p = bars.get(side) or {"x": sw // 2 + dx - 20, "y": sh // 2 - 200}
            b.geometry(f"+{p['x']}+{p['y']}")
            self._make_movable(b, [b, cv], self._save_bars)
            b.withdraw()
            self.bars[side] = (b, cv)
        self.style = None
        self.apply_style()
        win.after(100, self._tick)

    # ---------------------------------------------------------------- 설정 · 창
    def oc(self):
        return ovcfg.get(self.cfg, "spotter")

    def windows(self):
        """지금 모양에서 쓰는 창들 (OverlayModes가 켜고 끔)."""
        return [self.win] if self.style == "radar" else [b for b, _cv in self.bars.values()]

    def all_windows(self):
        return [self.win] + [b for b, _cv in self.bars.values()]

    def apply_style(self):
        oc = self.oc()
        style = oc.get("style", "radar")
        if style != self.style:
            self.style = style
            for w in self.all_windows():
                if w not in self.windows():
                    w.withdraw()
            if getattr(self, "on_style_change", None):
                self.on_style_change()
        self.alpha = max(0.2, min(1.0, oc.get("opacity", 90) / 100))
        self._last = None

    def _save(self, path, win):
        if path == POS_FILE:
            self._auto_place = False
        try:
            path.parent.mkdir(exist_ok=True)
            path.write_text(json.dumps({"x": win.winfo_x(), "y": win.winfo_y()}))
        except Exception:
            pass

    def _save_bars(self):
        try:
            BARS_FILE.parent.mkdir(exist_ok=True)
            BARS_FILE.write_text(json.dumps({s: {"x": b.winfo_x(), "y": b.winfo_y()} for s, (b, _c) in self.bars.items()}))
        except Exception:
            pass

    def on_mode(self, st):
        self.state = st
        try:
            if st == "move" and self.style == "radar":
                self.grip.place(relx=1.0, rely=1.0, anchor="se")
                self.grip.lift()
            else:
                self.grip.place_forget()
        except tk.TclError:
            pass
        self._last = None

    def set_alpha(self, a):
        self.alpha = a
        self._last = None

    def set_scale(self, pct):
        self.F.set_scale(pct / 100)
        save_layout("spotter", scale=round(self.F.scale, 3))
        self._last = None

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
        oc = self.oc()
        if oc.get("style", "radar") != self.style:
            self.apply_style()
        sp = self.engine.spotter
        demo = self.state == "move" and not (sp and sp.get("active"))
        if demo:
            sp = DEMO                                   # 이동 모드에서는 예시 그림
        s = self.F.scale
        key = (repr(sp), round(s, 3), self.state, self.style, oc.get("always_visible"), oc.get("show_distance"),
               oc.get("range_m"), oc.get("bar_length"), self.alpha)
        if key == self._last:
            return
        self._last = key
        idle = not sp or not (sp.get("active") or sp.get("beside") or _close(sp.get("ahead"))
                              or _close(sp.get("behind")))
        hide = idle and self.state == "on" and not oc.get("always_visible", True)
        a = 0.0 if hide else (self.alpha * (0.55 if idle and self.state == "on" else 1.0))
        for w in self.windows():
            try:
                w.attributes("-alpha", a)
            except tk.TclError:
                pass
        if self.style == "radar":
            self._draw_radar(sp, s, oc)
        else:
            self._draw_bars(sp, s, oc)

    # ---- 레이더
    def _draw_radar(self, sp, s, oc):
        rng = float(oc.get("range_m", 10))
        W, H = int(230 * s), int(250 * s)
        cv = self.cv
        if int(cv.cget("width")) != W or int(cv.cget("height")) != H:
            cv.configure(width=W, height=H)
            if self._auto_place:                        # 크기가 바뀌어도 오른쪽 가장자리에 붙어 있게
                self.win.geometry(f"+{self._sw - W - 24}+{self._sh // 2 - H // 2}")
        cv.delete("all")
        c = self.T.c
        bg = "#14181d"
        move = self.state == "move"
        rounded(cv, 2, 2, W - 2, H - 2, 26 * s, fill=bg, outline=c("accent") if move else "#2a3038",
                width=max(1, int((2 if move else 1) * s)))
        cx, cy = W / 2, H / 2
        ppm = (H - 36 * s) / (2 * rng)
        car_w, car_h = 24 * s, CAR_LEN_M * ppm
        lane = 46 * s
        # 차선 안내 (흐린 세로줄) + 2 m 눈금
        for lx in (cx - lane, cx, cx + lane):
            cv.create_line(lx, 18 * s, lx, H - 18 * s, fill="#1f252d", width=max(1, int(car_w)), capstyle="round")
        for m in range(-int(rng), int(rng) + 1, 2):
            y = cy - m * ppm
            cv.create_line(cx - lane - 6 * s, y, cx - lane + 6 * s, y, fill="#2c333c")
            cv.create_line(cx + lane - 6 * s, y, cx + lane + 6 * s, y, fill="#2c333c")
        if move:
            cv.create_text(cx, 12 * s, text=_t('스포터 · 이동 모드'), fill=c("accent"), font=(FONT, max(6, int(7 * s)), "bold"))

        def car(x, d_m, color, num=None, dim=False):
            y = cy - max(-rng, min(rng, d_m)) * ppm
            rounded(cv, x - car_w / 2, y - car_h / 2, x + car_w / 2, y + car_h / 2, 7 * s, fill=color, outline="")
            cv.create_rectangle(x - car_w / 2 + 4 * s, y - car_h / 2 + 5 * s, x + car_w / 2 - 4 * s,
                                y - car_h / 2 + 9 * s, fill=_mix(color, "#000000", 0.35), outline="")
            if num:
                cv.create_text(x, y + 3 * s, text=str(num), fill="#111111" if not dim else "#8a94a3",
                               font=(FONT, max(6, int(8 * s)), "bold"))
            return y

        def label(x, y, text, color, anchor):
            cv.create_text(x, y, text=text, anchor=anchor, fill=color, font=(FONT, max(7, int(10 * s)), "bold"),
                           justify="center")

        for k in ("ahead", "behind"):
            o = (sp or {}).get(k)
            if not o or abs(o["d_m"]) > rng:
                continue
            y = car(cx, o["d_m"], "#4a525d", num=o.get("num"), dim=True)
            if oc.get("show_distance", True) and _close(o):
                label(cx, y + (-car_h / 2 - 9 * s if k == "ahead" else car_h / 2 + 9 * s),
                      _f('{0} {1:.1f}m', _t('앞 ').strip() if k == 'ahead' else _t('뒤 ').strip(), o['gap_m']), "#c9d1db", "center")
        car(cx, 0, c("accent"))
        beside = (sp or {}).get("beside") or []
        if (sp or {}).get("mode") in ("replay", "watch"):
            cap = (_t('리플레이') if sp["mode"] == "replay" else _t('관전')) + (f" · #{sp['base_num']}" if sp.get("base_num") else "")
            if not sp.get("sided", True):
                cap += _t(' · 좌우 모름')
            cv.create_text(cx, H - 11 * s, text=cap, fill="#8a94a3", font=(FONT, max(6, int(7 * s))))
        for o in beside:                       # 좌우를 모르는 옆 차: 가운데 한 대만, 양쪽으로 넓은 점선 테두리
            col = OVERLAP if o["overlap"] else NEAR
            y = cy - max(-rng, min(rng, o["d_m"])) * ppm
            x1, x2 = cx - lane - car_w / 2, cx + lane + car_w / 2
            cv.create_rectangle(x1, y - car_h / 2, x2, y + car_h / 2, outline=col, width=max(1, int(2 * s)),
                                dash=(4, 3))
            for ex in (7 * s, W - 7 * s):      # 양쪽 가장자리도 흐리게
                cv.create_line(ex, 30 * s, ex, H - 30 * s, fill=_mix(col, bg, 0.5), width=max(2, int(4 * s)),
                               capstyle="round")
            if oc.get("show_distance", True):
                txt = (_f('옆 #{0} · ', o['num']) if o.get("num") else _t('옆 · ')) + (
                    _f('{0:.1f}m 겹침', o['gap_m']) if o["overlap"] else _f('{0} {1:.1f}m', _t('앞 ').strip() if o['d_m'] > 0 else _t('뒤 ').strip(), o['gap_m']))
                ty = y - car_h / 2 - 10 * s if o["d_m"] >= 0 else y + car_h / 2 + 10 * s   # 내 차와 안 겹치는 쪽
                cv.create_text(cx, ty, text=txt, fill=col, font=(FONT, max(7, int(9 * s)), "bold"))
        car(cx, 0, c("accent"))                # 내 차는 점선 위에 다시 그림
        for side, sign in (("left", -1), ("right", 1)):
            cars = (sp or {}).get(side) or []
            if cars:
                worst = OVERLAP if any(o["overlap"] for o in cars) else NEAR
                ex = 7 * s if sign < 0 else W - 7 * s                 # 그쪽 가장자리가 빛남
                cv.create_line(ex, 30 * s, ex, H - 30 * s, fill=worst, width=max(2, int(5 * s)), capstyle="round")
            for o in cars:
                col = OVERLAP if o["overlap"] else NEAR
                x = cx + sign * lane
                y = car(x, o["d_m"], col, num=o.get("num"))
                if oc.get("show_distance", True):
                    txt = _f('{0:.1f}m\n겹침', o['gap_m']) if o["overlap"] else _f('{0}\n{1:.1f}m', _t('앞 ').strip() if o['d_m'] > 0 else _t('뒤 ').strip(), o['gap_m'])
                    label(x + sign * (car_w / 2 + 22 * s), y, txt, col, "center")

    # ---- 바
    def _draw_bars(self, sp, s, oc):
        rng = float(oc.get("range_m", 10))
        L = int(oc.get("bar_length", 260) * s)
        bw = int(16 * s)
        W, H = int(bw + 80 * s), L + int(26 * s)
        move = self.state == "move"
        for side, (_b, cv) in self.bars.items():
            if int(cv.cget("width")) != W or int(cv.cget("height")) != H:
                cv.configure(width=W, height=H)
            cv.delete("all")
            x1, x2 = (W - bw) / 2, (W + bw) / 2
            y1, y2 = 2, L
            rounded(cv, x1, y1, x2, y2, bw / 2, fill=TRACK, outline=self.T.c("accent") if move else "")
            ppm = (y2 - y1) / (2 * rng)
            mid = (y1 + y2) / 2

            def ypos(d):
                return mid - max(-rng, min(rng, d)) * ppm
            cars = (sp or {}).get(side) or []
            for o in cars:
                col = OVERLAP if o["overlap"] else NEAR
                ya, yb = ypos(o["d_m"] + CAR_LEN_M / 2), ypos(o["d_m"] - CAR_LEN_M / 2)
                rounded(cv, x1, ya, x2, yb, bw / 2, fill=col, outline="")
            for o in (sp or {}).get("beside") or []:          # 좌우 모름: 양쪽 막대에 점선 테두리
                col = OVERLAP if o["overlap"] else NEAR
                ya, yb = ypos(o["d_m"] + CAR_LEN_M / 2), ypos(o["d_m"] - CAR_LEN_M / 2)
                rounded(cv, x1, ya, x2, yb, bw / 2, fill=TRACK, outline=col, width=max(1, int(2 * s)))
            if not cars and (sp or {}).get("beside"):
                cars = sp["beside"]
            # 내 차 앞·뒤 끝 표시
            for d in (CAR_LEN_M / 2, -CAR_LEN_M / 2):
                yy = ypos(d)
                cv.create_line(x1 - 4 * s, yy, x2 + 4 * s, yy, fill="#FFFFFF", width=max(1, int(2 * s)))
            if cars and oc.get("show_distance", True):
                o = min(cars, key=lambda o: abs(o["d_m"]))
                txt = f"{o['gap_m']:.1f}m" + (_t(' 겹침') if o["overlap"] else "")
                cv.create_text(W / 2, L + 12 * s, text=txt, fill=OVERLAP if o["overlap"] else NEAR,
                               font=(FONT, max(7, int(9 * s)), "bold"))
            elif move:
                cv.create_text(W / 2, L + 12 * s, text=_t('왼쪽') if side == "left" else _t('오른쪽'), fill=self.T.c("accent"),
                               font=(FONT, max(6, int(8 * s)), "bold"))
