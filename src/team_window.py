# -*- coding: utf-8 -*-
"""팀 창 — 방 만들기 / 방 찾기·참가 / 주소로 참가 / 팀원 목록.

연료 창 오른쪽 클릭 → "팀 (방 만들기 · 참가)" 로 열림."""
from i18n import _t, _f  # noqa: E402  (언어: 한국어/English)

import json
import threading
import tkinter as tk
import webbrowser

from paths import ensure_config
from team import local_ipv4s, vpn_name

ORANGE = "#FF7500"
BG = "#151515"
PANEL = "#1F1F1F"
FG = "#F2F2F2"
DIM = "#9A9A9A"
GOOD = "#35C46A"
BAD = "#FF4D4D"
TEAM = "#4FC3F7"
FONT = "Malgun Gothic"

RADMIN_URL = "https://www.radmin-vpn.com/"
HAMACHI_URL = "https://vpn.net/"


def save_cfg(updates):
    """config.json에서 바뀐 값만 저장 (다른 설정·키는 그대로)."""
    path = ensure_config()
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except Exception:
        return
    data.update(updates)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


class TeamWindow:
    def __init__(self, master, engine, cfg, make_node):
        """make_node(name) → TeamNode 를 돌려주는 함수 (처음 쓸 때 만듦)."""
        self.engine, self.cfg, self.make_node = engine, cfg, make_node
        self.win = None
        self.master = master
        self.events = []

    def F(self, size, w="normal"):
        return (FONT, size, w)

    # ------------------------------------------------------------------ 열기
    def toggle(self):
        if self.win and self.win.winfo_exists():
            self.win.destroy()
            self.win = None
            return
        self.open()

    def open(self):
        if self.win and self.win.winfo_exists():
            self.win.lift()
            return
        node = self.node()
        node.start()                           # 방 찾기 시작 (윈도우 방화벽 허용 창이 뜰 수 있음)
        w = tk.Toplevel(self.master)
        self.win = w
        w.title(_t('팀 — iRacing Race Engineer KR'))
        w.configure(bg=BG)
        w.attributes("-topmost", True)
        w.resizable(False, False)
        F = self.F

        top = tk.Frame(w, bg=BG, padx=14, pady=10)
        top.pack(fill="x")
        tk.Label(top, text=_t('팀 모드'), fg=ORANGE, bg=BG, font=F(14, "bold")).pack(side="left")
        tk.Label(top, text=_t('  마크 LAN 서버처럼: 같은 VPN에 들어간 팀원끼리 방을 만들고 참가'),
                 fg=DIM, bg=BG, font=F(9)).pack(side="left")

        body = tk.Frame(w, bg=BG, padx=14)
        body.pack(fill="both")
        left = tk.Frame(body, bg=BG)
        left.pack(side="left", fill="y")
        right = tk.Frame(body, bg=BG)
        right.pack(side="left", fill="both", padx=(10, 0))

        # ---- 내 정보
        box = self._box(left, _t('내 정보'))
        tk.Label(box, text=_t('팀에서 보일 이름'), fg=FG, bg=PANEL, font=F(9)).grid(row=1, column=0, sticky="w")
        self.name_var = tk.StringVar(value=node.name)
        e = tk.Entry(box, textvariable=self.name_var, width=18, font=F(10), bg="#0E0E0E", fg=FG,
                     insertbackground=FG, relief="flat")
        e.grid(row=1, column=1, sticky="w", padx=6, ipady=2)
        e.bind("<FocusOut>", lambda _e: self._save_name())
        e.bind("<Return>", lambda _e: self._save_name())
        ips = local_ipv4s()
        vpn_ips = [f"{ip} ({vpn_name(ip)})" for ip in ips if vpn_name(ip)]
        txt = "  ·  ".join(vpn_ips) if vpn_ips else _t('VPN 주소가 안 보여요. VPN 프로그램이 켜져 있는지 확인!')
        tk.Label(box, text=_f('내 VPN 주소: {0}', txt), fg=GOOD if vpn_ips else BAD, bg=PANEL, font=F(9),
                 wraplength=380, justify="left").grid(row=2, column=0, columnspan=3, sticky="w", pady=(6, 0))
        tk.Label(box, text=_f('포트 {0} (직접 입력할 때 필요)', node.port), fg=DIM, bg=PANEL, font=F(8)).grid(
            row=3, column=0, columnspan=3, sticky="w")

        # ---- 방 만들기
        box = self._box(left, _t('방 만들기 (방장)'), _t('레이스 내내 PC를 켜 둘 사람이 만드는 게 좋아요. 방장이 나가도 다음 팀원이 자동으로 이어받아요.'))
        tk.Label(box, text=_t('방 이름'), fg=FG, bg=PANEL, font=F(9)).grid(row=2, column=0, sticky="w", pady=(6, 0))
        self.room_var = tk.StringVar(value=self.cfg.get("team_room") or "TRL")
        tk.Entry(box, textvariable=self.room_var, width=18, font=F(10), bg="#0E0E0E", fg=FG,
                 insertbackground=FG, relief="flat").grid(row=2, column=1, sticky="w", padx=6, pady=(6, 0), ipady=2)
        tk.Label(box, text=_t('비밀번호'), fg=FG, bg=PANEL, font=F(9)).grid(row=3, column=0, sticky="w", pady=4)
        self.pw_var = tk.StringVar(value="")
        tk.Entry(box, textvariable=self.pw_var, width=18, font=F(10), bg="#0E0E0E", fg=FG, show="•",
                 insertbackground=FG, relief="flat").grid(row=3, column=1, sticky="w", padx=6, pady=4, ipady=2)
        tk.Label(box, text=_t('(없어도 됨)'), fg=DIM, bg=PANEL, font=F(8)).grid(row=3, column=2, sticky="w")
        self._btn(box, _t('방 만들기'), self._host, main=True).grid(row=4, column=0, columnspan=2, sticky="w", pady=(4, 0))

        # ---- 주소로 참가
        box = self._box(left, _t('주소로 참가'), _t('방 목록에 안 뜰 때 (Tailscale이거나 방송이 막힌 경우). 방장의 VPN 주소를 받아서 입력하세요.'))
        tk.Label(box, text=_t('방장 주소'), fg=FG, bg=PANEL, font=F(9)).grid(row=2, column=0, sticky="w", pady=(6, 0))
        self.ip_var = tk.StringVar(value=self.cfg.get("team_last_ip") or "")
        tk.Entry(box, textvariable=self.ip_var, width=18, font=F(10), bg="#0E0E0E", fg=FG,
                 insertbackground=FG, relief="flat").grid(row=2, column=1, sticky="w", padx=6, pady=(6, 0), ipady=2)
        tk.Label(box, text=_t('포트'), fg=FG, bg=PANEL, font=F(9)).grid(row=3, column=0, sticky="w", pady=4)
        self.port_var = tk.StringVar(value=str(self.cfg.get("team_last_port") or 8791))
        tk.Entry(box, textvariable=self.port_var, width=8, font=F(10), bg="#0E0E0E", fg=FG,
                 insertbackground=FG, relief="flat").grid(row=3, column=1, sticky="w", padx=6, pady=4, ipady=2)
        self._btn(box, _t('참가'), self._join_addr, main=True).grid(row=4, column=0, sticky="w")
        tk.Label(box, text=_t("방 이름·비밀번호는 '방 만들기' 칸에 적힌 걸 씀"), fg=DIM, bg=PANEL,
                 font=F(8)).grid(row=4, column=1, columnspan=2, sticky="w")

        # ---- 방 목록
        box = self._box(right, _t('같은 VPN에 있는 방'), _t("1초마다 자동으로 새로 고침. 골라서 '참가'를 누르세요."))
        self.rooms_list = tk.Listbox(box, width=46, height=5, bg="#0E0E0E", fg=FG, font=F(10),
                                     selectbackground=ORANGE, selectforeground="black", relief="flat",
                                     highlightthickness=0, activestyle="none")
        self.rooms_list.grid(row=2, column=0, columnspan=3, sticky="w", pady=(6, 4))
        self.rooms_list.bind("<Double-Button-1>", lambda _e: self._join_selected())
        self._btn(box, _t('참가'), self._join_selected, main=True).grid(row=3, column=0, sticky="w")
        tk.Label(box, text=_t("잠긴 방(🔒)은 '방 만들기' 칸의 비밀번호를 씀"), fg=DIM, bg=PANEL,
                 font=F(8)).grid(row=3, column=1, columnspan=2, sticky="w")
        self._rooms = []

        # ---- 지금 방
        box = self._box(right, _t('지금 방'))
        self.status_lbl = tk.Label(box, text="", fg=FG, bg=PANEL, font=F(10, "bold"), wraplength=380,
                                   justify="left")
        self.status_lbl.grid(row=1, column=0, columnspan=3, sticky="w")
        self.members_lbl = tk.Label(box, text="", fg=FG, bg=PANEL, font=F(10), justify="left", anchor="w")
        self.members_lbl.grid(row=2, column=0, columnspan=3, sticky="w", pady=(4, 6))
        self._btn(box, _t('방 나가기'), self._leave).grid(row=3, column=0, sticky="w")
        tk.Label(box, text=_t('👑 방장   🏎 운전 중   ← 나'), fg=DIM, bg=PANEL, font=F(8)).grid(
            row=3, column=1, columnspan=2, sticky="w", padx=8)
        self.events_lbl = tk.Label(box, text="", fg=DIM, bg=PANEL, font=F(9), justify="left", anchor="w",
                                   wraplength=380)
        self.events_lbl.grid(row=4, column=0, columnspan=3, sticky="w", pady=(6, 0))

        # ---- VPN 안내
        box = self._box(right, _t('VPN이 없다면'), _t('팀원 모두 같은 VPN 네트워크에 들어가야 해요 (라드민 VPN 추천: 무료, 인원 제한 없음 · 하마치는 무료 5명).'))
        row = tk.Frame(box, bg=PANEL)
        row.grid(row=2, column=0, columnspan=3, sticky="w", pady=(6, 0))
        self._btn(row, _t('라드민 VPN 받기'), lambda: webbrowser.open(RADMIN_URL)).pack(side="left")
        self._btn(row, _t('하마치 받기'), lambda: webbrowser.open(HAMACHI_URL)).pack(side="left", padx=6)

        tk.Frame(w, bg=BG, height=10).pack()
        w.protocol("WM_DELETE_WINDOW", self.toggle)
        self._tick()

    # ------------------------------------------------------------------ 동작
    def node(self):
        if self.engine.team is None:
            self.engine.team = self.make_node(self.cfg.get("team_name") or None, self._event)
        return self.engine.team

    def _event(self, text):
        print(f"[팀] {text}")
        self.events = (self.events + [text])[-3:]

    def _save_name(self):
        name = self.name_var.get().strip()[:24] or _t('드라이버')
        node = self.node()
        if name != node.name:
            node.name = name
            self.cfg["team_name"] = name
            save_cfg({"team_name": name})
            if node.role != "off":
                self._event(_t('이름은 다음에 방에 들어갈 때부터 바뀌어요.'))

    def _host(self):
        self._save_name()
        room = self.room_var.get().strip()[:24] or "TRL"
        self.cfg["team_room"] = room
        save_cfg({"team_room": room})
        self.node().host(room, self.pw_var.get())

    def _join(self, ip, port, room):
        self._save_name()
        pw = self.pw_var.get()

        def run():
            ok = self.node().join(ip, port, room=room, pw=pw)
            if ok is True:
                self.cfg.update(team_last_ip=ip, team_last_port=int(port))
                save_cfg({"team_last_ip": ip, "team_last_port": int(port)})
        threading.Thread(target=run, daemon=True).start()

    def _join_selected(self):
        sel = self.rooms_list.curselection()
        if not sel or sel[0] >= len(self._rooms):
            self._event(_t('방 목록에서 방을 먼저 골라 줘.'))
            return
        r = self._rooms[sel[0]]
        self._join(r["ip"], r["port"], r["room"])

    def _join_addr(self):
        ip = self.ip_var.get().strip()
        try:
            port = int(self.port_var.get().strip() or 8791)
        except ValueError:
            self._event(_t('포트는 숫자로 적어 줘 (기본 8791).'))
            return
        if not ip:
            self._event(_t('방장 주소를 적어 줘 (예: 26.12.34.56).'))
            return
        self._join(ip, port, None)

    def _leave(self):
        if self.engine.team:
            self.engine.team.leave()

    # ------------------------------------------------------------------ 화면
    def _tick(self):
        if not (self.win and self.win.winfo_exists()):
            return
        node = self.node()
        rooms = node.found_rooms()
        labels = [_f('{0}{1}  ·  방장 {2}  ·  {3}명  ·  {4}', '🔒 ' if r.get('locked') else '', r['room'], r.get('host_name', '?'), r.get('members', 0), r['ip']) for r in rooms]
        if labels != [self.rooms_list.get(i) for i in range(self.rooms_list.size())]:
            sel = self.rooms_list.curselection()
            self.rooms_list.delete(0, "end")
            for t in labels:
                self.rooms_list.insert("end", t)
            if sel and sel[0] < len(labels):
                self.rooms_list.selection_set(sel[0])
        if not labels:
            self.rooms_list.delete(0, "end")
            self.rooms_list.insert("end", _t('  (찾는 중... 방이 안 보이면 VPN 연결을 확인)'))
        self._rooms = rooms

        snap = node.snapshot()
        role = {"off": _t('방에 안 들어가 있음'), "joining": _t('연결 중...'), "host": _t('👑 내가 방장'),
                "member": _t('팀원으로 참가 중')}[snap["role"]]
        room = _f("  ·  방 '{0}'", snap['room']) if snap["room"] else ""
        self.status_lbl.configure(text=role + room, fg=TEAM if snap["role"] in ("host", "member") else DIM)
        info = self.engine.team_info()
        if info:
            lines = []
            for m in info["members"]:
                tag = ("👑 " if m["host"] else "    ") + m["name"] + (_t('  🏎 운전 중') if m["driving"] else "") + \
                      (_t('  ← 나') if m["me"] else "")
                lines.append(tag)
            self.members_lbl.configure(text="\n".join(lines))
        else:
            self.members_lbl.configure(text="")
        self.events_lbl.configure(text="\n".join(self.events))
        self.win.after(1000, self._tick)

    # ------------------------------------------------------------------ 모양
    def _box(self, parent, title, sub=""):
        box = tk.Frame(parent, bg=PANEL, padx=12, pady=8)
        box.pack(fill="x", pady=4)
        tk.Label(box, text=title, fg=FG, bg=PANEL, font=self.F(11, "bold")).grid(row=0, column=0, columnspan=3,
                                                                                 sticky="w")
        if sub:
            tk.Label(box, text=sub, fg=DIM, bg=PANEL, font=self.F(8), wraplength=380, justify="left").grid(
                row=1, column=0, columnspan=3, sticky="w")
        return box

    def _btn(self, parent, text, cmd, main=False):
        return tk.Button(parent, text=text, command=cmd, relief="flat", font=self.F(9, "bold" if main else "normal"),
                         bg=ORANGE if main else "#333333", fg="black" if main else FG, padx=8)
