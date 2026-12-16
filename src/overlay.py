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


def f1(v, unit="", d=2):
    return "—" if v is None else f"{v:.{d}f}{unit}"


class Overlay:
    def __init__(self, engine, voice, cfg, on_quit):
        self.engine, self.voice, self.cfg, self.on_quit = engine, voice, cfg, on_quit
        self.last_said = ""
        voice.on_say = self._said
        sc = cfg.get("overlay_scale", 1.0)
        from theme import Themed
        self.T = T = Themed(cfg)          # 색은 설정 창 '오버레이 색'에서 바꿈
        self.root = root = tk.Tk()
        root.title("iRacing Race Engineer KR")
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

        font = "Malgun Gothic"
        F = lambda size, w="normal": (font, int(size * sc), w)
        pad = int(10 * sc)
        frame = T.reg(tk.Frame(root, padx=pad, pady=int(8 * sc), highlightthickness=2),
                      bg="bg", highlightbackground="accent")
        frame.pack()

        head = T.reg(tk.Frame(frame), bg="bg")
        head.grid(row=0, column=0, columnspan=2, sticky="we")
        T.reg(tk.Label(head, text="RACE ENGINEER", font=F(10, "bold")), fg="accent", bg="bg").pack(side="left")
        self.status = T.reg(tk.Label(head, text="연결 대기", font=F(9)), fg="label", bg="bg")
        self.status.pack(side="right")

        def row(r, title):
            T.reg(tk.Label(frame, text=title, font=F(9), anchor="w"), fg="label", bg="bg").grid(
                row=r, column=0, sticky="w", padx=(0, pad))
            v = T.reg(tk.Label(frame, text="—", font=F(11, "bold"), anchor="w", justify="left"), fg="text", bg="bg")
            v.grid(row=r, column=1, sticky="w")
            return v

        self.v_fuel = row(1, "남은 연료")
        self.v_avg = row(2, "소모 (평균·5랩·퀄리)")
        self.v_avg.configure(font=F(10))
        self.v_strat = row(3, "전략")
        self.v_target = row(4, "목표 / 지난 랩")
        self.v_pit = row(5, "다음 피트")
        self.v_stint = row(6, "스틴트")
        self.v_stint.configure(font=F(10))
        self.v_save = row(7, "아낄 곳")
        self.v_save.configure(font=F(9), wraplength=int(260 * sc))
        self.v_said = T.reg(tk.Label(frame, text="", font=F(9), anchor="w", justify="left",
                                     wraplength=int(360 * sc)), fg="accent", bg="bg")
        self.v_said.grid(row=8, column=0, columnspan=2, sticky="w", pady=(int(6 * sc), 0))
        from credits import SHORT
        T.reg(tk.Label(frame, text=SHORT, fg="#5A5A5A", font=F(7), anchor="e"), bg="bg").grid(
            row=9, column=0, columnspan=2, sticky="e", pady=(int(4 * sc), 0))

        for w in [root, frame, head] + list(frame.children.values()) + list(head.children.values()):
            w.bind("<ButtonPress-1>", self._start_move)
            w.bind("<B1-Motion>", self._move)
            w.bind("<ButtonRelease-1>", self._save_pos)
            w.bind("<Button-3>", self._menu)

        self.menu = tk.Menu(root, tearoff=0)
        self.menu.add_command(label="전략: 자동 추천", command=lambda: engine.set_strategy(None))
        self.menu.add_command(label="전략: 풀푸시", command=lambda: engine.set_strategy("push"))
        self.menu.add_command(label="전략: 세이브 (피트 1회 줄이기)", command=lambda: engine.set_strategy("save"))
        self.menu.add_separator()
        self.menu.add_command(label="팀 (방 만들기 · 참가)", command=lambda: self.on_team and self.on_team())
        self.menu.add_command(label="Relative 창 보이기/숨기기", command=lambda: self.relative.toggle())
        self.menu.add_command(label="음성 끄기/켜기", command=voice.toggle_mute)
        self.menu.add_command(label="셋업 가림막 켜기/끄기 (OBS)",
                              command=lambda: self.on_toggle_cover and self.on_toggle_cover())
        self.menu.add_separator()
        self.menu.add_command(label="설정 (AI 키 · 단축키 · 소리 · 마이크)",
                              command=lambda: self.on_settings and self.on_settings())
        self.menu.add_command(label="업데이트 확인", command=lambda: self.on_check_update and self.on_check_update())
        self.menu.add_command(label="종료", command=self.quit)
        self.on_settings = None
        self.on_toggle_cover = None
        self.on_check_update = None
        self.on_team = None
        self._drag = (0, 0)
        from relative_window import RelativeWindow
        self.relative = RelativeWindow(root, engine, cfg, self.menu)
        root.after(250, self.refresh)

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

    def quit(self):
        self.root.destroy()
        self.on_quit()

    # ------------------------------------------------------------ 표시
    def refresh(self):
        try:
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
        self.v_fuel.configure(text=f"{f1(s.get('fuel'), ' L', 1)}   {f1(laps_left, ' 랩', 1)}")
        self.v_avg.configure(text=f"{f1(a.get('avg'))} · {f1(a.get('last5'))} · {f1(a.get('quali'))}")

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
            self.v_target.configure(text=f"{f1(p['target_per_lap'])} L/랩   {f1(last_used)}", fg=color)
            if p["next_pit_lap"]:
                self.v_pit.configure(text=f"{p['next_pit_lap']}랩 끝 · 주유 {p['fuel_to_add']:.0f} L", fg=self.T.c("text"))
            else:
                self.v_pit.configure(text="없음 (끝까지)", fg=self.T.c("text"))
            self.v_stint.configure(text=" / ".join(str(x) for x in p["stints"]) + f"   (체커 {res['final_lap']}랩)")
            w = res.get("where_to_save")
            if p["saving_per_lap"] <= 0:
                self.v_save.configure(text="세이브 필요 없음")
            elif w:
                txt = ", ".join(f"{z['name']} {z['meters']}m" for z in w["zones"][:4])
                more = "" if w["enough"] else " · 목표엔 부족, 데이터 더 필요"
                self.v_save.configure(text=f"{txt}  (−{w['saving_per_lap']:.2f}L, +{w['time_loss_per_lap']:.1f}초 추정){more}")
            else:
                self.v_save.configure(text="브레이킹 데이터 모으는 중")
        self.v_said.configure(text=self.last_said)

    def apply_theme(self):
        """설정 창에서 색을 바꾸면 바로 다시 칠함."""
        self.T.repaint()
        if getattr(self, "relative", None):
            self.relative.T.repaint()

    def run(self):
        self.root.mainloop()
