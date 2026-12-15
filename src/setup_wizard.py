# -*- coding: utf-8 -*-
"""처음 설정 창: AI 키 발급 사이트 열기 → 키 붙여넣기 → 연결 테스트 → 저장.
config.json의 다른 설정은 그대로 두고 키만 바꿈."""

import json
import threading
import tkinter as tk
import webbrowser
from tkinter import messagebox

from credits import APP_NAME, DISCORD, IRACING_NAME, VERSION
from paths import ensure_config

ORANGE = "#FF7500"
BG = "#151515"
PANEL = "#1F1F1F"
FG = "#F2F2F2"
DIM = "#9A9A9A"
GOOD = "#35C46A"
BAD = "#FF4D4D"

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


def has_any_key(cfg):
    return any(cfg.get(p["key"]) for p in PROVIDERS) or bool(cfg.get("anthropic_api_key"))


def test_key(base, key):
    """키로 모델 목록을 한 번 불러봐서 키가 맞는지 확인."""
    from openai import OpenAI
    client = OpenAI(api_key=key, base_url=base, timeout=8, max_retries=0)
    models = client.models.list()
    return len(list(models.data)) > 0


class SetupWizard:
    def __init__(self, master=None, first_run=False):
        self.path = ensure_config()
        self.cfg = json.loads(self.path.read_text(encoding="utf-8-sig"))
        self.saved = False
        self.root = tk.Toplevel(master) if master else tk.Tk()
        r = self.root
        r.title(f"{APP_NAME} 설정")
        r.configure(bg=BG)
        r.resizable(False, False)
        r.attributes("-topmost", True)
        F = lambda size, w="normal": ("Malgun Gothic", size, w)

        tk.Label(r, text=f"{APP_NAME}  v{VERSION}", fg=ORANGE, bg=BG, font=F(14, "bold")).pack(
            anchor="w", padx=20, pady=(16, 0))
        tk.Label(r, text=f"제작: 서민수 (TRL Racing) · Discord {DISCORD} · iRacing {IRACING_NAME}",
                 fg=DIM, bg=BG, font=F(9)).pack(anchor="w", padx=20)
        intro = ("AI 레이스 엔지니어에게 질문하려면 무료 AI 키가 필요해요.\n"
                 "둘 중 하나만 넣어도 되고, 둘 다 넣으면 하나가 막혔을 때 다른 AI가 대신 대답해요.\n"
                 "키 없이도 연료 창 · Relative · 음성 알림은 그대로 쓸 수 있어요.")
        tk.Label(r, text=intro, fg=FG, bg=BG, font=F(10), justify="left").pack(anchor="w", padx=20, pady=(10, 6))

        self.entries, self.status = {}, {}
        for p in PROVIDERS:
            box = tk.Frame(r, bg=PANEL, padx=14, pady=10)
            box.pack(fill="x", padx=20, pady=6)
            tk.Label(box, text=p["name"], fg=FG, bg=PANEL, font=F(11, "bold")).grid(row=0, column=0, sticky="w")
            tk.Button(box, text="키 발급 사이트 열기", command=lambda u=p["url"]: webbrowser.open(u),
                      bg=ORANGE, fg="black", relief="flat", font=F(9, "bold"), padx=8).grid(
                row=0, column=1, sticky="e", padx=(10, 0))
            tk.Label(box, text=p["how"], fg=DIM, bg=PANEL, font=F(9)).grid(row=1, column=0, columnspan=2, sticky="w")
            e = tk.Entry(box, width=58, show="•", font=("Consolas", 10), bg="#0E0E0E", fg=FG,
                         insertbackground=FG, relief="flat")
            e.insert(0, self.cfg.get(p["key"], ""))
            e.grid(row=2, column=0, columnspan=2, sticky="we", pady=(6, 2), ipady=4)
            self._paste_menu(e)
            self.entries[p["key"]] = e
            row = tk.Frame(box, bg=PANEL)
            row.grid(row=3, column=0, columnspan=2, sticky="we")
            tk.Button(row, text="보이기", relief="flat", bg="#333333", fg=FG, font=F(8),
                      command=lambda e=e: e.config(show="" if e.cget("show") else "•")).pack(side="left")
            tk.Button(row, text="연결 테스트", relief="flat", bg="#333333", fg=FG, font=F(8),
                      command=lambda p=p: self._test(p)).pack(side="left", padx=6)
            st = tk.Label(row, text="", fg=DIM, bg=PANEL, font=F(9))
            st.pack(side="left", padx=6)
            self.status[p["key"]] = st

        tip = "키 붙여넣기: 칸을 클릭하고 Ctrl+V (또는 오른쪽 클릭 → 붙여넣기). 키는 비밀번호처럼 다른 사람에게 보여주지 마세요."
        tk.Label(r, text=tip, fg=DIM, bg=BG, font=F(9), wraplength=560, justify="left").pack(
            anchor="w", padx=20, pady=(6, 0))

        btns = tk.Frame(r, bg=BG)
        btns.pack(fill="x", padx=20, pady=16)
        tk.Button(btns, text="저장하고 시작", command=self.save, bg=ORANGE, fg="black", relief="flat",
                  font=F(11, "bold"), padx=16, pady=4).pack(side="right")
        tk.Button(btns, text="나중에 하기" if first_run else "닫기", command=self.close, bg="#333333", fg=FG,
                  relief="flat", font=F(10), padx=12, pady=4).pack(side="right", padx=8)
        r.protocol("WM_DELETE_WINDOW", self.close)

    def _paste_menu(self, entry):
        m = tk.Menu(entry, tearoff=0)
        m.add_command(label="붙여넣기", command=lambda: entry.event_generate("<<Paste>>"))
        m.add_command(label="모두 지우기", command=lambda: entry.delete(0, "end"))
        entry.bind("<Button-3>", lambda e: m.tk_popup(e.x_root, e.y_root))

    def _test(self, p):
        key = self.entries[p["key"]].get().strip()
        st = self.status[p["key"]]
        if not key:
            st.config(text="키를 먼저 넣어주세요", fg=BAD)
            return
        st.config(text="확인 중...", fg=DIM)

        def run():
            try:
                ok = test_key(p["base"], key)
                msg, color = ("연결 성공 ✓", GOOD) if ok else ("응답은 왔는데 모델이 없음", BAD)
            except Exception as e:
                low = str(e).lower()
                if "401" in low or "invalid" in low or "api key" in low or "403" in low:
                    msg = "키가 틀렸어요. 다시 복사해 주세요"
                elif "connect" in low or "timeout" in low or "timed out" in low:
                    msg = "인터넷 연결을 확인해 주세요"
                else:
                    msg = f"오류: {str(e)[:60]}"
                color = BAD
            self.root.after(0, lambda: st.config(text=msg, fg=color))
        threading.Thread(target=run, daemon=True).start()

    def save(self):
        for k, e in self.entries.items():
            self.cfg[k] = e.get().strip()
        self.path.write_text(json.dumps(self.cfg, ensure_ascii=False, indent=2), encoding="utf-8")
        self.saved = True
        if not has_any_key(self.cfg):
            messagebox.showinfo("저장됨", "키 없이 저장했어요. AI 질문 없이 연료 창·Relative·음성 알림만 동작해요.\n"
                                        "나중에 '0_AI_키_설정.bat'으로 다시 넣을 수 있어요.", parent=self.root)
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
