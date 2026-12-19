# -*- coding: utf-8 -*-
"""연료 계산기 작은 창 (게임 위에 항상 떠 있는 반투명 창).
- 왼쪽 클릭으로 끌어서 옮기기 (위치 자동 저장)
- 오른쪽 클릭: 전략 자동 추천 / 풀푸시 / 세이브 / 음소거 / 종료
iRacing은 '테두리 없는 창 모드'로 실행해야 위에 보임."""

import json
import tkinter as tk
from pathlib import Path

ORANGE = "#FF7500"
BG = "#111111"
FG = "#F2F2F2"
DIM = "#9A9A9A"
GOOD = "#35C46A"
TEAM = "#4FC3F7"          # 팀원 데이터 표시 색
BAD = "#FF4D4D"
from paths import DATA_DIR

POS_FILE = DATA_DIR / "overlay_pos.json"


FUEL_ROWS = [("fuel", "연료", True), ("avg", "소모 평균·5랩·퀄", True), ("strat", "전략", True),
             ("target", "목표 / 지난", True), ("pit", "피트", True), ("stint", "스틴트", True),
             ("save", "아낄 곳", True), ("inc", "인시던트", True)]


def f1(v, unit="", d=2):
    return "—" if v is None else f"{v:.{d}f}{unit}"


class Overlay:
    def __init__(self, engine, voice, cfg, on_quit):
        self.engine, self.voice, self.cfg, self.on_quit = engine, voice, cfg, on_quit
        self.last_said = ""
        voice.on_say = self._said
        from scaling import ScaledFonts, load_layout, proportional_grip
        layout = load_layout("fuel")
        self.F = F = ScaledFonts(layout.get("scale", cfg.get("overlay_scale", 1.0)))
        from theme import Themed
        self.T = T = Themed(cfg)          # 색은 설정 창 '오버레이 색'에서 바꿈
        self.root = root = tk.Tk()
        root.title("iRacing Race Engineer KR")
        try:
            from paths import resource
            self._icon = tk.PhotoImage(file=str(resource("assets/icon_64.png")))
            root.iconphoto(True, self._icon)          # 모든 창 기본 아이콘
        except Exception:
            pass
        root.overrideredirect(True)
        root.attributes("-topmost", True)
        root.attributes("-alpha", cfg.get("overlay_alpha", 0.88))
        T.reg(root, bg="bg")
        x, y = cfg.get("overlay_x", 60), cfg.get("overlay_y", 60)
        try:
            pos = json.loads(POS_FILE.read_text())
            x, y = pos["x"], pos["y"]
        except Exception:
            pass
        root.geometry(f"+{x}+{y}")

        # 작게: 여백 최소, 항목 이름은 짧게, 숫자만 굵게
        frame = F.pad(T.reg(tk.Frame(root, highlightthickness=2), bg="bg", highlightbackground="accent"),
                      padx=6, pady=3)
        frame.pack()
        self.head = head = T.reg(tk.Frame(frame), bg="bg")
        head.grid(row=0, column=0, columnspan=2, sticky="we")
        self.title_lbl = T.reg(tk.Label(head, text="ENGINEER", font=F(9, "bold"), padx=0, pady=0), fg="accent", bg="bg")
        self.title_lbl.pack(side="left")
        self.status = T.reg(tk.Label(head, text="연결 대기", font=F(8), padx=0, pady=0), fg="label", bg="bg")
        self.status.pack(side="right", padx=(8, 0))
        self._rows_sig = None

        self.fuel_rows = {}               # id → (이름표, 값) — 설정 패널에서 보일 줄을 고름

        def row(r, rid, title, size=10):
            t = F.pad(T.reg(tk.Label(frame, text=title, font=F(8), anchor="w", padx=0, pady=0), fg="label", bg="bg"),
                      padx=0)
            v = T.reg(tk.Label(frame, text="—", font=F(size, "bold"), anchor="w", justify="left", padx=0, pady=0),
                      fg="text", bg="bg")
            self.fuel_rows[rid] = (r, t, v)
            return v

        self.v_fuel = row(1, "fuel", "연료", 11)
        self.v_avg = row(2, "avg", "소모 평균·5랩·퀄", 9)
        self.v_strat = row(3, "strat", "전략")
        self.v_target = row(4, "target", "목표 / 지난")
        self.v_pit = row(5, "pit", "피트")
        self.v_stint = row(6, "stint", "스틴트", 9)
        self.v_save = row(7, "save", "아낄 곳", 9)
        self.v_inc = row(8, "inc", "인시던트", 9)
        self.layout_rows()
        from credits import SHORT
        T.reg(tk.Label(frame, text=SHORT, fg="#5A5A5A", font=F(6), anchor="w", padx=0, pady=0), bg="bg").grid(
            row=20, column=0, columnspan=2, sticky="w")

        for w in [root, frame, head] + list(frame.children.values()) + list(head.children.values()):
            w.bind("<ButtonPress-1>", self._start_move)
            w.bind("<B1-Motion>", self._move)
            w.bind("<ButtonRelease-1>", self._save_pos)
            w.bind("<Button-3>", self._menu)
        self.grip = proportional_grip(root, frame, F, "fuel", T.c("bg"), T.c("label"))
        T.reg(self.grip, bg="bg", fg="label")

        self.menu = tk.Menu(root, tearoff=0)
        self.menu.add_command(label="전략: 자동 추천", command=lambda: engine.set_strategy(None))
        self.menu.add_command(label="전략: 풀푸시", command=lambda: engine.set_strategy("push"))
        self.menu.add_command(label="전략: 세이브 (피트 1회 줄이기)", command=lambda: engine.set_strategy("save"))
        self.menu.add_separator()
        self.menu.add_command(label="팀 (방 만들기 · 참가)", command=lambda: self.on_team and self.on_team())
        self.menu.add_command(label="설정 패널 열기", command=lambda: self.on_panel and self.on_panel())
        self.menu.add_command(label="이동 모드 끝내기 (전체)", command=lambda: self.modes.move_all())
        self.menu.add_command(label="음성 끄기/켜기", command=voice.toggle_mute)
        self.menu.add_command(label="레이스 결과 저장 (평균 랩타임 포함)",
                              command=lambda: __import__("threading").Thread(target=engine.save_results,
                                                                              daemon=True).start())
        self.menu.add_command(label="셋업 가림막 켜기/끄기 (OBS)",
                              command=lambda: self.on_toggle_cover and self.on_toggle_cover())
        self.menu.add_separator()
        self.menu.add_command(label="설정 (AI 키 · 단축키 · 소리 · 마이크)",
                              command=lambda: self.on_settings and self.on_settings())
        self.menu.add_command(label="화면 새로고침", command=lambda: self.on_refresh and self.on_refresh())
        self.menu.add_command(label="진단 기록 열기 (느리거나 화면이 이상할 때)",
                              command=lambda: self.on_diag and self.on_diag())
        self.menu.add_command(label="업데이트 확인", command=lambda: self.on_check_update and self.on_check_update())
        self.menu.add_command(label="종료", command=self.quit)
        self.on_settings = None
        self.on_panel = None
        self.on_toggle_cover = None
        self.on_check_update = None
        self.on_team = None
        self.on_diag = None
        self.on_refresh = None
        self._drag = (0, 0)
        from relative_window import RelativeWindow
        self.relative = RelativeWindow(root, engine, cfg, self.menu)
        from radio_window import RadioWindow
        self.radio = RadioWindow(root, cfg, self.menu)
        from spotter_window import SpotterWindow
        self.spotter = SpotterWindow(root, engine, cfg)

        # 창마다 꺼짐 → 켜짐(클릭 통과) → 이동 모드 (설정 패널 버튼 · 단축키로 바꿈)
        from paths import update_config
        from winmode import OverlayModes, mode_hook
        self.modes = m = OverlayModes(cfg, save_cfg=update_config)
        self.frame = frame
        m.register("fuel", "연료 계산기", root, mode_hook(root, frame, self.grip, T, F),
                   desc="연료 · 전략 · 피트 · 인시던트")
        rel = self.relative
        m.register("relative", "Relative", rel.win, mode_hook(rel.win, rel.frame, rel.grip, rel.T, rel.F),
                   default="on" if cfg.get("relative_enabled", True) else "off", desc="앞뒤 3대 간격 · iRating · 라이선스")
        rad = self.radio
        m.register("radio", "AI 무전", rad.win, mode_hook(rad.win, rad.frame, rad.grip, rad.T, rad.F),
                   default="on" if cfg.get("radio_enabled", True) else "off", desc="엔지니어가 한 말 자막")
        sp = self.spotter
        m.register("spotter", "스포터", sp.windows, sp.on_mode, desc="옆 차 · 앞뒤 차 거리 (레이더 / 바)")
        sp.on_style_change = lambda: m.items.get("spotter") and m.set("spotter", m.state("spotter"), save=False)
        self.apply_overlay_cfg()
        root.after(250, self.refresh)
        root.after(500, self._visibility_loop)

    def layout_rows(self, force=False):
        """설정 패널 '내용'·'헤더'대로 줄 순서 · 보일 줄 · 제목을 다시 배치 (바뀐 게 없으면 그대로)."""
        import ovcfg
        oc = ovcfg.get(self.cfg, "fuel")
        s = getattr(self.engine, "state", None) or {}
        show = ovcfg.visible_items(oc, s.get("session_type")) or ["fuel"]
        sig = (tuple(show), oc["header_title"], oc["header_session"])
        if sig == self._rows_sig and not force:
            return
        self._rows_sig = sig
        for rid, (r, t, v) in self.fuel_rows.items():
            t.grid_forget()
            v.grid_forget()
        for w in self.head.winfo_children():
            w.pack_forget()
        if oc["header_title"] or oc["header_session"]:
            self.head.grid(row=0, column=0, columnspan=2, sticky="we")
            if oc["header_title"]:
                self.title_lbl.pack(side="left")
            if oc["header_session"]:
                self.status.pack(side="right", padx=(8, 0))
        else:
            self.head.grid_forget()
        for i, rid in enumerate(show, start=1):
            if rid in self.fuel_rows:
                _r, t, v = self.fuel_rows[rid]
                t.grid(row=i, column=0, sticky="w", padx=(0, 8))
                v.grid(row=i, column=1, sticky="w")

    # --------------------------------------------------------- 창 조작
    def _start_move(self, e):
        self._drag = (e.x_root - self.root.winfo_x(), e.y_root - self.root.winfo_y())

    def _move(self, e):
        self.root.geometry(f"+{e.x_root - self._drag[0]}+{e.y_root - self._drag[1]}")

    def _save_pos(self, _e):
        try:
            POS_FILE.parent.mkdir(exist_ok=True)
            POS_FILE.write_text(json.dumps({"x": self.root.winfo_x(), "y": self.root.winfo_y()}))
        except Exception:
            pass

    def _menu(self, e):
        self.menu.tk_popup(e.x_root, e.y_root)

    def _said(self, text):
        self.last_said = text
        r = getattr(self, "radio", None)
        if r:
            self.root.after(0, lambda: r.show(text))

    def quit(self):
        self.root.destroy()
        self.on_quit()

    # ------------------------------------------------------------ 표시
    def refresh(self):
        try:
            self.layout_rows()
            self._refresh()
        except Exception as e:
            print(f"[오버레이] {e}")
        self.root.after(250, self.refresh)

    def _refresh(self):
        e = self.engine
        v = e.view()
        s, res, a, connected = v["state"], v["result"] or {}, v["averages"] or {}, v["connected"]
        muted = " · 음소거" if self.voice.muted else ""
        team = ""
        if e.team_on():
            n = len(e.team.snapshot()["members"])
            team = f" · 팀 {n}명"
        if not connected and v["source"] != "team":
            self.status.configure(text="iRacing 대기 중" + team + muted, fg=self.T.c("label"))
            return
        if not v["source"]:
            self.status.configure(text="운전 대기" + team + muted, fg=self.T.c("label"))
            return
        if v["source"] == "team":
            self.status.configure(text=f"팀: {v['driver']} 주행 · {s.get('lap')}랩{muted}", fg=self.T.c("team"))
        else:
            self.status.configure(text=f"{s.get('session_type', '')} · {s.get('lap')}랩{team}{muted}", fg=self.T.c("good"))

        laps_left = res.get("laps_on_fuel")
        self.v_fuel.configure(text=f"{f1(s.get('fuel'), ' L', 1)} · {f1(laps_left, '랩', 1)}")
        live_src = str(a.get("avg_source") or "").startswith("실시간")
        self.v_avg.configure(text=f"{f1(a.get('avg'))}{' 추정' if live_src else ''} · {f1(a.get('last5'))} · {f1(a.get('quali'))}")
        self._show_incidents(s, v.get("meta") or {})

        if not res.get("ok"):
            self.v_strat.configure(text=res.get("reason", "계산 중"), fg=self.T.c("label"))
            for v in (self.v_target, self.v_pit, self.v_stint, self.v_save):
                v.configure(text="—", fg=self.T.c("text"))
        else:
            p = res["plan"]
            mode = "수동" if v["selected"] else "자동"
            self.v_strat.configure(text=f"{p['name']} [{mode}]", fg=self.T.c("accent") if p["saving_per_lap"] > 0 else self.T.c("text"))
            last = a.get("last_lap")
            last_used = last["fuel_used"] if last and last.get("valid") else None
            color = self.T.c("text")
            if last_used is not None:
                color = self.T.c("good") if last_used <= p["target_per_lap"] + 0.03 else self.T.c("bad")
            self.v_target.configure(text=f"{f1(p['target_per_lap'])} / {f1(last_used)}", fg=color)
            if p["next_pit_lap"]:
                after = p["next_pit_lap"] - (s.get("lap") or 0)
                when = "이번 랩" if after <= 0 else f"{after}랩 뒤 ({p['next_pit_lap']}랩)"
                self.v_pit.configure(text=f"{when} · {p['fuel_to_add']:.0f} L", fg=self.T.c("text"))
            else:
                self.v_pit.configure(text="없음", fg=self.T.c("text"))
            self.v_stint.configure(text=" / ".join(str(x) for x in p["stints"]) + f"  (체커 {res['final_lap']})")
            w = res.get("where_to_save")
            if p["saving_per_lap"] <= 0:
                self.v_save.configure(text="—")
            elif w:
                txt = " · ".join(f"{z['name']} {z['meters']}m" for z in w["zones"][:3])
                self.v_save.configure(text=txt + ("" if w["enough"] else " …"))
            else:
                self.v_save.configure(text="데이터 모으는 중")

    def _show_incidents(self, s, meta):
        n = s.get("incidents")
        team = s.get("team_incidents") if meta.get("team_racing") else None
        limit = meta.get("incident_limit")
        if n is None:
            self.v_inc.configure(text="—", fg=self.T.c("text"))
            return
        count = team if team is not None else n
        txt = f"{n}x" + (f" · 팀 {team}x" if team is not None else "") + (f" / {limit}" if limit else "")
        color = self.T.c("text")
        if limit and limit - count <= 4:
            color = self.T.c("bad")
        elif limit and limit - count <= 8:
            color = self.T.c("accent")
        self.v_inc.configure(text=txt, fg=color)

    def refresh_windows(self):
        """화면 새로고침: 연료 창 · Relative · 무전 창을 다시 그림 (위치·크기는 그대로)."""
        self.apply_theme()
        wins = [self.root]
        for name in ("relative", "radio", "spotter"):
            obj = getattr(self, name, None)
            if obj is not None:
                wins.append(obj.win)
        for w in wins:
            try:
                if not w.winfo_viewable():
                    continue
                x, y = w.winfo_x(), w.winfo_y()
                w.geometry(f"+{x + 1}+{y}")
                w.update_idletasks()
                w.geometry(f"+{x}+{y}")
                w.attributes("-topmost", True)
                w.lift()
            except Exception:
                pass
        if getattr(self, "modes", None):
            self.modes.reapply()

    def windows_of(self, oid):
        return {"fuel": self.root, "relative": self.relative.win, "radio": self.radio.win,
                "spotter": self.spotter.win}.get(oid)

    def fonts_of(self, oid):
        return {"fuel": self.F, "relative": self.relative.F, "radio": self.radio.F, "spotter": self.spotter.F}.get(oid)

    def apply_overlay_cfg(self, oid=None):
        """설정 패널 값(투명도 · 내용 · 모양 등)을 창에 바로 적용."""
        import ovcfg
        for i in ([oid] if oid else ["fuel", "relative", "radio", "spotter"]):
            oc = ovcfg.get(self.cfg, i)
            a = max(0.2, min(1.0, oc.get("opacity", 88) / 100))
            if i == "spotter":
                self.spotter.apply_style()
                self.spotter.set_alpha(a)
                continue
            try:
                self.windows_of(i).attributes("-alpha", a)
            except Exception:
                pass
        if oid in (None, "fuel"):
            self.layout_rows(force=True)
        if oid in (None, "relative"):
            self.relative._sig = None
        self.modes.reapply()

    def layout_info(self, oid):
        """패널 '배치' 탭에 보일 지금 위치 · 크기."""
        w = self.windows_of(oid)
        if oid == "spotter" and self.spotter.style == "bar":
            b = self.spotter.bars["left"][0]
            w = b
        try:
            return {"x": w.winfo_x(), "y": w.winfo_y(), "scale": round(self.fonts_of(oid).scale * 100)}
        except Exception:
            return {}

    def set_layout(self, oid, x=None, y=None, scale=None):
        from scaling import save_layout
        w = self.windows_of(oid)
        if x is not None and y is not None and w is not None:
            w.geometry(f"+{int(x)}+{int(y)}")
            try:
                import json as _j
                from paths import DATA_DIR as _D
                f = {"fuel": POS_FILE, "relative": _D / "relative_pos.json", "radio": _D / "radio_pos.json",
                     "spotter": _D / "spotter_pos.json"}[oid]
                f.parent.mkdir(exist_ok=True)
                f.write_text(_j.dumps({"x": int(x), "y": int(y)}))
                if oid == "spotter":
                    self.spotter._auto_place = False
            except Exception:
                pass
        if scale is not None:
            pct = max(50, min(250, int(scale)))
            if oid == "spotter":
                self.spotter.set_scale(pct)
            else:
                F = self.fonts_of(oid)
                F.set_scale(pct / 100)
                save_layout(oid, scale=round(F.scale, 3))
                if oid == "radio":
                    self.radio._apply_width()

    def _visibility_loop(self):
        """보이기 탭 조건(운전 중 · 가라지 · 관전 · iRacing 꺼짐)에 맞춰 창을 숨기거나 보임."""
        try:
            import ovcfg
            v = self.engine.view()
            for oid in self.modes.order:
                self.modes.set_condition(oid, ovcfg.should_show(ovcfg.get(self.cfg, oid), v))
        except Exception as e:
            print(f"[오버레이] 보이기 조건: {e}")
        self.root.after(500, self._visibility_loop)

    def set_alpha(self, a):
        """투명도 바로 바꾸기 (설정 패널)."""
        self.cfg["overlay_alpha"] = a
        for w in (self.root, self.relative.win, self.radio.win):
            try:
                w.attributes("-alpha", a)
            except Exception:
                pass
        self.spotter.set_alpha(a)
        self.modes.reapply()

    def apply_theme(self):
        """설정 창에서 색을 바꾸면 바로 다시 칠함."""
        self.T.repaint()
        if getattr(self, "relative", None):
            self.relative.T.repaint()
        if getattr(self, "radio", None):
            self.radio.T.repaint()
        if getattr(self, "spotter", None):
            self.spotter.T.repaint()
            self.spotter._last = None

    def run(self):
        self.root.mainloop()
