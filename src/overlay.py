# -*- coding: utf-8 -*-
"""연료 계산기 작은 창 (게임 위에 항상 떠 있는 반투명 창).
- 왼쪽 클릭으로 끌어서 옮기기 (위치 자동 저장)
- 오른쪽 클릭: 전략 자동 추천 / 풀푸시 / 세이브 / 음소거 / 종료
iRacing은 '테두리 없는 창 모드'로 실행해야 위에 보임."""
from i18n import _t, _f  # noqa: E402  (언어: 한국어/English)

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


FUEL_ROWS = [("fuel", _t('연료'), True), ("avg", _t('소모 평균·5랩·퀄'), True), ("strat", _t('전략'), True),
             ("target", _t('목표 / 지난'), True), ("pit", _t('피트'), True), ("stint", _t('스틴트'), True),
             ("save", _t('아낄 곳'), True), ("inc", _t('인시던트'), True)]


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

        # 대시보드 카드: 캔버스 하나에 그림 (fuel_card.py). 바깥은 투명 → 둥근 카드만 보임
        from fuel_card import KEY
        import sys as _sys
        self.keyed = False
        if _sys.platform == "win32":
            try:
                root.attributes("-transparentcolor", KEY)
                self.keyed = True
            except tk.TclError:
                pass
        root.configure(bg=KEY if self.keyed else T.c("bg"))
        frame = tk.Frame(root, highlightthickness=0, bd=0, bg=KEY if self.keyed else T.c("bg"),
                         highlightbackground=T.c("accent"))
        frame.pack()
        self.cv = tk.Canvas(frame, width=300, height=200, highlightthickness=0, bd=0,
                            bg=KEY if self.keyed else T.c("bg"))
        self.cv.pack()
        self._fuel_state = "on"
        self._card = {}
        from credits import SHORT
        self._credit = SHORT
        for w in (root, frame, self.cv):
            w.bind("<ButtonPress-1>", self._start_move)
            w.bind("<B1-Motion>", self._move)
            w.bind("<ButtonRelease-1>", self._save_pos)
            w.bind("<Button-3>", self._menu)
        self.grip = proportional_grip(root, frame, F, "fuel", T.c("bg"), T.c("label"))
        T.reg(self.grip, bg="bg", fg="label")

        self.menu = tk.Menu(root, tearoff=0)
        self.menu.add_command(label=_t('전략: 자동 추천'), command=lambda: engine.set_strategy(None))
        self.menu.add_command(label=_t('전략: 풀푸시'), command=lambda: engine.set_strategy("push"))
        self.menu.add_command(label=_t('전략: 세이브 (피트 1회 줄이기)'), command=lambda: engine.set_strategy("save"))
        self.menu.add_separator()
        self.menu.add_command(label=_t('팀 (방 만들기 · 참가)'), command=lambda: self.on_team and self.on_team())
        self.menu.add_command(label=_t('설정 패널 열기'), command=lambda: self.on_panel and self.on_panel())
        self.menu.add_command(label=_t('이동 모드 끝내기 (전체)'), command=lambda: self.modes.move_all())
        self.menu.add_command(label=_t('음성 끄기/켜기'), command=voice.toggle_mute)
        self.menu.add_command(label=_t('레이스 결과 저장 (평균 랩타임 포함)'),
                              command=lambda: __import__("threading").Thread(target=engine.save_results,
                                                                              daemon=True).start())
        self.menu.add_command(label=_t('셋업 가림막 켜기/끄기 (OBS)'),
                              command=lambda: self.on_toggle_cover and self.on_toggle_cover())
        self.menu.add_separator()
        self.menu.add_command(label=_t('설정 (AI 키 · 단축키 · 소리 · 마이크)'),
                              command=lambda: self.on_settings and self.on_settings())
        self.menu.add_command(label=_t('화면 새로고침'), command=lambda: self.on_refresh and self.on_refresh())
        self.menu.add_command(label=_t('진단 기록 열기 (느리거나 화면이 이상할 때)'),
                              command=lambda: self.on_diag and self.on_diag())
        self.menu.add_command(label=_t('업데이트 확인'), command=lambda: self.on_check_update and self.on_check_update())
        self.menu.add_command(label=_t('종료'), command=self.quit)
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
        from standings_window import StandingsWindow
        self.standings = StandingsWindow(root, engine, cfg, self.menu)
        from radio_window import RadioWindow
        self.radio = RadioWindow(root, cfg, self.menu)
        from spotter_window import SpotterWindow
        self.spotter = SpotterWindow(root, engine, cfg)

        # 창마다 꺼짐 → 켜짐(클릭 통과) → 이동 모드 (설정 패널 버튼 · 단축키로 바꿈)
        from paths import update_config
        from winmode import OverlayModes, mode_hook
        self.modes = m = OverlayModes(cfg, save_cfg=update_config)
        self.frame = frame
        m.register("fuel", _t('엔지니어 (연료)'), root, mode_hook(root, frame, self.grip, T, F, border=0, move_border=0,
                                                         on_change=self._fuel_mode),
                   desc=_t('연료 · 전략 · 피트 · 인시던트'))
        rel = self.relative
        m.register("relative", "Relative", rel.win, mode_hook(rel.win, rel.frame, rel.grip, rel.T, rel.F),
                   default="on" if cfg.get("relative_enabled", True) else "off", desc=_t('앞뒤 3대 간격 · iRating · 라이선스'))
        stw = self.standings
        m.register("standings", _t('스탠딩'), stw.win, mode_hook(stw.win, stw.frame, stw.grip, stw.T, stw.F,
                                                              on_change=stw.on_mode),
                   default="off", desc=_t('클래스별 순위표 · iRating 예상 변화'))
        rad = self.radio
        m.register("radio", _t('AI 무전'), rad.win, mode_hook(rad.win, rad.frame, rad.grip, rad.T, rad.F),
                   default="on" if cfg.get("radio_enabled", True) else "off", desc=_t('엔지니어가 한 말 자막'))
        sp = self.spotter
        m.register("spotter", _t('스포터'), sp.windows, sp.on_mode, desc=_t('옆 차 · 앞뒤 차 거리 (레이더 / 바)'))
        sp.on_style_change = lambda: m.items.get("spotter") and m.set("spotter", m.state("spotter"), save=False)
        self.apply_overlay_cfg()
        root.after(250, self.refresh)
        root.after(500, self._visibility_loop)

    def layout_rows(self, force=False):
        """설정 패널 '내용'·'헤더' 바뀌면 다음 그리기 때 반영 (카드는 매번 새로 그림)."""
        self._redraw()

    def _fuel_mode(self, st):
        self._fuel_state = st
        self._redraw()

    def _redraw(self):
        import ovcfg
        from fuel_card import draw
        oc = ovcfg.get(self.cfg, "fuel")
        s = getattr(self.engine, "state", None) or {}
        items = ovcfg.visible_items(oc, s.get("session_type")) or ["fuel"]
        d = dict(self._card)
        d.update(show_title=oc["header_title"], show_session=oc["header_session"], credit=self._credit)
        try:
            draw(self.cv, self.F, self.T, d, items, move=self._fuel_state == "move", keyed=self.keyed)
        except tk.TclError:
            pass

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
        self._card = self._card_data()
        self._redraw()

    def _card_data(self):
        """카드에 그릴 값 만들기 (fuel_card.draw가 그림)."""
        T = self.T
        e = self.engine
        v = e.view()
        s, res, a, connected = v["state"], v["result"] or {}, v["averages"] or {}, v["connected"]
        meta = v.get("meta") or {}
        d = {"title": _t('엔지니어'), "cells": {}}
        muted = _t(' · 음소거') if self.voice.muted else ""
        team = ""
        if e.team_on():
            n = len(e.team.snapshot()["members"])
            team = _f(' · 팀 {0}명', n)
        cells = d["cells"]
        for k, lab in (("avg", _t('평균 · 5랩 · 퀄리')), ("target", _t('목표 / 지난 랩')), ("pit", _t('다음 피트')),
                       ("stint", _t('스틴트')), ("save", _t('아낄 곳')), ("inc", _t('인시던트')), ("race", _t('체커까지')),
                       ("add", _t('피트에서 넣을 양'))):
            cells[k] = (lab, "—", None)
        if not connected and v["source"] != "team":
            d.update(session=_t('iRacing 대기 중') + team + muted, session_color=T.c("label"))
            return d
        if not v["source"]:
            d.update(session=_t('운전 대기') + team + muted, session_color=T.c("label"))
            return d
        if v["source"] == "team":
            d.update(session=_f('팀: {0} · {1}랩{2}', v['driver'], s.get('lap'), muted), session_color=T.c("team"))
        else:
            kind = str(s.get("session_type", "") or "").upper()
            d.update(session=_f('{0} · {1}랩{2}{3}', kind, s.get('lap'), team, muted), session_color=T.c("good"))

        laps_left = res.get("laps_on_fuel")
        fuel = s.get("fuel")
        d["fuel_txt"] = "—" if fuel is None else f"{fuel:.1f}"
        d["laps_txt"] = "—" if laps_left is None else f"{laps_left:.1f}"
        tank = meta.get("tank_l")
        if fuel is not None and tank:
            d["fuel_frac"] = fuel / tank
        live_src = bool(a.get("avg_live"))
        cells["avg"] = (_t('평균 · 5랩 · 퀄리') + (_t(' (추정)') if live_src else ""),
                        f"{f1(a.get('avg'))}  {f1(a.get('last5'))}  {f1(a.get('quali'))}", None)
        cells["inc"] = self._incidents(s, meta)

        if not res.get("ok"):
            d.update(strat_txt=res.get("reason", _t('계산 중')), strat_hot=False, strat_mode="")
            return d
        p = res["plan"]
        d.update(strat_txt=p["name"], strat_mode=_t('수동') if v["selected"] else _t('자동'),
                 strat_hot=p["saving_per_lap"] > 0)
        avg = a.get("avg")
        remain = res.get("remain_laps")
        if tank and avg and remain is not None:
            d["need_frac"] = (remain * avg) / tank
            if fuel is not None and fuel >= remain * avg:
                d["bar_color"] = T.c("good")            # 이대로 체커까지 감
        last = a.get("last_lap")
        last_used = last["fuel_used"] if last and last.get("valid") else None
        color = None
        if last_used is not None:
            color = T.c("good") if last_used <= p["target_per_lap"] + 0.03 else T.c("bad")
        cells["target"] = (_t('목표 / 지난 랩'), f"{f1(p['target_per_lap'])} / {f1(last_used)}", color)
        if p["next_pit_lap"]:
            after = p["next_pit_lap"] - (s.get("lap") or 0)
            cells["pit"] = (_t('다음 피트'), _t('이번 랩') if after <= 0 else _f('{0}랩 · {1}랩 뒤', p['next_pit_lap'], after),
                            T.c("accent") if after <= 1 else None)
            cells["add"] = (_t('피트에서 넣을 양'), f"{p['fuel_to_add']:.0f} L", None)
        else:
            cells["pit"] = (_t('다음 피트'), _t('없음 (끝까지)'), T.c("good"))
            cells["add"] = (_t('피트에서 넣을 양'), "—", None)
        cells["stint"] = (_t('스틴트 (랩)'), " / ".join(str(x) for x in p["stints"]), None)
        if res.get("final_lap"):
            left = max(0, res["final_lap"] - (s.get("lap") or 0))
            cells["race"] = (_t('체커까지'), _f('{0}랩 (체커 {1}랩)', left, res['final_lap']), None)
        w = res.get("where_to_save")
        if p["saving_per_lap"] <= 0:
            cells["save"] = (_t('아낄 곳'), _t('안 아껴도 돼요'), None)
        elif w:
            txt = " · ".join(f"{z['name']} {z['meters']}m" for z in w["zones"][:3])
            cells["save"] = (_t('아낄 곳'), txt + ("" if w["enough"] else " …"), T.c("accent"))
        else:
            cells["save"] = (_t('아낄 곳'), _t('데이터 모으는 중'), None)
        return d

    def _incidents(self, s, meta):
        n = s.get("incidents")
        team = s.get("team_incidents") if meta.get("team_racing") else None
        limit = meta.get("incident_limit")
        if n is None:
            return (_t('인시던트'), "—", None)
        count = team if team is not None else n
        txt = f"{n}x" + (_f(' · 팀 {0}x', team) if team is not None else "") + (f" / {limit}" if limit else "")
        color = None
        if limit and limit - count <= 4:
            color = self.T.c("bad")
        elif limit and limit - count <= 8:
            color = self.T.c("accent")
        return (_t('인시던트'), txt, color)

    def refresh_windows(self):
        """화면 새로고침: 연료 창 · Relative · 무전 창을 다시 그림 (위치·크기는 그대로)."""
        self.apply_theme()
        wins = [self.root]
        for name in ("relative", "standings", "radio", "spotter"):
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
                "spotter": self.spotter.win, "standings": self.standings.win}.get(oid)

    def fonts_of(self, oid):
        return {"fuel": self.F, "relative": self.relative.F, "radio": self.radio.F, "spotter": self.spotter.F,
                "standings": self.standings.F}.get(oid)

    def apply_overlay_cfg(self, oid=None):
        """설정 패널 값(투명도 · 내용 · 모양 등)을 창에 바로 적용."""
        import ovcfg
        for i in ([oid] if oid else ["fuel", "relative", "standings", "radio", "spotter"]):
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
                     "spotter": _D / "spotter_pos.json", "standings": _D / "standings_pos.json"}[oid]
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
        for w in (self.root, self.relative.win, self.radio.win, self.standings.win):
            try:
                w.attributes("-alpha", a)
            except Exception:
                pass
        self.spotter.set_alpha(a)
        self.modes.reapply()

    def apply_theme(self):
        """설정 창에서 색을 바꾸면 바로 다시 칠함."""
        self.T.repaint()
        try:
            if not self.keyed:
                self.root.configure(bg=self.T.c("bg"))
            self._redraw()
        except Exception:
            pass
        if getattr(self, "relative", None):
            self.relative.T.repaint()
        if getattr(self, "radio", None):
            self.radio.T.repaint()
        if getattr(self, "standings", None):
            self.standings.T.repaint()
        if getattr(self, "spotter", None):
            self.spotter.T.repaint()
            self.spotter._last = None

    def run(self):
        self.root.mainloop()
