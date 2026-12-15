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
]
FKEYS = [f"f{i}" for i in range(13, 25)]
DEFAULT_VOICES = ["ko-KR-InJoonNeural", "ko-KR-HyunsuMultilingualNeural", "ko-KR-SunHiNeural"]
SAMPLE = "이번 랩 박스, 박스. 연료 사십오 리터 넣을 거야. 앞차랑 일 점 이 초."


def has_any_key(cfg):
    return any(cfg.get(p["key"]) for p in PROVIDERS) or bool(cfg.get("anthropic_api_key"))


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


class SetupWizard:
    def __init__(self, master=None, first_run=False, tab=None, voice=None, on_saved=None):
        self.path = ensure_config()
        self.cfg = json.loads(self.path.read_text(encoding="utf-8-sig"))
        self.voice, self.on_saved, self.first_run = voice, on_saved, first_run
        self.saved = False
        self.root = tk.Toplevel(master) if master else tk.Tk()
        r = self.root
        r.title(f"{APP_NAME} 설정")
        r.configure(bg=BG)
        r.resizable(False, False)
        r.attributes("-topmost", True)
        self.F = lambda size, w="normal": (FONT, size, w)
        self._style()

        tk.Label(r, text=f"{APP_NAME}  v{VERSION}  설정", fg=ORANGE, bg=BG, font=self.F(14, "bold")).pack(
            anchor="w", padx=20, pady=(14, 0))
        tk.Label(r, text=f"제작: 서민수 (TRL Racing) · Discord {DISCORD} · iRacing {IRACING_NAME}",
                 fg=DIM, bg=BG, font=self.F(9)).pack(anchor="w", padx=20)

        self.nb = ttk.Notebook(r, style="TRL.TNotebook")
        self.nb.pack(fill="both", padx=16, pady=10)
        self.tabs = {}
        for key, title, build in (("ai", "  AI 키  ", self._tab_ai), ("hotkey", "  단축키  ", self._tab_hotkeys),
                                  ("sound", "  소리  ", self._tab_sound), ("mic", "  마이크  ", self._tab_mic)):
            f = tk.Frame(self.nb, bg=BG, padx=6, pady=8)
            self.nb.add(f, text=title)
            self.tabs[key] = f
            build(f)
        if tab in self.tabs:
            self.nb.select(self.tabs[tab])

        btns = tk.Frame(r, bg=BG)
        btns.pack(fill="x", padx=20, pady=(0, 14))
        tk.Label(btns, text="저장하면 실행 중인 프로그램에도 바로 적용돼요.", fg=DIM, bg=BG,
                 font=self.F(9)).pack(side="left")
        tk.Button(btns, text="저장", command=self.save, bg=ORANGE, fg="black", relief="flat",
                  font=self.F(11, "bold"), padx=18, pady=4).pack(side="right")
        tk.Button(btns, text="나중에 하기" if first_run else "닫기", command=self.close, bg="#333333", fg=FG,
                  relief="flat", font=self.F(10), padx=12, pady=4).pack(side="right", padx=8)
        r.protocol("WM_DELETE_WINDOW", self.close)

    # ---------------------------------------------------------------- 공통
    def _style(self):
        st = ttk.Style(self.root)
        try:
            st.theme_use("clam")
        except Exception:
            pass
        st.configure("TRL.TNotebook", background=BG, borderwidth=0)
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

    def _box(self, parent, title, sub=""):
        box = tk.Frame(parent, bg=PANEL, padx=14, pady=10)
        box.pack(fill="x", pady=5)
        tk.Label(box, text=title, fg=FG, bg=PANEL, font=self.F(11, "bold")).grid(row=0, column=0, sticky="w")
        if sub:
            tk.Label(box, text=sub, fg=DIM, bg=PANEL, font=self.F(9), wraplength=520, justify="left").grid(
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
        tk.Label(f, text="붙여넣기: 칸 클릭 → Ctrl+V. 키는 비밀번호처럼 다른 사람에게 보여주지 마세요.",
                 fg=DIM, bg=BG, font=self.F(9)).pack(anchor="w", pady=(4, 0))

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
        box = tk.Frame(f, bg=PANEL, padx=14, pady=10)
        box.pack(fill="x")
        for r, (key, title, sub) in enumerate(HOTKEYS):
            tk.Label(box, text=title, fg=FG, bg=PANEL, font=self.F(10, "bold"), width=14, anchor="w").grid(
                row=r, column=0, sticky="w", pady=4)
            cur = hk.get(key, "")
            values = FKEYS + ([cur] if cur and cur not in FKEYS else [])
            cb, var = self._combo(box, values, cur, width=16)
            cb.configure(state="normal")          # 직접 입력도 가능 (예: ctrl+alt+1)
            cb.grid(row=r, column=1, padx=6)
            self.hk_vars[key] = var
            self._btn(box, "키 눌러서 지정", lambda v=var: self._capture(v)).grid(row=r, column=2, padx=4)
            tk.Label(box, text=sub, fg=DIM, bg=PANEL, font=self.F(9)).grid(row=r, column=3, sticky="w", padx=6)
        self.hk_status = tk.Label(f, text="", fg=DIM, bg=BG, font=self.F(9))
        self.hk_status.pack(anchor="w", pady=(6, 0))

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

        box = self._box(f, "목소리")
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
                           activebackground=PANEL, activeforeground=FG, font=self.F(10)).grid(
                row=5 + r, column=0, columnspan=4, sticky="w")
        self._btn(box, "▶ 미리 듣기", self._preview, main=True).grid(row=7, column=0, sticky="w", pady=(8, 0))
        self.sound_status = tk.Label(box, text="", fg=DIM, bg=PANEL, font=self.F(9))
        self.sound_status.grid(row=7, column=1, columnspan=3, sticky="w", pady=(8, 0))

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
        }

    def _preview(self):
        if self.voice is None:                    # 설정 창만 따로 연 경우
            from voice import Voice
            self.voice = Voice(dict(self.cfg), enabled=True)
        self.voice.preview(SAMPLE, self._sound_settings())
        self.sound_status.config(text="재생 중... (인터넷이 느리면 1~2초 걸려요)", fg=DIM)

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

        box = self._box(f, "음성인식 정확도", "medium은 더 정확하지만 대답이 1~2초 늦어지고, 처음 한 번 약 1.5GB를 더 받아요.")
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
        self.cfg.update(self._sound_settings())
        self.cfg["audio_input_device"] = self.in_var.get()
        self.cfg["whisper_model"] = "medium" if self.whisper_var.get().startswith("medium") else "small"
        self.path.write_text(json.dumps(self.cfg, ensure_ascii=False, indent=2), encoding="utf-8")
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
        self.root.destroy()

    def run(self):
        self.root.mainloop()
        return self.saved


def main():
    SetupWizard().run()


if __name__ == "__main__":
    main()
