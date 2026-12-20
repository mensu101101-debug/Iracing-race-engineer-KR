# -*- coding: utf-8 -*-
"""스탠딩 창: 클래스별 순위표 (iOverlay 스탠딩과 같은 구성).
설정 패널 → 스탠딩:
  일반       : 줄 높이 · 줄 구분(선/줄무늬) · 위에서 몇 명 · 다른 클래스 몇 명 · 내 앞뒤 몇 명 ·
               순위 바뀜 표시 · 내 줄 강조 · 칸 이름 · 이름/팀 칸 폭
  내용       : 보일 칸 · 순서 · 레이스/퀄리/연습별
  클래스 헤더 : 클래스 이름 · 대수 · SOF · 채움 선 · 클래스 베스트 랩
  헤더       : 제목 · 세션"""
from i18n import _t, _f, is_en  # noqa: E402  (언어: 한국어/English)

import json
import time
import tkinter as tk

import ovcfg
import standings as stmod
from paths import DATA_DIR
from relative_window import LIC_COLORS, lap_str, lic_parts
from theme import Themed

POS_FILE = DATA_DIR / "standings_pos.json"
ROW_H = {"compact": 19, "normal": 23, "wide": 28}
# 칸: id → (폭 px, 정렬, 칸 이름)
COLS = {"pos": (26, "e", "P"), "class_bar": (6, "w", ""), "num": (34, "e", "#"), "flag": (28, "c", "" if is_en() else _t('국가')),
        "team": (None, "w", _t('팀')), "lic": (50, "c", "SR"), "ir": (40, "e", "iR"), "ir_delta": (36, "e", "±iR"),
        "car": (74, "w", _t('차')), "interval": (52, "e", "Int" if is_en() else _t('앞차')), "last": (64, "e", _t('지난 랩')),
        "best": (64, "e", _t('베스트')), "tire": (48, "c", _t('타이어')), "name": (None, "w", _t('이름')),
        "gap": (56, "e", _t('선두')), "lap_delta": (34, "e", _t('랩')), "pit": (36, "c", _t('피트')),
        "pit_lane": (44, "e", _t('피트레인')), "rel": (48, "e", "Rel"), "pit_box": (44, "e", _t('박스')),
        "gained": (36, "e", "±P"), "black": (22, "c", ""), "avg5": (64, "e", _t('5랩')),
        "avg10": (64, "e", _t('10랩')), "p2p": (34, "e", "P2P")}
import flags


def sec(v, plus=False, d=1):
    if v is None:
        return ""
    if plus:
        return f"+{v:.{d}f}" if v >= 0 else f"{v:.{d}f}"
    return f"{v:.{d}f}"


class StandingsWindow:
    def __init__(self, master, engine, cfg, menu):
        self.engine, self.cfg, self.menu = engine, cfg, menu
        self.T = T = Themed(cfg)
        from scaling import ScaledFonts, load_layout, proportional_grip
        self.F = F = ScaledFonts(load_layout("standings").get("scale", 1.0))
        self.win = win = tk.Toplevel(master)
        win.overrideredirect(True)
        win.attributes("-topmost", True)
        win.attributes("-alpha", 0.88)
        T.reg(win, bg="bg")
        sw = master.winfo_screenwidth()
        x, y = sw - 620, 80
        try:
            pos = json.loads(POS_FILE.read_text())
            x, y = pos["x"], pos["y"]
        except Exception:
            pass
        win.geometry(f"+{x}+{y}")
        self.frame = frame = T.reg(tk.Frame(win, highlightthickness=2), bg="bg", highlightbackground="accent")
        frame.pack()
        self.cv = tk.Canvas(frame, width=400, height=200, highlightthickness=0, bd=0)
        T.reg(self.cv, bg="bg")
        self.cv.pack(padx=0, pady=0)
        self.hist = stmod.History()
        self.prev_pos = {}           # 순위 바뀜 표시용 {idx: (순위, 바뀐 시각, +/-)}
        self.state = "off"
        self._drag = (0, 0)
        self.grip = proportional_grip(win, frame, F, "standings", T.c("bg"), T.c("label"))
        T.reg(self.grip, bg="bg", fg="label")
        from credits import SHORT
        self.credit = SHORT
        for w in (win, frame, self.cv):
            w.bind("<ButtonPress-1>", self._start_move)
            w.bind("<B1-Motion>", self._move)
            w.bind("<ButtonRelease-1>", self._save_pos)
            w.bind("<Button-3>", lambda e: self.menu.tk_popup(e.x_root, e.y_root))
        win.after(300, self.refresh)

    # ------------------------------------------------------------ 창 조작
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

    # ------------------------------------------------------------ 그리기
    def refresh(self):
        try:
            self._refresh()
        except Exception as e:
            print(f"[스탠딩] {e}")
        self.win.after(250, self.refresh)

    def _refresh(self):
        v = self.engine.view()
        s, meta = v.get("state") or {}, v.get("meta") or {}
        if s.get("cars"):
            self.hist.update(s, meta)
        if self.state == "off" or not self.win.winfo_viewable():
            return
        oc = ovcfg.get(self.cfg, "standings")
        kind = ovcfg.session_kind(s.get("session_type"))
        cols = ovcfg.visible_items(oc, s.get("session_type")) or ["pos", "name"]
        heads = [it["id"] for it in oc.get("class_header", []) if it.get("on") and it.get(kind, True)]
        import irlog
        stmod.MODEL = irlog.load_model(self.cfg)
        data = stmod.build(s, meta, self.hist, oc, race=kind == "race") if s.get("cars") else None
        self.draw(oc, cols, heads, data, s, kind)

    def _cell(self, cid, r, kind):
        """칸 글자, 색(None = 기본), 배경 색(배지)"""
        T = self.T
        if cid == "pos":
            return str(r["pos"]), None, None
        if cid == "num":
            return f"#{r['num']}" if r.get("num") else "", T.c("label"), None
        if cid == "flag":
            return "", None, None                      # 국기 그림은 draw()에서
        if cid == "team":
            return r.get("team") or r.get("name") or "", None, None
        if cid == "name":
            return r.get("name") or "", None, None
        if cid == "lic":
            letter, sr = lic_parts(r.get("lic"))
            if not letter:
                return "", None, None
            bg, fg = LIC_COLORS.get(letter, ("#444444", "#ffffff"))
            if self.cfg.get("sr_colors") is False:
                return f"{letter} {sr}", T.c("label"), None
            return f"{letter} {sr}", fg, bg
        if cid == "ir":
            ir = r.get("ir")
            return (f"{ir / 1000:.1f}k" if ir and ir >= 1000 else str(ir or "")), T.c("label"), None
        if cid == "ir_delta":
            dlt = r.get("ir_delta")
            if dlt is None:
                return "", None, None
            return (f"+{dlt}" if dlt > 0 else str(dlt)), ("#35C46A" if dlt > 0 else ("#FF4D4D" if dlt < 0 else
                                                                                 T.c("label"))), None
        if cid == "car":
            return r.get("car") or "", T.c("label"), None
        if cid == "interval":
            if r["pos"] == 1:
                return (_t('선두') if kind == "race" else ""), T.c("label"), None
            return sec(r.get("interval"), plus=kind != "race"), None, None
        if cid == "gap":
            if r.get("lap_delta") and kind == "race":
                return f"+{r['lap_delta']}L", T.c("label"), None
            return ("" if r["pos"] == 1 else sec(r.get("gap"), plus=True)), None, None
        if cid == "last":
            return lap_str(r.get("last")), None, None
        if cid == "best":
            return lap_str(r.get("best")), ("#B36BFF" if r.get("best_of_class") else None), None
        if cid == "tire":
            wet = r.get("wet")
            st = r.get("stint")
            t = "" if wet is None else (_t('웻') if wet else _t('드라이'))
            col = "#4FC3F7" if wet else T.c("label")
            return (f"{t} {st}" if t and st is not None else (t or (str(st) if st is not None else ""))), col, None
        if cid == "lap_delta":
            return (f"-{r['lap_delta']}" if r.get("lap_delta") else ""), T.c("label"), None
        if cid == "pit":
            if r.get("in_box"):
                return _t('박스'), "#000000", "#FFB020"
            return ("PIT", "#000000", "#c9d1db") if r.get("pit") else ("", None, None)
        if cid == "pit_lane":
            return sec(r.get("pit_lane")), T.c("label"), None
        if cid == "pit_box":
            return sec(r.get("pit_box")), T.c("label"), None
        if cid == "rel":
            return sec(r.get("rel"), plus=True), T.c("label"), None
        if cid == "gained":
            g = r.get("gained")
            if not g:
                return ("" if g is None else "0"), T.c("label"), None
            return (f"▲{g}" if g > 0 else f"▼{-g}"), ("#35C46A" if g > 0 else "#FF4D4D"), None
        if cid == "black":
            return ("■" if r.get("black") else ""), "#000000", ("#ffffff" if r.get("black") else None)
        if cid == "avg5":
            return lap_str(r.get("avg5")), T.c("label"), None
        if cid == "avg10":
            return lap_str(r.get("avg10")), T.c("label"), None
        if cid == "p2p":
            return ("" if r.get("p2p") in (None, -1) else str(r["p2p"])), T.c("label"), None
        return "", None, None

    def draw(self, oc, cols, heads, data, s, kind):
        F, T, cv = self.F, self.T, self.cv
        k = F.scale
        rh = ROW_H.get(oc.get("row_height"), 23) * k
        pad = 8 * k
        widths = []
        for c in cols:
            w, a, n = COLS[c]
            if c == "name":
                w = oc.get("name_width", 150)
            elif c == "team":
                w = oc.get("team_width", 150)
            widths.append(w * k)
        gapx = 6 * k
        # iR 예상 변화는 iRating 바로 옆에 붙임
        gaps = [2 * k if (c == "ir_delta" and n and cols[n - 1] == "ir") else gapx for n, c in enumerate(cols)]
        W = pad * 2 + sum(widths) + sum(gaps[1:])
        W = max(W, 260 * k)
        cv.delete("all")
        bg, text, label, acc = T.c("bg"), T.c("text"), T.c("label"), T.c("accent")
        y = pad
        hitems = self._header_items(oc, s, data)
        if hitems:
            x = pad
            for n_, (t, col, bold) in enumerate(hitems):
                if n_ and hitems[n_ - 1][0].startswith("iR ") and t[:1] in "+-":
                    x -= 8 * k                                   # 예상 변화는 내 iRating 바로 옆
                tid = cv.create_text(x, y + 9 * k, text=t, anchor="w", fill=col, font=F(9 if bold else 8,
                                                                                     "bold" if bold else "normal"))
                x = cv.bbox(tid)[2] + 12 * k
            W = max(W, x + pad)
            y += 22 * k
        if oc.get("column_names"):
            x = pad
            for n_, (c, w) in enumerate(zip(cols, widths)):
                if n_:
                    x += gaps[n_] - gapx
                _, a, n = COLS[c]
                ax = {"e": x + w, "c": x + w / 2, "w": x}[a]
                cv.create_text(ax, y + 7 * k, text=n, anchor={"e": "e", "c": "center", "w": "w"}[a], fill=label,
                               font=F(7))
                x += w + gapx
            y += 16 * k
        if not data or not data["classes"]:
            cv.create_text(pad, y + 12 * k, text=_t('데이터 대기 중'), anchor="w", fill=label, font=F(9))
            y += 28 * k
        else:
            now = time.time()
            stripe = 0
            for ci, cl in enumerate(data["classes"]):
                if heads and (data["multi"] or len(heads)):
                    hy = y + 3 * k
                    x = pad
                    cv.create_rectangle(pad, hy + 2 * k, pad + 4 * k, hy + 16 * k, fill=cl["color"], outline="")
                    x += 10 * k
                    for hid in heads:
                        if hid == "cls_name":
                            t, col = cl["name"], cl["color"]
                        elif hid == "cls_count":
                            t, col = _f('{0}대', cl['count']), label
                        elif hid == "cls_sof":
                            t, col = (f"SOF {cl['sof']}" if cl["sof"] else ""), label
                        elif hid == "cls_best":
                            t, col = (_f('베스트 {0}', lap_str(cl['best'])) if cl["best"] else ""), "#B36BFF"
                        else:
                            continue
                        if not t:
                            continue
                        tid = cv.create_text(x, hy + 9 * k, text=t, anchor="w", fill=col,
                                             font=F(8, "bold" if hid == "cls_name" else "normal"))
                        x = cv.bbox(tid)[2] + 10 * k
                    if "cls_fill" in heads and x < W - pad:
                        cv.create_line(x, hy + 9 * k, W - pad, hy + 9 * k, fill=cl["color"], width=max(1, int(k)))
                    y += 22 * k
                for r in cl["rows"]:
                    if r is None:
                        cv.create_text(W / 2, y + 6 * k, text="···", fill=label, font=F(8))
                        y += 12 * k
                        continue
                    top = y
                    if r["me"] and oc.get("highlight_me", True):
                        cv.create_rectangle(pad / 2, top, W - pad / 2, top + rh, fill=self._mix(bg, acc, 0.22),
                                            outline="")
                    elif oc.get("row_sep") == "stripes" and stripe % 2:
                        cv.create_rectangle(pad / 2, top, W - pad / 2, top + rh, fill=self._mix(bg, "#ffffff", 0.05),
                                            outline="")
                    stripe += 1
                    # 순위 바뀜 표시 (3초)
                    chg = None
                    if oc.get("show_changes", True) and kind == "race":
                        pv = self.prev_pos.get(r["idx"])
                        if pv and pv[0] != r["pos"]:
                            self.prev_pos[r["idx"]] = (r["pos"], now, pv[0] - r["pos"])
                        elif not pv:
                            self.prev_pos[r["idx"]] = (r["pos"], 0, 0)
                        pv = self.prev_pos[r["idx"]]
                        if now - pv[1] < 3 and pv[2]:
                            chg = pv[2]
                    x = pad
                    cy = top + rh / 2
                    for n_, (c, w) in enumerate(zip(cols, widths)):
                        if n_:
                            x += gaps[n_] - gapx
                        _, a, n = COLS[c]
                        if c == "flag":
                            img = flags.image(r.get("flag"), rh * 0.55)
                            if img is not None:
                                cv.create_image(x + w / 2, cy, image=img)
                            elif r.get("flag"):
                                cv.create_text(x + w / 2, cy, text=str(r["flag"])[:3].upper(), fill=label, font=F(7))
                            x += w + gapx
                            continue
                        if c == "tire":
                            wet = r.get("wet")
                            st = r.get("stint")
                            ix = x + 4 * k
                            if wet is not None:          # 타이어 아이콘: 드라이 = 빨간 테두리 D, 웻 = 파란 테두리 W
                                sz = rh * 0.78
                                img = flags.tire_icon(wet, sz)
                                if img is not None:
                                    cv.create_image(ix + sz / 2, cy, image=img)
                                ix += sz + 5 * k
                            if st is not None:
                                cv.create_text(ix, cy, text=str(st), anchor="w", fill=label, font=F(9))
                            x += w + gapx
                            continue
                        if c == "class_bar":
                            cv.create_rectangle(x, top + 3 * k, x + 4 * k, top + rh - 3 * k, fill=r["class_color"],
                                                outline="")
                            x += w + gapx
                            continue
                        t, col, badge = self._cell(c, r, kind)
                        if c == "pos" and chg:
                            col = "#35C46A" if chg > 0 else "#FF4D4D"
                        if not col:
                            col = acc if r["me"] else text
                        if badge and t:
                            cv.create_rectangle(x, top + 3 * k, x + w, top + rh - 3 * k, fill=badge, outline="")
                        ax = {"e": x + w, "c": x + w / 2, "w": x}[a]
                        if t:
                            size = 10 if c in ("pos", "name", "team", "interval", "gap") else 9
                            if c in ("lic", "pit", "tire"):
                                size = 8
                            font = F(size, "bold" if c in ("pos", "interval", "lic", "pit") or r["me"] else "normal")
                            t = self._fit(t, font, w)
                            cv.create_text(ax - (3 * k if badge and a == "e" else 0), cy, text=t,
                                           anchor={"e": "e", "c": "center", "w": "w"}[a], fill=col, font=font)
                        x += w + gapx
                    y += rh
                    if oc.get("row_sep", "lines") == "lines":
                        cv.create_line(pad, y, W - pad, y, fill=self._mix(bg, "#ffffff", 0.08))
                if ci < len(data["classes"]) - 1:
                    y += 4 * k
        cv.create_text(pad, y + 7 * k, text=self.credit, anchor="w", fill="#5A5A5A", font=F(6))
        y += 14 * k
        cv.configure(width=int(W), height=int(y))

    def _header_items(self, oc, s, data):
        """헤더에 보일 것: [(글자, 색, 굵게)] — 설정 패널 '헤더' 탭에서 고름."""
        T = self.T
        meta = (self.engine.view() or {}).get("meta") or {}
        kind = ovcfg.session_kind(s.get("session_type"))
        ids = [it["id"] for it in oc.get("header_items", []) if it.get("on") and it.get(kind, True)]
        out = []
        for hid in ids:
            if hid == "title":
                out.append(("STANDINGS", T.c("accent"), True))
            elif hid == "s_name":
                nm = (meta.get("session_names") or {}).get(s.get("session_num"))
                if nm:
                    out.append((str(nm), T.c("text"), False))
            elif hid == "s_type" and s.get("session_type"):
                out.append((str(s["session_type"]), T.c("good"), False))
            elif hid == "time_left":
                tr = s.get("time_remain")
                if tr is not None and 0 <= tr < 360000:
                    h, rem = divmod(int(tr), 3600)
                    m, sec_ = divmod(rem, 60)
                    out.append((f"⏱ {h}:{m:02d}:{sec_:02d}" if h else f"⏱ {m}:{sec_:02d}", T.c("text"), False))
            elif hid == "laps_left":
                lr = s.get("laps_remain")
                if lr is not None:
                    out.append((_f('남은 {0}랩', lr), T.c("text"), False))
            elif hid == "my_ir":
                me = None
                for cl in (data or {}).get("classes", []):
                    for r in cl["all"]:
                        if r["me"]:
                            me = r
                if me and me.get("ir"):
                    dl = me.get("ir_delta")
                    out.append((f"iR {me['ir']}", T.c("text"), False))
                    if dl:
                        out.append(((f"+{dl}" if dl > 0 else str(dl)), "#35C46A" if dl > 0 else "#FF4D4D", True))
            elif hid == "inc":
                n = s.get("incidents")
                if n is not None:
                    lim = meta.get("incident_limit")
                    col = T.c("text")
                    if lim and lim - n <= 4:
                        col = T.c("bad")
                    elif lim and lim - n <= 8:
                        col = T.c("accent")
                    out.append((f"{n}x" + (f" / {lim}" if lim else ""), col, False))
        return out

    @staticmethod
    def _fit(t, font, w):
        """칸 폭보다 길면 뒤를 자르고 … (줄바꿈 없이)"""
        try:
            if font.measure(t) <= w:
                return t
            while t and font.measure(t + "…") > w:
                t = t[:-1]
            return t + "…"
        except Exception:
            return t

    @staticmethod
    def _mix(a, b, t):
        try:
            a, b = a.lstrip("#"), b.lstrip("#")
            ca = [int(a[i:i + 2], 16) for i in (0, 2, 4)]
            cb = [int(b[i:i + 2], 16) for i in (0, 2, 4)]
            return "#%02x%02x%02x" % tuple(round(x + (y - x) * t) for x, y in zip(ca, cb))
        except Exception:
            return "#333333"

    def on_mode(self, st):
        self.state = st
