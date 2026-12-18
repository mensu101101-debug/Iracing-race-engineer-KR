# -*- coding: utf-8 -*-
"""설정 창 (탭 4개)
  AI 키   : 키 발급 사이트 열기 → 붙여넣기 → 연결 테스트
  단축키  : 질문·브리핑·풀푸시·세이브·음소거 버튼 키 (Stream Deck과 같은 키로)
  소리    : 목소리가 나올 장치, 목소리 종류, 말 속도, 볼륨, 무전 효과, 미리 듣기
  마이크  : 질문할 때 쓸 마이크, 마이크 테스트, 음성인식 정확도
저장하면 config.json에 쓰고, 프로그램이 실행 중이면 바로 적용됨 (다시 켤 필요 없음)."""

import asyncio
import json
import threading
import time
import tkinter as tk
import webbrowser
from tkinter import messagebox, ttk

from audio_devices import DEFAULT, list_devices, resolve
from credits import APP_NAME, DISCORD, IRACING_NAME, VERSION
from paths import ensure_config

ORANGE = "#FF7500"
BG = "#151515"
PANEL = "#1F1F1F"
FG = "#F2F2F2"
DIM = "#9A9A9A"
GOOD = "#35C46A"
BAD = "#FF4D4D"
FONT = "Malgun Gothic"

PROVIDERS = [
    {"key": "groq_api_key", "name": "Groq (기본 · 무료 · 가장 빠름)",
     "url": "https://console.groq.com/keys",
     "how": "가입(카드 필요 없음) → API Keys → Create API Key → 복사",
     "base": "https://api.groq.com/openai/v1"},
    {"key": "gemini_api_key", "name": "Gemini (예비 · 무료)",
     "url": "https://aistudio.google.com/apikey",
     "how": "구글 계정 로그인 → Get API key → Create API key → 복사",
     "base": "https://generativelanguage.googleapis.com/v1beta/openai/"},
]

HOTKEYS = [
    ("ask", "AI에게 질문", "누르면 삑 → 말하기 → 멈추면 자동으로 끝"),
    ("briefing", "상황 브리핑", "연료, 전략, 다음 피트, 앞뒤 간격"),
    ("strategy_push", "전략: 풀푸시", ""),
    ("strategy_save", "전략: 세이브", "피트 1회 줄이기"),
    ("mute", "음성 끄기/켜기", ""),
    ("cover_toggle", "셋업 가림막", "OBS 가림막 직접 켜기/끄기"),
    ("refresh", "화면 새로고침", "창이 비어 보이거나 깨져 보일 때 모든 창 다시 그리기"),
    ("panel", "설정 패널 열기", "오버레이 켜기 · 이동 모드 · 구성"),
    ("overlay_move", "이동 모드 켜기/끄기", "켜진 오버레이 전부 옮기기 ↔ 클릭 통과"),
]
FKEYS = [f"f{i}" for i in range(13, 25)]
DEFAULT_VOICES = ["ko-KR-InJoonNeural", "ko-KR-HyunsuMultilingualNeural", "ko-KR-SunHiNeural"]
SAMPLE = "이번 랩 박스, 박스. 연료 사십오 리터 넣을 거야. 앞차랑 일 점 이 초."


# 더 좋은 답변 (유료 · 선택): 크레딧이 있는 사람만
PREMIUM = [
    {"id": "claude", "name": "Claude", "key": "anthropic_api_key", "url": "https://console.anthropic.com/settings/keys",
     "models": [("claude-haiku-5-5", "Haiku 5.5 (빠름 · 저렴, 추천)"), ("claude-sonnet-5-5", "Sonnet 5.5 (더 똑똑 · 조금 느림)")],
     "model_key": "claude_model"},
    {"id": "openai", "name": "ChatGPT", "key": "openai_api_key", "url": "https://platform.openai.com/api-keys",
     "models": [("gpt-6-luna", "GPT-6 Luna (빠름 · 저렴, 추천)"), ("gpt-6.1-terra", "GPT-6.1 Terra (빠름 · 더 자연스러움)"),
                ("gpt-6.1-sol", "GPT-6.1 Sol (가장 똑똑 · 느림 · 비쌈)")],
     "model_key": "openai_models"},
]


def has_any_key(cfg):
    return any(cfg.get(p["key"]) for p in PROVIDERS) or any(cfg.get(p["key"]) for p in PREMIUM)


def test_premium(pid, key):
    if pid == "claude":
        import anthropic
        c = anthropic.Anthropic(api_key=key, timeout=8, max_retries=0)
        return len(list(c.models.list(limit=5).data)) > 0
    return test_key("https://api.openai.com/v1", key)


def test_key(base, key):
    """키로 모델 목록을 한 번 불러봐서 키가 맞는지 확인."""
    from openai import OpenAI
    client = OpenAI(api_key=key, base_url=base, timeout=8, max_retries=0)
    return len(list(client.models.list().data)) > 0


def _pct(text, default):
    """'+10%' → 10"""
    try:
        return int(str(text).replace("%", "").replace("+", ""))
    except Exception:
        return default


class ScrollTab:
    """탭 하나: 내용이 창보다 길면 오른쪽 스크롤바 + 마우스 휠로 스크롤.

    Canvas에 위젯을 넣는 방식은 Windows(특히 큰 화면)에서 일부만 그려지고 빈칸으로 보이는 문제가 있어서,
    평범한 Frame 안에 내용 Frame을 place로 놓고 위아래로 움직이는 방식으로 바꿈 (보통 위젯처럼 그려짐)."""

    STEP = 40                                  # 마우스 휠 한 칸에 움직이는 픽셀

    def __init__(self, parent):
        self.bar = ttk.Scrollbar(parent, orient="vertical", command=self._yview, style="TRL.Vertical.TScrollbar")
        self.bar.pack(side="right", fill="y")
        # 이름은 예전처럼 canvas (창 크기 맞추는 코드에서 씀) — 실제로는 잘라서 보여 주는 틀
        self.canvas = self.view = tk.Frame(parent, bg=BG, width=400, height=300, bd=0, highlightthickness=0)
        self.view.pack(side="left", fill="both", expand=True)
        self.inner = tk.Frame(self.view, bg=BG, padx=6, pady=8)
        self.inner.place(x=0, y=0, relwidth=1.0)     # 높이는 내용이 원하는 만큼 (자동)
        self.off = 0
        self.fits = True
        self.inner.bind("<Configure>", lambda e: self._update())
        self.view.bind("<Configure>", lambda e: self._update())

    def _sizes(self):
        return max(1, self.view.winfo_height()), max(1, self.inner.winfo_reqheight())

    def _update(self):
        try:
            vh, ih = self._sizes()
            max_off = max(0, ih - vh)
            self.off = int(min(max(0, self.off), max_off))
            self.fits = max_off == 0
            self.inner.place_configure(y=-self.off)
            self.bar.set(self.off / ih, min(1.0, (self.off + vh) / ih))
        except tk.TclError:
            pass

    def _yview(self, *args):
        vh, ih = self._sizes()
        if args and args[0] == "moveto":
            self.off = float(args[1]) * ih
        elif args and args[0] == "scroll":
            n = int(args[1])
            self.off += n * (self.STEP if args[2] == "units" else int(vh * 0.9))
        self._update()

    def scroll(self, notches):
        if not self.fits:
            self._yview("scroll", notches, "units")

    def redraw(self, top=True):
        """다시 그리기 (새로고침). top=True면 맨 위로."""
        try:
            if top:
                self.off = 0
            self._update()
            self.view.update_idletasks()
            for w in (self.view, self.inner):
                w.event_generate("<Expose>")
        except tk.TclError:
            pass


class SetupWizard:
    instances = []                           # 열려 있는 설정 창 (새로고침 단축키용)

    @classmethod
    def refresh_all(cls):
        for w in list(cls.instances):
            try:
                w.refresh()
            except Exception:
                pass

    def __init__(self, master=None, first_run=False, tab=None, voice=None, on_saved=None, on_cover_test=None,
                 wheel=None, classes_fn=None):
        self.path = ensure_config()
        self.cfg = json.loads(self.path.read_text(encoding="utf-8-sig"))
        self._orig = json.loads(json.dumps(self.cfg))      # 열었을 때 값 (저장할 때 바뀐 것만 덮어쓰려고)
        self.voice, self.on_saved, self.first_run = voice, on_saved, first_run
        self.on_cover_test = on_cover_test
        # 휠 입력: 실행 중인 프로그램이 주는 함수(get_wheel) 또는 이미 켜진 WheelInput. 없으면 설정 창에서 따로 켬
        self.wheel_fn = wheel if callable(wheel) and not hasattr(wheel, "devices") else None
        self.wheel = None if self.wheel_fn else wheel
        import time as _t
        self._t_open = _t.perf_counter()
        self.classes_fn = classes_fn       # 지금 세션의 클래스 목록 [(이름, iRacing 색)]
        self.saved = False
        self.root = tk.Toplevel(master) if master else tk.Tk()
        r = self.root
        r.withdraw()                         # 다 만들고 크기 맞춘 다음에 보여 줌 (윈도우 그리기 문제 방지)
        r.title(f"{APP_NAME} 설정")
        r.configure(bg=BG)
        r.resizable(True, True)              # 화면이 작거나 배율이 크면 크기를 바꿀 수 있게
        self.F = lambda size, w="normal": (FONT, size, w)
        self._style()

        tk.Label(r, text=f"{APP_NAME}  v{VERSION}  설정", fg=ORANGE, bg=BG, font=self.F(14, "bold")).pack(
            anchor="w", padx=20, pady=(14, 0))
        tk.Label(r, text=f"제작: 서민수 (TRL Racing) · Discord {DISCORD} · iRacing {IRACING_NAME}",
                 fg=DIM, bg=BG, font=self.F(9)).pack(anchor="w", padx=20)

        # 저장·닫기 버튼은 창 맨 아래에 먼저 붙임 → 창이 작아도 절대 안 잘림
        btns = tk.Frame(r, bg=BG)
        btns.pack(side="bottom", fill="x", padx=20, pady=(0, 14))
        tk.Button(btns, text="⟳ 화면 새로고침 (F5)", command=self.refresh, bg="#333333", fg=FG, relief="flat",
                  font=self.F(9), padx=8, pady=3).pack(side="left")
        tk.Label(btns, text="  저장하면 실행 중인 프로그램에도 바로 적용돼요.", fg=DIM, bg=BG,
                 font=self.F(9)).pack(side="left")
        tk.Button(btns, text="저장", command=self.save, bg=ORANGE, fg="black", relief="flat",
                  font=self.F(11, "bold"), padx=18, pady=4).pack(side="right")
        tk.Button(btns, text="나중에 하기" if first_run else "닫기", command=self.close, bg="#333333", fg=FG,
                  relief="flat", font=self.F(10), padx=12, pady=4).pack(side="right", padx=8)

        self.nb = ttk.Notebook(r, style="TRL.TNotebook")
        self.nb.pack(fill="both", expand=True, padx=16, pady=10)
        self.tabs = {}
        self.scrolls = []
        self._tab_ms = {}
        for key, title, build in (("ai", "  AI 키  ", self._tab_ai), ("hotkey", "  단축키  ", self._tab_hotkeys),
                                  ("sound", "  소리  ", self._tab_sound), ("auto", "  자동 음성  ", self._tab_auto),
                                  ("mic", "  마이크  ", self._tab_mic), ("words", "  단어집  ", self._tab_words),
                                  ("colors", "  오버레이 색  ", self._tab_colors),
                                  ("cover", "  셋업 가림막  ", self._tab_cover)):
            outer = tk.Frame(self.nb, bg=BG)
            self.nb.add(outer, text=title)
            self.tabs[key] = outer
            sc = ScrollTab(outer)                # 탭 내용이 창보다 길면 스크롤
            self.scrolls.append(sc)
            t_tab = _t.perf_counter()
            build(sc.inner)
            self._tab_ms[key] = (_t.perf_counter() - t_tab) * 1000
        if tab in self.tabs:
            self.nb.select(self.tabs[tab])
        r.protocol("WM_DELETE_WINDOW", self.close)
        self._fit_to_screen()
        r.deiconify()
        # 처음에만 맨 앞으로 띄우고, 그다음엔 보통 창처럼 (항상 위 창끼리 겹치면 그리기가 깨지는 경우가 있음)
        r.attributes("-topmost", True)
        r.lift()
        r.focus_force()
        r.after(800, lambda: self._safe(lambda: r.attributes("-topmost", False)))
        try:
            import diag
            diag.log(f"설정 창 열기 {(_t.perf_counter() - self._t_open) * 1000:.0f}ms · 창 {r.winfo_width()}x{r.winfo_height()}"
                     f" · 화면 {r.winfo_screenwidth()}x{r.winfo_screenheight()} · 탭별 "
                     + ", ".join(f"{k} {v:.0f}" for k, v in self._tab_ms.items()))
        except Exception:
            pass
        r.bind("<MouseWheel>", self._on_wheel)                                  # Windows
        r.bind("<Button-4>", lambda e: self._on_wheel(None, 1))                  # 리눅스
        r.bind("<Button-5>", lambda e: self._on_wheel(None, -1))
        r.bind("<F5>", lambda e: self.refresh())
        r.bind("<Control-r>", lambda e: self.refresh())
        SetupWizard.instances.append(self)
        self.nb.bind("<<NotebookTabChanged>>", lambda e: self._redraw_soon())
        self._redraw_soon()

    def _on_wheel(self, e, direction=None):
        try:
            if e is not None and e.widget.winfo_class() in ("TCombobox", "Scale", "Listbox", "Text"):
                return                                   # 목록·슬라이더 위에서는 그 위젯이 휠을 씀
        except Exception:
            pass
        d = direction if direction is not None else (1 if e.delta > 0 else -1)
        try:
            cur = self.nb.index(self.nb.select())
            self.scrolls[cur].scroll(-d * 3)
        except (tk.TclError, IndexError):
            pass

    @staticmethod
    def _safe(fn):
        try:
            fn()
        except tk.TclError:
            pass

    def refresh(self):
        """화면 새로고침: 모든 탭을 다시 그리고, 창 크기를 1픽셀 바꿨다 되돌려 윈도우가 통째로 다시 그리게 함."""
        r = self.root
        try:
            for sc in self.scrolls:
                sc.redraw()
            r.update_idletasks()
            w, h, x, y = r.winfo_width(), r.winfo_height(), r.winfo_x(), r.winfo_y()
            r.geometry(f"{w + 1}x{h + 1}+{x}+{y}")
            r.update_idletasks()
            r.geometry(f"{w}x{h}+{x}+{y}")
            self._redraw_soon()
        except tk.TclError:
            pass

    def _redraw_soon(self):
        """보이는 탭을 조금 뒤에 한 번 더 그림 (윈도우에서 빈 칸으로 보이는 것 방지)."""
        def go():
            try:
                cur = self.nb.index(self.nb.select())
            except tk.TclError:
                return
            if 0 <= cur < len(self.scrolls):
                self.scrolls[cur].redraw(top=False)
        for ms in (30, 200, 600):
            self.root.after(ms, go)

    def _fit_to_screen(self):
        """창 크기를 화면 안에 맞춤 (Windows 배율 125%·150%여도 작업 표시줄 위로)."""
        r = self.root
        r.update_idletasks()
        need_w = max(sc.inner.winfo_reqwidth() for sc in self.scrolls) + 24
        need_h = max(sc.inner.winfo_reqheight() for sc in self.scrolls)
        extra_h = r.winfo_reqheight() - max(sc.canvas.winfo_reqheight() for sc in self.scrolls)
        sw, sh = r.winfo_screenwidth(), r.winfo_screenheight()
        avail_h = sh - 90 - extra_h                      # 작업 표시줄 + 창 제목줄 여유
        h = max(200, min(need_h, avail_h))
        for sc in self.scrolls:
            sc.canvas.configure(width=need_w, height=h)
        r.update_idletasks()
        w = min(r.winfo_reqwidth(), sw - 40)
        total_h = min(r.winfo_reqheight(), sh - 70)
        x = max(0, (sw - w) // 2)
        y = max(0, min((sh - total_h) // 2 - 20, 40))
        r.geometry(f"{w}x{total_h}+{x}+{y}")
        r.minsize(min(w, 600), min(total_h, 420))

    # ---------------------------------------------------------------- 공통
    def _style(self):
        st = ttk.Style(self.root)
        try:
            st.theme_use("clam")
        except Exception:
            pass
        st.configure("TRL.TNotebook", background=BG, borderwidth=0)
        st.configure("TRL.Vertical.TScrollbar", background="#3A3A3A", troughcolor=BG, bordercolor=BG,
                     arrowcolor=FG, lightcolor="#3A3A3A", darkcolor="#3A3A3A")
        st.configure("TRL.TNotebook.Tab", background="#2A2A2A", foreground=FG, padding=(10, 5),
                     font=(FONT, 10, "bold"))
        st.map("TRL.TNotebook.Tab", background=[("selected", ORANGE)], foreground=[("selected", "black")])
        st.configure("TRL.TCombobox", fieldbackground="#0E0E0E", background="#333333", foreground=FG,
                     arrowcolor=FG)
        st.map("TRL.TCombobox",
               fieldbackground=[("readonly", "#0E0E0E"), ("!disabled", "#0E0E0E")],
               foreground=[("readonly", FG), ("!disabled", FG)],
               selectbackground=[("readonly", "#0E0E0E"), ("!disabled", "#333333")],
               selectforeground=[("readonly", FG), ("!disabled", FG)])
        self.root.option_add("*TCombobox*Listbox.background", "#1F1F1F")
        self.root.option_add("*TCombobox*Listbox.foreground", FG)
        self.root.option_add("*TCombobox*Listbox.selectBackground", ORANGE)
        self.root.option_add("*TCombobox*Listbox.selectForeground", "black")
        st.configure("TRL.Horizontal.TProgressbar", troughcolor="#0E0E0E", background=GOOD)

    def _box(self, parent, title, sub="", wrap=520):
        box = tk.Frame(parent, bg=PANEL, padx=14, pady=10)
        box.pack(fill="x", pady=5)
        tk.Label(box, text=title, fg=FG, bg=PANEL, font=self.F(11, "bold")).grid(row=0, column=0, sticky="w")
        if sub:
            tk.Label(box, text=sub, fg=DIM, bg=PANEL, font=self.F(9), wraplength=wrap, justify="left").grid(
                row=1, column=0, columnspan=4, sticky="w")
        return box

    def _btn(self, parent, text, cmd, main=False):
        return tk.Button(parent, text=text, command=cmd, relief="flat", font=self.F(9, "bold" if main else "normal"),
                         bg=ORANGE if main else "#333333", fg="black" if main else FG, padx=8)

    def _combo(self, parent, values, value, width=44):
        var = tk.StringVar(value=value)
        cb = ttk.Combobox(parent, textvariable=var, values=values, width=width, style="TRL.TCombobox",
                          state="readonly", font=(FONT, 10))
        return cb, var

    # ---------------------------------------------------------------- AI 키
    def _tab_ai(self, f):
        intro = ("AI 레이스 엔지니어에게 질문하려면 무료 AI 키가 필요해요. 둘 중 하나만 넣어도 되고, "
                 "둘 다 넣으면 하나가 막혔을 때 다른 AI가 대신 대답해요.\n"
                 "키 없이도 연료 창 · Relative · 음성 알림은 그대로 쓸 수 있어요.")
        tk.Label(f, text=intro, fg=FG, bg=BG, font=self.F(10), justify="left", wraplength=560).pack(
            anchor="w", pady=(0, 4))
        self.entries, self.status = {}, {}
        for p in PROVIDERS:
            box = self._box(f, p["name"], p["how"])
            self._btn(box, "키 발급 사이트 열기", lambda u=p["url"]: webbrowser.open(u), main=True).grid(
                row=0, column=3, sticky="e", padx=(10, 0))
            e = tk.Entry(box, width=62, show="•", font=("Consolas", 10), bg="#0E0E0E", fg=FG,
                         insertbackground=FG, relief="flat")
            e.insert(0, self.cfg.get(p["key"], ""))
            e.grid(row=2, column=0, columnspan=4, sticky="we", pady=(6, 2), ipady=4)
            m = tk.Menu(e, tearoff=0)
            m.add_command(label="붙여넣기", command=lambda e=e: e.event_generate("<<Paste>>"))
            m.add_command(label="모두 지우기", command=lambda e=e: e.delete(0, "end"))
            e.bind("<Button-3>", lambda ev, m=m: m.tk_popup(ev.x_root, ev.y_root))
            self.entries[p["key"]] = e
            row = tk.Frame(box, bg=PANEL)
            row.grid(row=3, column=0, columnspan=4, sticky="we")
            self._btn(row, "보이기", lambda e=e: e.config(show="" if e.cget("show") else "•")).pack(side="left")
            self._btn(row, "연결 테스트", lambda p=p: self._test_key(p)).pack(side="left", padx=6)
            st = tk.Label(row, text="", fg=DIM, bg=PANEL, font=self.F(9))
            st.pack(side="left", padx=6)
            self.status[p["key"]] = st
        self._premium_box(f)
        tk.Label(f, text="붙여넣기: 칸 클릭 → Ctrl+V. 키는 비밀번호처럼 다른 사람에게 보여주지 마세요.",
                 fg=DIM, bg=BG, font=self.F(9)).pack(anchor="w", pady=(4, 0))

    def _premium_box(self, f):
        """더 좋은 답변 (유료 · 선택): 기본은 무료 Groq. 크레딧이 있으면 Claude / ChatGPT를 먼저 씀."""
        box = self._box(f, "더 좋은 답변 (유료 · 선택)",
                        "크레딧이 있으면 Claude나 ChatGPT를 먼저 써요. 크레딧이 떨어지거나 오류가 나면 자동으로 무료 AI로 "
                        "넘어가요. 라디오 체크·간격·연료 같은 빠른 대답은 어느 쪽이든 AI 없이 바로 대답해요.")
        self.ai_mode = tk.StringVar(value=self.cfg.get("ai_mode", "free"))
        row = tk.Frame(box, bg=PANEL)
        row.grid(row=2, column=0, columnspan=4, sticky="w", pady=(6, 2))
        for val, text in (("free", "기본 (무료 · Groq)"), ("claude", "Claude 먼저"), ("openai", "ChatGPT 먼저")):
            tk.Radiobutton(row, text=text, value=val, variable=self.ai_mode, bg=PANEL, fg=FG, selectcolor="#0E0E0E",
                           activebackground=PANEL, activeforeground=FG, highlightthickness=0,
                           font=self.F(10, "bold")).pack(side="left", padx=(0, 14))
        self.prem_model = {}
        for i, p in enumerate(PREMIUM):
            r = 3 + i
            tk.Label(box, text=p["name"], fg=FG, bg=PANEL, font=self.F(9, "bold"), width=8, anchor="w").grid(
                row=r, column=0, sticky="w", pady=2)
            e = tk.Entry(box, width=26, show="•", font=("Consolas", 9), bg="#0E0E0E", fg=FG, insertbackground=FG,
                         relief="flat")
            e.insert(0, self.cfg.get(p["key"], ""))
            e.grid(row=r, column=1, sticky="w", padx=4, ipady=2)
            m = tk.Menu(e, tearoff=0)
            m.add_command(label="붙여넣기", command=lambda e=e: e.event_generate("<<Paste>>"))
            m.add_command(label="모두 지우기", command=lambda e=e: e.delete(0, "end"))
            e.bind("<Button-3>", lambda ev, m=m: m.tk_popup(ev.x_root, ev.y_root))
            self.entries[p["key"]] = e
            cur = self.cfg.get(p["model_key"])
            cur = cur[0] if isinstance(cur, list) and cur else cur
            labels = [t for _m, t in p["models"]]
            cur_label = next((t for mid, t in p["models"] if mid == cur), labels[0])
            cb, var = self._combo(box, labels, cur_label, width=30)
            cb.grid(row=r, column=2, sticky="w", padx=4)
            self.prem_model[p["id"]] = (var, p)
            btns = tk.Frame(box, bg=PANEL)
            btns.grid(row=r, column=3, sticky="w")
            self._btn(btns, "키 발급", lambda u=p["url"]: webbrowser.open(u)).pack(side="left")
            self._btn(btns, "테스트", lambda p=p: self._test_premium(p)).pack(side="left", padx=4)
        self.prem_status = tk.Label(box, text="", fg=DIM, bg=PANEL, font=self.F(9))
        self.prem_status.grid(row=5, column=0, columnspan=4, sticky="w", pady=(2, 0))

    def _test_premium(self, p):
        key = self.entries[p["key"]].get().strip()
        if not key:
            self.prem_status.config(text=f"{p['name']} 키를 먼저 넣어주세요", fg=BAD)
            return
        self.prem_status.config(text=f"{p['name']} 확인 중...", fg=DIM)

        def run():
            try:
                ok = test_premium(p["id"], key)
                msg, color = (f"{p['name']} 연결 성공 ✓", GOOD) if ok else (f"{p['name']}: 모델이 없음", BAD)
            except Exception as e:
                low = str(e).lower()
                if any(k in low for k in ("401", "403", "invalid", "api key", "authentication")):
                    msg = f"{p['name']} 키가 틀렸어요"
                elif "credit" in low or "quota" in low or "billing" in low or "insufficient" in low:
                    msg = f"{p['name']} 크레딧이 없어요"
                elif any(k in low for k in ("connect", "timeout", "timed out")):
                    msg = "인터넷 연결을 확인해 주세요"
                else:
                    msg = f"{p['name']} 오류: {str(e)[:50]}"
                color = BAD
            self.root.after(0, lambda: self.prem_status.config(text=msg, fg=color))
        threading.Thread(target=run, daemon=True).start()

    def _premium_settings(self):
        if not hasattr(self, "ai_mode"):
            return {}
        out = {"ai_mode": self.ai_mode.get()}
        for pid, (var, p) in self.prem_model.items():
            mid = next((m for m, t in p["models"] if t == var.get()), p["models"][0][0])
            if p["model_key"] == "openai_models":
                rest = [m for m, _t in p["models"] if m != mid and m != "gpt-6.1-sol"]
                out["openai_models"] = [mid] + rest            # 고른 모델 → 안 되면 다른 모델
            else:
                out["claude_model"] = mid
        if out["ai_mode"] != "free":
            need = next(p for p in PREMIUM if p["id"] == out["ai_mode"])
            if not self.entries[need["key"]].get().strip():
                out["ai_mode"] = "free"                          # 키가 없으면 무료로
        return out

    def _test_key(self, p):
        key = self.entries[p["key"]].get().strip()
        st = self.status[p["key"]]
        if not key:
            st.config(text="키를 먼저 넣어주세요", fg=BAD)
            return
        st.config(text="확인 중...", fg=DIM)

        def run():
            try:
                msg, color = ("연결 성공 ✓", GOOD) if test_key(p["base"], key) else ("모델이 없음", BAD)
            except Exception as e:
                low = str(e).lower()
                if any(k in low for k in ("401", "403", "invalid", "api key")):
                    msg = "키가 틀렸어요. 다시 복사해 주세요"
                elif any(k in low for k in ("connect", "timeout", "timed out")):
                    msg = "인터넷 연결을 확인해 주세요"
                else:
                    msg = f"오류: {str(e)[:60]}"
                color = BAD
            self.root.after(0, lambda: st.config(text=msg, fg=color))
        threading.Thread(target=run, daemon=True).start()

    # ---------------------------------------------------------------- 단축키
    def _tab_hotkeys(self, f):
        tk.Label(f, text="Stream Deck에서도 같은 키를 지정해야 해요 (Stream Deck 앱 → 시스템 → 단축키 → ▼ 에서 선택).\n"
                         "F13~F24는 일반 키보드에 없어서 게임·다른 프로그램과 겹치지 않아요.",
                 fg=FG, bg=BG, font=self.F(10), justify="left").pack(anchor="w", pady=(0, 6))
        hk = self.cfg.get("hotkeys", {})
        self.hk_vars = {}
        self.wheel_binds = {k: v for k, v in (self.cfg.get("wheel_buttons") or {}).items() if v}
        self.wheel_lbls = {}
        box = tk.Frame(f, bg=PANEL, padx=14, pady=10)
        box.pack(fill="x")
        tk.Label(box, text="키보드 / Stream Deck", fg=DIM, bg=PANEL, font=self.F(8)).grid(row=0, column=1, sticky="w",
                                                                                     padx=6)
        tk.Label(box, text="휠 · 버튼박스 버튼", fg=DIM, bg=PANEL, font=self.F(8)).grid(row=0, column=3, sticky="w",
                                                                                padx=6)
        for i, (key, title, sub) in enumerate(HOTKEYS):
            r = i * 2 + 1
            tk.Label(box, text=title, fg=FG, bg=PANEL, font=self.F(10, "bold"), width=12, anchor="w").grid(
                row=r, column=0, sticky="w", pady=(6, 0))
            cur = hk.get(key, {"cover_toggle": "f18", "refresh": "f19", "panel": "f20", "overlay_move": "f21"}.get(key, ""))
            values = FKEYS + ([cur] if cur and cur not in FKEYS else [])
            cb, var = self._combo(box, values, cur, width=10)
            cb.configure(state="normal")          # 직접 입력도 가능 (예: ctrl+alt+1)
            cb.grid(row=r, column=1, padx=6, pady=(6, 0), sticky="w")
            self.hk_vars[key] = var
            self._btn(box, "키 눌러서", lambda v=var: self._capture(v)).grid(row=r, column=2, padx=2, pady=(6, 0))
            lbl = tk.Label(box, text="", fg=FG, bg="#0E0E0E", font=self.F(9), width=24, anchor="w", padx=4)
            lbl.grid(row=r, column=3, padx=(10, 4), pady=(6, 0), sticky="w")
            self.wheel_lbls[key] = lbl
            self._btn(box, "휠 버튼 지정", lambda k=key: self._wheel_capture(k)).grid(row=r, column=4, padx=2,
                                                                                    pady=(6, 0))
            self._btn(box, "지우기", lambda k=key: self._wheel_clear(k)).grid(row=r, column=5, padx=2, pady=(6, 0))
            tk.Label(box, text=sub, fg=DIM, bg=PANEL, font=self.F(8)).grid(row=r + 1, column=0, columnspan=6,
                                                                           sticky="w")
        self._wheel_refresh()
        self.hk_status = tk.Label(f, text="", fg=DIM, bg=BG, font=self.F(9))
        self.hk_status.pack(anchor="w", pady=(6, 0))
        tk.Label(f, text="휠 버튼: '휠 버튼 지정'을 누르고 7초 안에 휠·버튼박스의 버튼이나 십자키를 누르세요.\n"
                         "iRacing에서 이미 쓰는 버튼을 고르면 두 동작이 같이 일어나요. 안 쓰는 버튼을 고르세요.",
                 fg=DIM, bg=BG, font=self.F(9), justify="left").pack(anchor="w", pady=(4, 0))
        self.wheel_dev_lbl = tk.Label(f, text="", fg=DIM, bg=BG, font=self.F(9), justify="left")
        self.wheel_dev_lbl.pack(anchor="w", pady=(2, 0))
        self.root.after(800, self._wheel_devices)

    # ------------------------------------------------ 휠 버튼
    def _get_wheel(self):
        """휠 입력을 돌려줌. 아직 켜지는 중이면 None (화면이 멈추지 않게 기다리지 않음)."""
        if self.wheel is None:
            try:
                if self.wheel_fn:
                    self.wheel = self.wheel_fn()
                else:
                    from wheel import WheelInput
                    self.wheel = WheelInput(self.cfg, {}, wait=False)   # 설정만 열었을 때: 지정용으로만 켬
            except Exception as e:
                self.hk_status.config(text=f"휠 버튼 기능을 켤 수 없어요: {e}", fg=BAD)
                return None
            if self.wheel is None:
                return None
        if not getattr(self.wheel, "ready", True):
            if hasattr(self, "wheel_dev_lbl"):
                self.wheel_dev_lbl.config(text="휠·컨트롤러 찾는 중...", fg=DIM)
            return None
        if not self.wheel.ok:
            self.hk_status.config(text=f"휠 버튼 기능을 켤 수 없어요: {self.wheel.error}", fg=BAD)
            return None
        return self.wheel

    def _wheel_devices(self):
        w = self._get_wheel()
        if not hasattr(self, "wheel_dev_lbl"):
            return
        if not w:
            if self.wheel is not None and not getattr(self.wheel, "ready", True):
                self._safe(lambda: self.root.after(500, self._wheel_devices))     # 켜지는 중 → 잠시 뒤 다시
            return
        if w.devices:
            txt = "연결된 컨트롤러: " + ", ".join(f"{d['name']} (버튼 {d['buttons']}개)" for d in w.devices)
            self.wheel_dev_lbl.config(text=txt, fg=GOOD)
        else:
            self.wheel_dev_lbl.config(text="연결된 휠·컨트롤러가 없어요. 꽂고 나서 잠깐 기다리면 자동으로 잡혀요.", fg=DIM)
        try:
            self.root.after(3000, self._wheel_devices)
        except Exception:
            pass

    def _wheel_refresh(self):
        from wheel import describe
        for key, lbl in self.wheel_lbls.items():
            b = self.wheel_binds.get(key)
            lbl.config(text=describe(b) if b else "없음", fg=FG if b else DIM)

    def _wheel_capture(self, key):
        w = self._get_wheel()
        if not w:
            if self.wheel is not None and not getattr(self.wheel, "ready", True):
                self.hk_status.config(text="휠·컨트롤러를 찾는 중이에요. 1~2초 뒤에 다시 눌러 주세요.", fg=ORANGE)
            return
        title = dict((k, t) for k, t, _s in HOTKEYS)[key]
        self.hk_status.config(text=f"'{title}'에 쓸 휠 버튼이나 십자키를 누르세요... (7초)", fg=ORANGE)
        self.wheel_lbls[key].config(text="버튼을 누르세요...", fg=ORANGE)

        def done(binding):
            def ui():
                from wheel import describe, same
                if binding is None:
                    self.hk_status.config(text="버튼 입력이 없었어요. 다시 해보세요.", fg=BAD)
                else:
                    # 같은 버튼이 다른 기능에 있으면 거기서 빼고 여기에 지정
                    moved = [k for k, b in self.wheel_binds.items() if k != key and same(b, binding)]
                    for k in moved:
                        del self.wheel_binds[k]
                    self.wheel_binds[key] = binding
                    msg = f"'{title}' = {describe(binding)}"
                    if moved:
                        msg += "  (다른 기능에 있던 같은 버튼은 지웠어요)"
                    self.hk_status.config(text=msg, fg=GOOD)
                self._wheel_refresh()
            self.root.after(0, ui)
        w.capture(done, timeout=7)

    def _wheel_clear(self, key):
        self.wheel_binds.pop(key, None)
        self._wheel_refresh()

    def _capture(self, var):
        """버튼을 누른 뒤 Stream Deck 버튼이나 키보드 키를 누르면 그 키로 지정."""
        try:
            import keyboard
        except Exception:
            self.hk_status.config(text="keyboard 부품이 없어서 직접 누르기를 못 써요. 목록에서 골라주세요.", fg=BAD)
            return
        self.hk_status.config(text="지정할 키(또는 Stream Deck 버튼)를 누르세요... (5초)", fg=ORANGE)

        def run():
            result = {}

            def grab():
                try:
                    result["k"] = keyboard.read_hotkey(suppress=False)
                except Exception as e:
                    result["e"] = e
            t = threading.Thread(target=grab, daemon=True)
            t.start()
            t.join(5)
            k = result.get("k")
            if k:
                self.root.after(0, lambda: (var.set(k), self.hk_status.config(text=f"'{k}'(으)로 지정했어요", fg=GOOD)))
            else:
                self.root.after(0, lambda: self.hk_status.config(text="키 입력이 없었어요. 다시 해보세요.", fg=BAD))
        threading.Thread(target=run, daemon=True).start()

    # ---------------------------------------------------------------- 소리
    def _tab_sound(self, f):
        c = self.cfg
        box = self._box(f, "목소리가 나올 장치", "헤드셋으로 듣고 싶으면 헤드셋을 고르세요. 방송(OBS)에 안 섞이게 따로 뺄 때도 여기서.")
        self.out_cb, self.out_var = self._combo(box, list_devices("output"),
                                                c.get("audio_output_device") or DEFAULT)
        self.out_cb.grid(row=2, column=0, columnspan=3, sticky="w", pady=(6, 0))
        self._btn(box, "새로고침", lambda: self.out_cb.configure(values=list_devices("output"))).grid(
            row=2, column=3, padx=6, pady=(6, 0))

        self._engine_box(f)

        box = self._box(f, "Edge 목소리 · 공통 설정", "말 속도·볼륨·무전 효과는 모든 엔진에 적용돼요.")
        self.voice_cb, self.voice_var = self._combo(box, DEFAULT_VOICES, c.get("edge_voice", DEFAULT_VOICES[0]))
        self.voice_cb.grid(row=2, column=0, columnspan=3, sticky="w", pady=(6, 0))
        threading.Thread(target=self._load_voices, daemon=True).start()

        tk.Label(box, text="말 속도", fg=FG, bg=PANEL, font=self.F(10)).grid(row=3, column=0, sticky="w", pady=(10, 0))
        self.rate = tk.Scale(box, from_=-30, to=50, orient="horizontal", length=330, resolution=5,
                             bg=PANEL, fg=FG, troughcolor="#0E0E0E", highlightthickness=0, font=self.F(9))
        self.rate.set(_pct(c.get("edge_rate", "+10%"), 10))
        self.rate.grid(row=3, column=1, columnspan=2, sticky="w")
        tk.Label(box, text="% (0 = 보통)", fg=DIM, bg=PANEL, font=self.F(9)).grid(row=3, column=3, sticky="w")

        tk.Label(box, text="볼륨", fg=FG, bg=PANEL, font=self.F(10)).grid(row=4, column=0, sticky="w")
        self.gain = tk.Scale(box, from_=20, to=200, orient="horizontal", length=330, resolution=10,
                             bg=PANEL, fg=FG, troughcolor="#0E0E0E", highlightthickness=0, font=self.F(9))
        self.gain.set(int(float(c.get("output_gain", 1.0)) * 100))
        self.gain.grid(row=4, column=1, columnspan=2, sticky="w")
        tk.Label(box, text="% (100 = 그대로)", fg=DIM, bg=PANEL, font=self.F(9)).grid(row=4, column=3, sticky="w")

        self.radio_var = tk.BooleanVar(value=bool(c.get("radio_effect", False)))
        self.compact_var = tk.BooleanVar(value=bool(c.get("tts_compact", True)))
        for r, (var, text) in enumerate(((self.radio_var, "무전 효과 (팀 무전처럼 지직거리는 소리)"),
                                         (self.compact_var, "문장 사이 쉬는 시간 줄이기"))):
            tk.Checkbutton(box, text=text, variable=var, bg=PANEL, fg=FG, selectcolor="#0E0E0E",
                           activebackground=PANEL, activeforeground=FG, highlightthickness=0,
                           font=self.F(10)).grid(row=5 + r, column=0, columnspan=4, sticky="w")
        self._btn(box, "▶ 미리 듣기", self._preview, main=True).grid(row=7, column=0, sticky="w", pady=(8, 0))
        self.sound_status = tk.Label(box, text="", fg=DIM, bg=PANEL, font=self.F(9))
        self.sound_status.grid(row=7, column=1, columnspan=3, sticky="w", pady=(8, 0))

    # ------------------------------------------------ 목소리 엔진
    def _engine_box(self, f):
        from tts_engines import (ENGINES, GEMINI_VOICES, ELEVEN_DEFAULT_VOICE, TYPECAST_DEFAULT_VOICE)
        c = self.cfg
        box = self._box(f, "목소리 엔진", "더 자연스러운 목소리를 고를 수 있어요. 고른 엔진이 안 되면(한도 초과·인터넷 오류) "
                                       "자동으로 Edge 목소리로 말해요. 아래 ▶ 미리 듣기로 들어 보고 고르세요.")
        self.engine_map = {t: k for k, t in ENGINES}
        cur = next((t for k, t in ENGINES if k == c.get("voice_engine", "edge")), ENGINES[0][1])
        self.engine_cb, self.engine_var = self._combo(box, [t for _k, t in ENGINES], cur, width=48)
        self.engine_cb.grid(row=2, column=0, columnspan=5, sticky="w", pady=(6, 6))

        def label(r, text):
            tk.Label(box, text=text, fg=FG, bg=PANEL, font=self.F(9, "bold"), width=10, anchor="w").grid(
                row=r, column=0, sticky="w", pady=2)

        # Gemini: AI 키 탭의 Gemini 키를 그대로 씀
        label(3, "Gemini")
        self.gem_voice_map = {t: k for k, t in GEMINI_VOICES}
        cur = next((t for k, t in GEMINI_VOICES if k == c.get("gemini_voice", "Charon")), GEMINI_VOICES[0][1])
        self.gem_cb, self.gem_var = self._combo(box, [t for _k, t in GEMINI_VOICES], cur, width=34)
        self.gem_cb.grid(row=3, column=1, columnspan=2, sticky="w", padx=4)
        tk.Label(box, text="키는 AI 키 탭의 Gemini 키를 씀", fg=DIM, bg=PANEL, font=self.F(8)).grid(
            row=3, column=3, columnspan=2, sticky="w")

        self.tts_voice = {}
        for r, (eid, name, key, url, cur_id, default_id) in enumerate((
                ("elevenlabs", "ElevenLabs", "elevenlabs_api_key", "https://elevenlabs.io/app/settings/api-keys",
                 c.get("elevenlabs_voice_id"), ELEVEN_DEFAULT_VOICE),
                ("typecast", "타입캐스트", "typecast_api_key", "https://typecast.ai/developers/api",
                 c.get("typecast_voice_id"), TYPECAST_DEFAULT_VOICE)), start=4):
            label(r, name)
            e = tk.Entry(box, width=20, show="•", font=("Consolas", 9), bg="#0E0E0E", fg=FG, insertbackground=FG,
                         relief="flat")
            e.insert(0, c.get(key, ""))
            e.grid(row=r, column=1, sticky="w", padx=4, ipady=2)
            m = tk.Menu(e, tearoff=0)
            m.add_command(label="붙여넣기", command=lambda e=e: e.event_generate("<<Paste>>"))
            m.add_command(label="모두 지우기", command=lambda e=e: e.delete(0, "end"))
            e.bind("<Button-3>", lambda ev, m=m: m.tk_popup(ev.x_root, ev.y_root))
            self.entries[key] = e
            vid = cur_id or default_id
            first = f"기본 목소리 ({vid[:10]}…)" if vid == default_id else f"지금 목소리 ({vid[:10]}…)"
            cb, var = self._combo(box, [first], first, width=26)
            cb.grid(row=r, column=2, sticky="w", padx=4)
            self.tts_voice[eid] = {"cb": cb, "var": var, "map": {first: vid}, "entry": e}
            btns = tk.Frame(box, bg=PANEL)
            btns.grid(row=r, column=3, columnspan=2, sticky="w")
            self._btn(btns, "키 발급", lambda u=url: webbrowser.open(u)).pack(side="left")
            self._btn(btns, "목소리 목록", lambda eid=eid: self._load_tts_voices(eid)).pack(side="left", padx=4)
        self.engine_status = tk.Label(box, text="", fg=DIM, bg=PANEL, font=self.F(9))
        self.engine_status.grid(row=6, column=0, columnspan=5, sticky="w", pady=(4, 0))

    def _load_tts_voices(self, eid):
        from tts_engines import list_eleven_voices, list_typecast_voices
        d = self.tts_voice[eid]
        key = d["entry"].get().strip()
        name = "ElevenLabs" if eid == "elevenlabs" else "타입캐스트"
        if not key:
            self.engine_status.config(text=f"{name} 키를 먼저 넣어주세요", fg=BAD)
            return
        self.engine_status.config(text=f"{name} 목소리 목록 불러오는 중...", fg=DIM)

        def run():
            try:
                voices = (list_eleven_voices if eid == "elevenlabs" else list_typecast_voices)(key)
                def ui():
                    if not voices:
                        self.engine_status.config(text=f"{name}: 목소리가 없어요", fg=BAD)
                        return
                    cur_id = d["map"].get(d["var"].get())
                    d["map"] = {label: vid for vid, label in voices}
                    d["cb"].configure(values=list(d["map"]))
                    keep = next((lb for lb, vid in d["map"].items() if vid == cur_id), list(d["map"])[0])
                    d["var"].set(keep)
                    self.engine_status.config(text=f"{name} 목소리 {len(voices)}개. 고르고 ▶ 미리 듣기", fg=GOOD)
                self.root.after(0, ui)
            except Exception as e:
                low = str(e).lower()
                msg = (f"{name} 키가 틀렸어요" if any(k in low for k in ("401", "403", "invalid", "unauthorized"))
                       else f"{name} 오류: {str(e)[:70]}")
                self.root.after(0, lambda: self.engine_status.config(text=msg, fg=BAD))
        threading.Thread(target=run, daemon=True).start()

    def _engine_settings(self):
        if not hasattr(self, "engine_var"):
            return {}
        out = {"voice_engine": self.engine_map.get(self.engine_var.get(), "edge"),
               "gemini_voice": self.gem_voice_map.get(self.gem_var.get(), "Charon")}
        for eid, d in self.tts_voice.items():
            out[f"{eid}_voice_id"] = d["map"].get(d["var"].get())
            out[f"{eid}_api_key"] = d["entry"].get().strip()
        if "gemini_api_key" in self.entries:                 # 미리 듣기용: 아직 저장 안 한 키도 씀
            out["gemini_api_key"] = self.entries["gemini_api_key"].get().strip()
        return out

    def _load_voices(self):
        try:
            import edge_tts
            vs = asyncio.run(edge_tts.list_voices())
            names = [v["ShortName"] for v in vs if v["Locale"].startswith("ko-")]
            if names:
                self.root.after(0, lambda: self.voice_cb.configure(values=names))
        except Exception:
            pass

    def _sound_settings(self):
        rate = int(self.rate.get())
        return {
            "audio_output_device": self.out_var.get(),
            "edge_voice": self.voice_var.get(),
            "edge_rate": f"{'+' if rate >= 0 else ''}{rate}%",
            "output_gain": round(self.gain.get() / 100, 2),
            "radio_effect": bool(self.radio_var.get()),
            "tts_compact": bool(self.compact_var.get()),
            **self._engine_settings(),
        }

    def _preview(self):
        if self.voice is None:                    # 설정 창만 따로 연 경우
            from voice import Voice
            self.voice = Voice(dict(self.cfg), enabled=True)
        self.voice.preview(SAMPLE, self._sound_settings())
        eng = self._engine_settings().get("voice_engine", "edge")
        wait = "Gemini는 2~4초" if eng == "gemini" else "1~2초"
        self.sound_status.config(text=f"재생 중... ({wait} 걸릴 수 있어요. 안 되면 Edge 목소리로 나와요)", fg=DIM)

    # ---------------------------------------------------------------- 마이크
    def _tab_mic(self, f):
        c = self.cfg
        box = self._box(f, "질문할 때 쓸 마이크", "헤드셋 마이크를 쓰면 게임 소리가 덜 섞여서 더 잘 알아들어요.")
        self.in_cb, self.in_var = self._combo(box, list_devices("input"), c.get("audio_input_device") or DEFAULT)
        self.in_cb.grid(row=2, column=0, columnspan=3, sticky="w", pady=(6, 0))
        self._btn(box, "새로고침", lambda: self.in_cb.configure(values=list_devices("input"))).grid(
            row=2, column=3, padx=6, pady=(6, 0))

        box = self._box(f, "마이크 테스트", "버튼을 누르고 3초 동안 평소처럼 말해 보세요. 말할 때 초록 막대가 움직이면 잘 들리는 거예요.")
        self.level = ttk.Progressbar(box, length=420, maximum=100, style="TRL.Horizontal.TProgressbar")
        self.level.grid(row=2, column=0, columnspan=3, sticky="w", pady=(8, 0))
        self._btn(box, "테스트 (3초)", self._mic_test, main=True).grid(row=2, column=3, padx=6, pady=(8, 0))
        self.mic_status = tk.Label(box, text="", fg=DIM, bg=PANEL, font=self.F(9))
        self.mic_status.grid(row=3, column=0, columnspan=4, sticky="w")

        STT = [("auto", "자동 (추천): Groq 키가 있으면 Groq, 없으면 내 PC"), ("groq", "Groq만 (빠르고 정확, 인터넷 필요)"),
               ("local", "내 PC만 (인터넷 없이, 느리고 덜 정확)")]
        self.stt_map = {t: k for k, t in STT}
        box = self._box(f, "음성인식 방식", "Groq 음성인식은 큰 모델이라 웅얼거려도 잘 알아듣고 0.5초 안팎이에요. "
                                         "AI 키 탭의 Groq 키를 같이 써요 (무료).")
        cur = next((t for k, t in STT if k == c.get("stt_engine", "auto")), STT[0][1])
        self.stt_cb, self.stt_var = self._combo(box, [t for _k, t in STT], cur, width=44)
        self.stt_cb.grid(row=2, column=0, sticky="w", pady=(6, 0))
        tk.Label(box, text="말이 끝나고 자동으로 녹음을 멈출 때까지 기다리는 시간", fg=DIM, bg=PANEL, font=self.F(9)).grid(
            row=3, column=0, sticky="w", pady=(8, 0))
        self.silence_scale = tk.Scale(box, from_=0.4, to=2.0, resolution=0.1, orient="horizontal", length=300,
                                      bg=PANEL, fg=FG, troughcolor="#0E0E0E", highlightthickness=0, font=self.F(8))
        self.silence_scale.set(float(c.get("mic_silence_seconds", 0.8)))
        self.silence_scale.grid(row=4, column=0, sticky="w")
        tk.Label(box, text="짧을수록 대답이 빨라요. 말하다 중간에 끊기면 늘리세요 (초)", fg=DIM, bg=PANEL,
                 font=self.F(8)).grid(row=5, column=0, sticky="w")

        box = self._box(f, "내 PC 음성인식 정확도", "Groq를 못 쓸 때 쓰는 내 PC 음성인식. medium은 더 정확하지만 1~2초 늦고, "
                                                 "처음 한 번 약 1.5GB를 더 받아요.")
        self.whisper_cb, self.whisper_var = self._combo(box, ["small (기본, 빠름)", "medium (정확, 느림)"],
                                                        "medium (정확, 느림)" if c.get("whisper_model") == "medium"
                                                        else "small (기본, 빠름)", width=24)
        self.whisper_cb.grid(row=2, column=0, sticky="w", pady=(6, 0))

    def _mic_test(self):
        self.mic_status.config(text="듣는 중... 말해 보세요", fg=ORANGE)

        def run():
            try:
                import numpy as np
                import sounddevice as sd
                dev = resolve(self.in_var.get(), "input")
                peak = 0.0
                with sd.InputStream(samplerate=16000, channels=1, dtype="float32", device=dev) as st:
                    t0 = time.time()
                    while time.time() - t0 < 3:
                        data, _ = st.read(1600)
                        lv = float(np.sqrt(np.mean(data ** 2)))
                        peak = max(peak, lv)
                        self.root.after(0, lambda v=min(lv * 1000, 100): self.level.configure(value=v))
                ok = peak > 0.02
                msg = "잘 들려요 ✓" if ok else "소리가 거의 안 들려요. 다른 마이크를 고르거나 Windows 마이크 볼륨을 올려보세요."
                self.root.after(0, lambda: (self.mic_status.config(text=msg, fg=GOOD if ok else BAD),
                                            self.level.configure(value=0)))
            except Exception as e:
                self.root.after(0, lambda: self.mic_status.config(text=f"마이크를 열 수 없어요: {str(e)[:80]}", fg=BAD))
        threading.Thread(target=run, daemon=True).start()

    # ---------------------------------------------------------------- 단어집
    def _tab_words(self, f):
        from glossary import BUILTIN_TERMS, recent_transcripts
        c = self.cfg
        top = tk.Frame(f, bg=BG)
        top.pack(fill="x")
        left = tk.Frame(top, bg=BG)
        left.pack(side="left", fill="y")
        right = tk.Frame(top, bg=BG)
        right.pack(side="left", fill="both", expand=True, padx=(8, 0))

        def textbox(parent, value, h=7, w=28):
            t = tk.Text(parent, height=h, width=w, bg="#0E0E0E", fg=FG, insertbackground=FG, relief="flat",
                        font=self.F(10), wrap="none")
            t.insert("1.0", value)
            return t

        box = self._box(left, "내 단어", "음성인식이 미리 알고 듣게 할 말. 한 줄에 하나. "
                                       "팀원 이름·별명, 코너 이름, 자주 쓰는 말 등.", wrap=300)
        self.words_txt = textbox(box, "\n".join(c.get("glossary_terms") or []))
        self.words_txt.grid(row=2, column=0, sticky="w", pady=(6, 0))

        box = self._box(left, "고쳐 듣기", "자주 틀리게 들리는 말을 바로잡음. 한 줄에 하나, "
                                         "'잘못 들린 말 = 맞는 말' 형식. 예) 카루 셀 = 카루셀", wrap=300)
        fixes = c.get("glossary_fixes") or {}
        self.fix_txt = textbox(box, "\n".join(f"{k} = {v}" for k, v in fixes.items()))
        self.fix_txt.grid(row=2, column=0, sticky="w", pady=(6, 0))
        self.fuzzy_var = tk.BooleanVar(value=bool(c.get("glossary_fuzzy", True)))
        tk.Checkbutton(box, text="비슷하게 들린 말도 단어집 말로 맞추기 (추천)", variable=self.fuzzy_var, bg=PANEL, fg=FG,
                       selectcolor="#0E0E0E", activebackground=PANEL, activeforeground=FG, highlightthickness=0,
                       font=self.F(9)).grid(row=3, column=0, sticky="w", pady=(4, 0))

        box = self._box(right, "최근에 알아들은 말", "음성인식이 실제로 알아들은 문장이에요. 틀린 게 있으면 고르고 "
                                                   "'고쳐 듣기에 추가' → = 뒤에 맞는 말.", wrap=360)
        self.heard = tk.Listbox(box, width=40, height=12, bg="#0E0E0E", fg=FG, font=self.F(9), relief="flat",
                                highlightthickness=0, selectbackground=ORANGE, selectforeground="black",
                                activestyle="none")
        self.heard.grid(row=2, column=0, columnspan=2, sticky="w", pady=(6, 4))
        self._heard_rows = recent_transcripts(40)
        for r in self._heard_rows:
            self.heard.insert("end", f"{r['time']}  {r['text']}")
        if not self._heard_rows:
            self.heard.insert("end", "  (아직 없어요. F13으로 질문하면 여기에 쌓여요)")
        self._btn(box, "고쳐 듣기에 추가", self._heard_to_fix, main=True).grid(row=3, column=0, sticky="w")

        box = self._box(right, "기본 단어집", f"레이스 용어 {len(BUILTIN_TERMS)}개가 이미 들어 있어요 "
                                            "(라디오 체크, 박스 박스, 언더컷, 백마커, 세이프티카, 블루 플래그 등).", wrap=360)
        prev = ", ".join(BUILTIN_TERMS[:24]) + " ..."
        tk.Label(box, text=prev, fg=DIM, bg=PANEL, font=self.F(8), wraplength=360, justify="left").grid(
            row=2, column=0, sticky="w", pady=(4, 0))

        row = tk.Frame(f, bg=BG)
        row.pack(fill="x", pady=(6, 0))
        tk.Label(row, text="시험해 보기", fg=FG, bg=BG, font=self.F(9, "bold")).pack(side="left")
        self.try_entry = tk.Entry(row, width=30, font=self.F(10), bg="#0E0E0E", fg=FG, insertbackground=FG,
                                  relief="flat")
        self.try_entry.insert(0, "세이프티 가 나왔어?")
        self.try_entry.pack(side="left", padx=6, ipady=2)
        self._btn(row, "고쳐 보기", self._word_try).pack(side="left")
        self.try_out = tk.Label(row, text="", fg=GOOD, bg=BG, font=self.F(10, "bold"))
        self.try_out.pack(side="left", padx=8)

    def _heard_to_fix(self):
        sel = self.heard.curselection()
        if not sel or sel[0] >= len(self._heard_rows):
            return
        text = self._heard_rows[sel[0]]["text"].split("  →  ")[0]
        self.fix_txt.insert("end", ("\n" if self.fix_txt.get("1.0", "end").strip() else "") + f"{text} = ")
        self.fix_txt.focus_set()
        self.fix_txt.mark_set("insert", "end-1c")

    def _word_settings(self):
        if not hasattr(self, "words_txt"):
            return {}
        terms = [l.strip() for l in self.words_txt.get("1.0", "end").splitlines() if l.strip()]
        fixes = {}
        for l in self.fix_txt.get("1.0", "end").splitlines():
            if "=" in l:
                a, b = l.split("=", 1)
                if a.strip() and b.strip():
                    fixes[a.strip()] = b.strip()
        return {"glossary_terms": terms, "glossary_fixes": fixes, "glossary_fuzzy": bool(self.fuzzy_var.get())}

    def _word_try(self):
        from glossary import Glossary
        g = Glossary(dict(self.cfg, **self._word_settings()))
        src = self.try_entry.get()
        out = g.correct(src)
        self.try_out.configure(text=("→ " + out) if out != src else "그대로 (고칠 것 없음)")

    # ---------------------------------------------------------------- 오버레이 색
    SAMPLE_CLASSES = [("GT3", "0xffda59"), ("GTP", "0x33ceff"), ("GT4", "0x53ff1a")]

    def _tab_colors(self, f):
        from theme import COLOR_ROLES, DEFAULT_COLORS, color, iracing_color
        self.col = {k: color(self.cfg, k) for k in DEFAULT_COLORS}
        self.cls_col = dict(self.cfg.get("class_colors") or {})
        try:
            session = list(self.classes_fn() or []) if self.classes_fn else []
        except Exception:
            session = []
        self.session_classes = session
        known = {n: c for n, c in self.SAMPLE_CLASSES}
        known.update({n: c for n, c in session if n})
        for n in self.cls_col:
            known.setdefault(n, "0x555555")
        self.known_classes = known

        main = tk.Frame(f, bg=BG)
        main.pack(fill="both")
        left = tk.Frame(main, bg=BG)
        left.pack(side="left", fill="y")
        right = tk.Frame(main, bg=BG)
        right.pack(side="left", fill="both", padx=(8, 0))

        box = self._box(left, "창 색", "칸을 누르면 색을 고를 수 있어요.")
        self.col_btns = {}
        for i, (key, title, desc) in enumerate(COLOR_ROLES):
            r = 2 + i
            tk.Label(box, text=title, fg=FG, bg=PANEL, font=self.F(9, "bold"), width=10, anchor="w").grid(
                row=r, column=0, sticky="w", pady=1)
            b = tk.Button(box, text="", width=4, relief="flat", command=lambda k=key: self._pick_color(k))
            b.grid(row=r, column=1, padx=4, pady=1)
            self.col_btns[key] = b
            tk.Label(box, text=desc, fg=DIM, bg=PANEL, font=self.F(8), anchor="w").grid(row=r, column=2, sticky="w")

        box = self._box(left, "클래스 색 (멀티 클래스)", "안 바꾼 클래스는 iRacing이 정한 색을 써요. "
                                                     "세션에 들어가 있으면 지금 클래스가 목록에 떠요.")
        self.cls_frame = tk.Frame(box, bg=PANEL)
        self.cls_frame.grid(row=2, column=0, columnspan=4, sticky="w", pady=(4, 0))
        row = tk.Frame(box, bg=PANEL)
        row.grid(row=3, column=0, columnspan=4, sticky="w", pady=(6, 0))
        tk.Label(row, text="클래스 추가", fg=FG, bg=PANEL, font=self.F(9)).pack(side="left")
        self.cls_new = tk.Entry(row, width=10, font=self.F(10), bg="#0E0E0E", fg=FG, insertbackground=FG,
                                relief="flat")
        self.cls_new.pack(side="left", padx=6, ipady=2)
        self._btn(row, "추가", self._add_class).pack(side="left")
        tk.Label(row, text="(iRacing 클래스 짧은 이름, 예: LMP2)", fg=DIM, bg=PANEL, font=self.F(8)).pack(
            side="left", padx=6)
        self.other_text = tk.BooleanVar(value=bool(self.cfg.get("other_class_text", True)))
        tk.Checkbutton(box, text="같은 랩인 다른 클래스 차 이름을 클래스 색으로 (끄면 왼쪽 막대만)",
                       variable=self.other_text, bg=PANEL, fg=FG, selectcolor="#0E0E0E", activebackground=PANEL,
                       activeforeground=FG, highlightthickness=0, font=self.F(9),
                       command=self._color_preview).grid(row=4, column=0, columnspan=4, sticky="w", pady=(6, 0))

        box = self._box(right, "미리보기 (Relative)", "")
        self.pv_rel = tk.Canvas(box, width=330, height=200, highlightthickness=0, bg=PANEL)
        self.pv_rel.grid(row=2, column=0, pady=(4, 0))
        tk.Label(box, text="글자 색 순서: 피트 → 랩 앞섬(빨강) → 백마커(파랑)\n→ 다른 클래스(클래스 색) → 같은 클래스",
                 fg=DIM, bg=PANEL, font=self.F(8), justify="left").grid(row=3, column=0, sticky="w", pady=(4, 0))
        self._btn(right, "색 전부 기본값으로", self._reset_colors).pack(anchor="w", pady=6)
        self._paint_color_btns()
        self._build_class_rows()
        self._color_preview()

    def _paint_color_btns(self):
        for k, b in self.col_btns.items():
            b.configure(bg=self.col[k], activebackground=self.col[k])

    def _pick_color(self, key):
        from tkinter import colorchooser
        c = colorchooser.askcolor(color=self.col[key], parent=self.root, title="색 고르기")[1]
        if c:
            self.col[key] = c
            self._paint_color_btns()
            self._color_preview()

    def _build_class_rows(self):
        from theme import iracing_color
        for w in self.cls_frame.winfo_children():
            w.destroy()
        session_names = [n for n, _c in self.session_classes]
        for r, (name, irc) in enumerate(sorted(self.known_classes.items(),
                                               key=lambda x: (x[0] not in session_names, x[0]))):
            cur = self.cls_col.get(name) or iracing_color(irc)
            tk.Label(self.cls_frame, text=name, fg=FG, bg=PANEL, font=self.F(9, "bold"), width=8, anchor="w").grid(
                row=r, column=0, sticky="w")
            tk.Button(self.cls_frame, text="", width=4, relief="flat", bg=cur, activebackground=cur,
                      command=lambda n=name: self._pick_class(n)).grid(row=r, column=1, padx=4, pady=1)
            state = "내가 정한 색" if name in self.cls_col else "iRacing 기본"
            if name in session_names:
                state += " · 지금 세션"
            tk.Label(self.cls_frame, text=state, fg=DIM, bg=PANEL, font=self.F(8), width=18, anchor="w").grid(
                row=r, column=2, sticky="w")
            if name in self.cls_col:
                self._btn(self.cls_frame, "iRacing 기본", lambda n=name: self._reset_class(n)).grid(row=r, column=3)

    def _pick_class(self, name):
        from tkinter import colorchooser
        from theme import iracing_color
        cur = self.cls_col.get(name) or iracing_color(self.known_classes.get(name))
        c = colorchooser.askcolor(color=cur, parent=self.root, title=f"{name} 클래스 색")[1]
        if c:
            self.cls_col[name] = c
            self._build_class_rows()
            self._color_preview()

    def _reset_class(self, name):
        self.cls_col.pop(name, None)
        self._build_class_rows()
        self._color_preview()

    def _add_class(self):
        n = self.cls_new.get().strip()[:16]
        if n and n not in self.known_classes:
            self.known_classes[n] = "0x555555"
            self._build_class_rows()
        self.cls_new.delete(0, "end")
        if n:
            self._pick_class(n)

    def _reset_colors(self):
        from theme import DEFAULT_COLORS
        self.col = dict(DEFAULT_COLORS)
        self.cls_col = {}
        self.other_text.set(True)
        self._paint_color_btns()
        self._build_class_rows()
        self._color_preview()

    def _color_preview(self):
        """설정 값 그대로 Relative 모양을 그려 봄 (실제 창과 같은 규칙)."""
        if not hasattr(self, "pv_rel"):
            return
        from theme import iracing_color, readable
        cv, c = self.pv_rel, self.col
        cv.delete("all")
        cv.configure(bg=c["bg"])
        cv.create_rectangle(1, 1, 329, 199, outline=c["accent"], width=2)
        cv.create_text(10, 14, text="RELATIVE", anchor="w", fill=c["accent"], font=(FONT, 9, "bold"))
        names = list(self.known_classes)
        mine = self.session_classes[0][0] if self.session_classes else "GT3"
        others = [n for n in names if n != mine] or [mine]
        o1, o2 = others[0], others[-1]

        def cls(n):
            return self.cls_col.get(n) or iracing_color(self.known_classes.get(n))
        rows = [  # (등수, 이름, 클래스, 종류, 간격)
            ("P1", f"{o1} 차 (한 랩 앞)", o1, "ahead", "2.4"),
            ("P3", f"{o1} 차 (같은 랩)", o1, "other", "1.1"),
            ("P5", f"{mine} 경쟁 상대", mine, "same", "0.6"),
            ("P6", "나", mine, "me", ""),
            ("P2", f"{o2} 차 (같은 랩)", o2, "other", "0.9"),
            ("P9", f"{mine} 백마커", mine, "lapped", "1.8"),
            ("P4", f"{o2} 차 PIT", o2, "pit", "3.0"),
        ]
        y = 34
        for pos, name, cn, kind, gap in rows:
            cc = cls(cn)
            if kind == "me":
                cv.create_rectangle(8, y - 10, 322, y + 10, fill=c["me_bg"], outline="")
                fg = c["accent"]
            else:
                fg = {"ahead": c["lap_ahead"], "lapped": c["lapped"], "pit": c["pit"], "same": c["text"]}.get(kind)
                if kind == "other":
                    fg = readable(cc) if self.other_text.get() else c["text"]
            cv.create_rectangle(10, y - 9, 16, y + 9, fill=cc, outline="")
            cv.create_text(48, y, text=pos, anchor="e", fill=fg, font=(FONT, 9, "bold"))
            cv.create_text(56, y, text=name, anchor="w", fill=fg, font=(FONT, 9))
            cv.create_text(250, y, text="2.3k A", anchor="w", fill=c["label"], font=(FONT, 8))
            cv.create_text(318, y, text=gap, anchor="e", fill=fg, font=(FONT, 10, "bold"))
            y += 23

    def _color_settings(self):
        if not hasattr(self, "col"):
            return {}
        from theme import DEFAULT_COLORS
        return {"colors": {k: v for k, v in self.col.items() if v.lower() != DEFAULT_COLORS[k].lower()},
                "class_colors": dict(self.cls_col), "other_class_text": bool(self.other_text.get())}

    # ---------------------------------------------------------------- 자동 음성
    AUTO_ITEMS = [
        ("voice_auto_pit", "피트 알림", "두 랩 뒤 박스 / 이번 랩 박스 / 박스 박스 박스 (피트 입구 직전)", False),
        ("voice_auto_low_fuel", "연료 부족 경고", "피트 계획 없이 연료가 1.5랩 아래로 떨어질 때", False),
        ("voice_auto_save_feedback", "세이브 목표 확인", "세이브 중 랩이 끝날 때마다 '목표보다 더 썼어' / '연료 좋아'", False),
        ("voice_auto_incident_ahead", "앞쪽 사고 알림 (기본 켜짐)", "내 앞 1.2km 안에 멈춘 차 · 트랙 밖 차가 있으면 '500미터 앞에 사고 있어' · 옐로 플래그", True),
        ("voice_auto_incidents", "인시던트 알림 (기본 켜짐)", "인시던트가 늘면 '2개 늘었어, 지금 6개. 조심하자' · 한도가 가까우면 남은 개수", True),
        ("voice_auto_strategy_change", "전략 자동 변경 알림", "자동 추천 전략이 바뀔 때 '전략 변경: ...'", False),
        ("voice_team_orders", "팀 지시 (팀 모드)", "운전 중에 팀원이 전략을 바꾸면 '팀 지시, 이름. ...로 간다'", False),
        ("team_callouts", "교대 준비 알림 (팀 모드)", "내가 쉬는 중일 때 운전자의 피트 2랩 전·피트 랩", False),
        ("voice_hold_on", "'잠깐, 확인해볼게'", "질문했는데 AI 답이 3초 넘게 걸릴 때 (질문이 들렸다는 신호)", True),
    ]

    def _tab_auto(self, f):
        c = self.cfg
        box = self._box(f, "자동으로 말하는 것", "인시던트 · 앞쪽 사고 알림 말고는 기본으로 꺼져 있어서, 물어볼 때(F13 질문 · F14 브리핑 · 전략 단축키)만 "
                                                 "대답해요. 듣고 싶은 것만 켜세요.")
        self.auto_vars = {}
        for i, (key, title, desc, default) in enumerate(self.AUTO_ITEMS):
            var = tk.BooleanVar(value=bool(c.get(key, default)))
            self.auto_vars[key] = var
            tk.Checkbutton(box, text=title, variable=var, bg=PANEL, fg=FG, selectcolor="#0E0E0E",
                           activebackground=PANEL, activeforeground=FG, highlightthickness=0,
                           font=self.F(10, "bold")).grid(row=2 + i * 2, column=0, sticky="w", pady=(6 if i else 8, 0))
            tk.Label(box, text=desc, fg=DIM, bg=PANEL, font=self.F(8)).grid(row=3 + i * 2, column=0, columnspan=4,
                                                                            sticky="w", padx=(26, 0))

        box = self._box(f, "정기 브리핑", "운전 중에 정해 둔 시간마다 자동으로 브리핑 (F14와 같은 내용: 연료·전략·앞뒤 간격). "
                                         "0이면 꺼짐.")
        row = tk.Frame(box, bg=PANEL)
        row.grid(row=2, column=0, columnspan=4, sticky="w", pady=(6, 0))
        self.brief_lbl = tk.Label(row, text="", fg=ORANGE, bg=PANEL, font=self.F(10, "bold"), width=16, anchor="w")
        self.brief_scale = tk.Scale(row, from_=0, to=600, resolution=15, orient="horizontal", length=300,
                                    showvalue=False, bg=PANEL, fg=FG, troughcolor="#0E0E0E", highlightthickness=0,
                                    command=lambda _v: self._brief_label())
        self.brief_scale.set(int(c.get("voice_auto_briefing_s", 0) or 0))
        self.brief_scale.pack(side="left")
        self.brief_lbl.pack(side="left", padx=10)
        self._brief_label()
        row2 = tk.Frame(box, bg=PANEL)
        row2.grid(row=3, column=0, columnspan=4, sticky="w", pady=(6, 0))
        for sec, text in ((0, "끄기"), (60, "1분"), (120, "2분"), (300, "5분"), (600, "10분")):
            self._btn(row2, text, lambda s=sec: (self.brief_scale.set(s), self._brief_label())).pack(side="left",
                                                                                               padx=(0, 6))

        row3 = tk.Frame(f, bg=BG)
        row3.pack(fill="x", pady=4)
        self._btn(row3, "전부 끄기 (질문할 때만 대답)", self._auto_all_off).pack(side="left")

    def _brief_label(self):
        v = int(self.brief_scale.get())
        if v == 0:
            t = "꺼짐"
        elif v < 60:
            t = f"{v}초마다"
        else:
            m, s = divmod(v, 60)
            t = f"{m}분 {s}초마다" if s else f"{m}분마다"
        self.brief_lbl.configure(text=t)

    def _auto_all_off(self):
        for key, var in self.auto_vars.items():
            var.set(False)
        self.brief_scale.set(0)
        self._brief_label()

    def _auto_settings(self):
        if not hasattr(self, "auto_vars"):
            return {}
        out = {k: bool(v.get()) for k, v in self.auto_vars.items()}
        out["voice_auto_briefing_s"] = int(self.brief_scale.get())
        return out

    # ---------------------------------------------------------------- 셋업 가림막
    def _tab_cover(self, f):
        from cover import DEFAULTS, cfg_get
        c = self.cfg
        g = lambda k: cfg_get(c, k)
        port = g("cover_port")
        self.cover_url = f"http://127.0.0.1:{port}/cover"

        box = self._box(f, "OBS에 한 번만 넣기", "OBS → 소스 + → 브라우저 → 아래 주소, 너비·높이는 OBS 캔버스 크기(예: 1920×1080). "
                                              "소스 목록 맨 위에 두면 셋업 화면이 열릴 때만 녹화·방송에 가림막이 나와요. "
                                              "내 모니터에는 안 보여요.")
        url = tk.Entry(box, width=40, font=("Consolas", 10), bg="#0E0E0E", fg=ORANGE, relief="flat")
        url.insert(0, self.cover_url)
        url.configure(state="readonly", readonlybackground="#0E0E0E")
        url.grid(row=2, column=0, columnspan=2, sticky="w", pady=(6, 0), ipady=3)
        self._btn(box, "주소 복사", self._copy_cover_url).grid(row=2, column=2, padx=6, pady=(6, 0))
        self._btn(box, "테스트 (5초 보이기)", self._cover_test, main=True).grid(row=2, column=3, pady=(6, 0))
        self.cover_status = tk.Label(box, text="", fg=DIM, bg=PANEL, font=self.F(9))
        self.cover_status.grid(row=3, column=0, columnspan=4, sticky="w")

        main = tk.Frame(f, bg=BG)
        main.pack(fill="x", pady=4)
        left = tk.Frame(main, bg=PANEL, padx=12, pady=10)
        left.pack(side="left", fill="y")
        right = tk.Frame(main, bg=PANEL, padx=12, pady=10)
        right.pack(side="left", fill="both", expand=True, padx=(8, 0))

        tk.Label(left, text="언제 보일까", fg=FG, bg=PANEL, font=self.F(10, "bold")).pack(anchor="w")
        self.cover_mode = tk.StringVar(value=g("cover_mode"))
        for val, text in (("auto", "셋업(가라지) 화면이 열릴 때 자동"), ("always", "항상 보이기"), ("off", "끄기")):
            tk.Radiobutton(left, text=text, value=val, variable=self.cover_mode, bg=PANEL, fg=FG,
                           selectcolor="#0E0E0E", activebackground=PANEL, activeforeground=FG,
                           highlightthickness=0, font=self.F(9), command=self._cover_preview).pack(anchor="w")
        tk.Label(left, text="단축키(기본 F18)로 언제든 직접 켜고 끌 수 있어요", fg=DIM, bg=PANEL,
                 font=self.F(8), wraplength=230, justify="left").pack(anchor="w", pady=(2, 8))

        tk.Label(left, text="이미지", fg=FG, bg=PANEL, font=self.F(10, "bold")).pack(anchor="w")
        row = tk.Frame(left, bg=PANEL)
        row.pack(anchor="w", pady=2)
        self._btn(row, "이미지 고르기...", self._cover_pick, main=True).pack(side="left")
        self._btn(row, "기본 이미지", self._cover_default).pack(side="left", padx=6)
        self.cover_img_label = tk.Label(left, text="", fg=DIM, bg=PANEL, font=self.F(8), wraplength=230,
                                        justify="left")
        self.cover_img_label.pack(anchor="w")
        self.cover_image = g("cover_image")

        def slider(parent, text, frm, to, val, unit):
            tk.Label(parent, text=text, fg=FG, bg=PANEL, font=self.F(9)).pack(anchor="w", pady=(6, 0))
            sc = tk.Scale(parent, from_=frm, to=to, orient="horizontal", length=230, bg=PANEL, fg=FG,
                          troughcolor="#0E0E0E", highlightthickness=0, font=self.F(8),
                          command=lambda _v: self._cover_preview())
            sc.set(val)
            sc.pack(anchor="w")
            return sc
        self.cover_size = slider(left, "크기 (화면의 %) — 비율은 그대로 유지", 10, 100, g("cover_size"), "%")
        self.cover_x = slider(left, "가로 위치 (0 = 왼쪽, 100 = 오른쪽)", 0, 100, g("cover_x"), "%")
        self.cover_y = slider(left, "세로 위치 (0 = 위, 100 = 아래)", 0, 100, g("cover_y"), "%")

        self.cover_bg = tk.BooleanVar(value=bool(g("cover_bg")))
        tk.Checkbutton(left, text="이미지 뒤를 화면 전체 배경으로 덮기", variable=self.cover_bg, bg=PANEL, fg=FG,
                       selectcolor="#0E0E0E", activebackground=PANEL, activeforeground=FG, font=self.F(9),
                       command=self._cover_preview).pack(anchor="w", pady=(8, 0))
        row = tk.Frame(left, bg=PANEL)
        row.pack(anchor="w")
        self.cover_bg_color = g("cover_bg_color")
        self.cover_color_btn = tk.Button(row, text="배경색", command=self._cover_color, relief="flat",
                                         bg=self.cover_bg_color, fg="white", font=self.F(9), width=8)
        self.cover_color_btn.pack(side="left")
        self.cover_bg_op = tk.Scale(row, from_=10, to=100, orient="horizontal", length=140, bg=PANEL, fg=FG,
                                    troughcolor="#0E0E0E", highlightthickness=0, font=self.F(8),
                                    label="불투명도 %", command=lambda _v: self._cover_preview())
        self.cover_bg_op.set(g("cover_bg_opacity"))
        self.cover_bg_op.pack(side="left", padx=6)

        tk.Label(right, text="미리보기 (녹화 화면 16:9)", fg=FG, bg=PANEL, font=self.F(10, "bold")).pack(anchor="w")
        self.pv_w, self.pv_h = 384, 216
        self.pv = tk.Canvas(right, width=self.pv_w, height=self.pv_h, bg="#2B4C6F", highlightthickness=1,
                            highlightbackground="#555555")
        self.pv.pack(pady=6)
        tk.Label(right, text="파란 바탕 = 원래 게임 화면 (셋업). 가림막이 덮는 부분을 확인하세요.",
                 fg=DIM, bg=PANEL, font=self.F(8), wraplength=380, justify="left").pack(anchor="w")
        self._pv_cache = None
        self._cover_label()
        self.root.after(100, self._cover_preview)

    def _cover_settings(self):
        if not hasattr(self, "cover_mode"):
            return {}
        return {
            "cover_mode": self.cover_mode.get(), "cover_image": self.cover_image,
            "cover_size": int(self.cover_size.get()), "cover_x": int(self.cover_x.get()),
            "cover_y": int(self.cover_y.get()), "cover_bg": bool(self.cover_bg.get()),
            "cover_bg_color": self.cover_bg_color, "cover_bg_opacity": int(self.cover_bg_op.get()),
        }

    def _cover_label(self):
        from pathlib import Path
        name = Path(self.cover_image).name if self.cover_image else "기본 이미지 (강아지 사진)"
        self.cover_img_label.config(text=f"지금: {name}")

    def _cover_pick(self):
        import shutil
        from tkinter import filedialog
        from paths import APP_DIR, DATA_DIR
        p = filedialog.askopenfilename(parent=self.root, title="가림막 이미지 고르기",
                                       filetypes=[("이미지", "*.png *.jpg *.jpeg *.gif *.webp *.bmp"), ("모든 파일", "*.*")])
        if not p:
            return
        # 원본을 옮기거나 지워도 계속 쓸 수 있게 프로그램 폴더 안으로 복사
        from pathlib import Path
        src = Path(p)
        dst_dir = DATA_DIR / "cover"
        dst_dir.mkdir(parents=True, exist_ok=True)
        dst = dst_dir / f"cover_image{src.suffix.lower()}"
        for old in dst_dir.glob("cover_image.*"):
            if old != dst:
                old.unlink(missing_ok=True)
        shutil.copy(src, dst)
        self.cover_image = str(dst.relative_to(APP_DIR)) if dst.is_relative_to(APP_DIR) else str(dst)
        self._pv_cache = None
        self._cover_label()
        self._cover_preview()

    def _cover_default(self):
        self.cover_image = ""
        self._pv_cache = None
        self._cover_label()
        self._cover_preview()

    def _cover_color(self):
        from tkinter import colorchooser
        col = colorchooser.askcolor(color=self.cover_bg_color, parent=self.root, title="배경색")[1]
        if col:
            self.cover_bg_color = col
            self.cover_color_btn.config(bg=col)
            self._cover_preview()

    def _cover_preview(self):
        """미리보기 캔버스에 실제와 같은 계산으로 그림 (비율 유지, 칸 안에 맞춤)."""
        if not hasattr(self, "pv"):
            return
        from cover import image_path
        cv, W, H = self.pv, self.pv_w, self.pv_h
        cv.delete("all")
        # 원래 게임 화면 흉내 (셋업 표 모양)
        for i in range(6):
            cv.create_rectangle(20, 30 + i * 28, W - 20, 50 + i * 28, fill="#3C6A99", outline="")
        cv.create_text(W / 2, 14, text="GARAGE · SETUP", fill="#BFD4EA", font=(FONT, 8, "bold"))
        st = self._cover_settings()
        if st["cover_mode"] == "off":
            cv.create_text(W / 2, H / 2, text="가림막 꺼짐", fill="white", font=(FONT, 12, "bold"))
            return
        if st["cover_bg"]:
            # 불투명도는 stipple로 흉내 (100%면 꽉 채움)
            op = st["cover_bg_opacity"]
            stip = "" if op >= 90 else ("gray75" if op >= 60 else ("gray50" if op >= 35 else "gray25"))
            cv.create_rectangle(0, 0, W, H, fill=st["cover_bg_color"], outline="", stipple=stip)
        try:
            from PIL import Image, ImageTk
            cfg = dict(self.cfg, **st)
            p = image_path(cfg)
            if self._pv_cache is None or self._pv_cache[0] != str(p):
                self._pv_cache = (str(p), Image.open(p).convert("RGBA"))
            im = self._pv_cache[1]
            bw, bh = W * st["cover_size"] / 100, H * st["cover_size"] / 100      # 이미지가 들어갈 칸
            k = min(bw / im.width, bh / im.height)                              # 비율 유지
            w, h = max(1, int(im.width * k)), max(1, int(im.height * k))
            cx, cy = W * st["cover_x"] / 100, H * st["cover_y"] / 100
            self._pv_img = ImageTk.PhotoImage(im.resize((w, h), Image.LANCZOS))
            cv.create_image(cx, cy, image=self._pv_img)
            cv.create_rectangle(cx - bw / 2, cy - bh / 2, cx + bw / 2, cy + bh / 2, outline=ORANGE, dash=(3, 3))
        except Exception as e:
            cv.create_text(W / 2, H / 2, text=f"이미지를 열 수 없어요\n{str(e)[:40]}", fill="white", font=(FONT, 9))

    def _copy_cover_url(self):
        self.root.clipboard_clear()
        self.root.clipboard_append(self.cover_url)
        self.cover_status.config(text="복사했어요. OBS 브라우저 소스 URL 칸에 붙여넣으세요.", fg=GOOD)

    def _cover_test(self):
        if self.on_cover_test is None:
            self.cover_status.config(text="프로그램이 실행 중일 때 연료 창 오른쪽 클릭 → 설정에서 테스트할 수 있어요.", fg=BAD)
            return
        # 지금 고친 위치·크기를 먼저 반영해서 보여줌 (저장은 따로)
        if self.on_saved:
            self.on_saved(dict(self.cfg, **self._cover_settings()))
        self.on_cover_test(5)
        self.cover_status.config(text="5초 동안 OBS에 가림막이 보여요. OBS 화면을 확인하세요.", fg=GOOD)

    # ---------------------------------------------------------------- 저장
    def save(self):
        for k, e in self.entries.items():
            self.cfg[k] = e.get().strip()
        hk = dict(self.cfg.get("hotkeys", {}))
        used = {}
        for key, var in self.hk_vars.items():
            v = var.get().strip().lower()
            if v and v in used:
                messagebox.showwarning("단축키 중복", f"'{v}' 키가 두 기능에 같이 지정돼 있어요. 하나를 바꿔 주세요.",
                                       parent=self.root)
                self.nb.select(self.tabs["hotkey"])
                return
            used[v] = key
            hk[key] = v
        self.cfg["hotkeys"] = hk
        if hasattr(self, "wheel_binds"):
            self.cfg["wheel_buttons"] = dict(self.wheel_binds)
        self.cfg.update(self._sound_settings())
        self.cfg["audio_input_device"] = self.in_var.get()
        self.cfg["whisper_model"] = "medium" if self.whisper_var.get().startswith("medium") else "small"
        if hasattr(self, "stt_var"):
            self.cfg["stt_engine"] = self.stt_map.get(self.stt_var.get(), "auto")
            self.cfg["mic_silence_seconds"] = round(float(self.silence_scale.get()), 1)
        self.cfg.update(self._cover_settings())
        self.cfg.update(self._auto_settings())
        self.cfg.update(self._color_settings())
        self.cfg.update(self._premium_settings())
        self.cfg.update(self._word_settings())
        # 이 창을 연 사이 다른 곳(새 설정 패널 등)에서 바꾼 값은 지키고, 여기서 바꾼 것만 덮어씀
        try:
            disk = json.loads(self.path.read_text(encoding="utf-8-sig"))
        except Exception:
            disk = {}
        for k, v in self.cfg.items():
            if k not in self._orig or self._orig[k] != v or k not in disk:
                disk[k] = v
        self.cfg = disk
        self.path.write_text(json.dumps(self.cfg, ensure_ascii=False, indent=2), encoding="utf-8")
        self._orig = json.loads(json.dumps(self.cfg))
        self.saved = True
        if self.on_saved:
            try:
                self.on_saved(dict(self.cfg))
            except Exception as e:
                print(f"[설정] 적용 중 오류: {e}")
        if self.first_run and not has_any_key(self.cfg):
            messagebox.showinfo("저장됨", "키 없이 저장했어요. AI 질문 없이 연료 창·Relative·음성 알림만 동작해요.\n"
                                        "나중에 '0_설정.bat' 또는 연료 창 오른쪽 클릭 → 설정에서 넣을 수 있어요.",
                                parent=self.root)
        self.close()

    def close(self):
        if self in SetupWizard.instances:
            SetupWizard.instances.remove(self)
        self.root.destroy()

    def run(self):
        self.root.mainloop()
        return self.saved


def main():
    SetupWizard().run()


if __name__ == "__main__":
    main()
