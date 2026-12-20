# -*- coding: utf-8 -*-
"""오버레이 창 상태: 꺼짐 → 켜짐(클릭 통과) → 이동 모드 → 꺼짐 ...

- 켜짐: 게임 위에 보이지만 마우스 클릭은 창을 '통과'해서 게임으로 감 (실수로 눌러도 게임 포커스 안 뺏김)
- 이동 모드: 클릭·드래그로 옮기고 크기를 바꿀 수 있음. 주황 테두리 + '이동 모드' 표시
- 꺼짐: 숨김

Windows 창 속성(확장 스타일)만 켜고 끄는 방식이라 창을 새로 만들지 않음:
  WS_EX_TRANSPARENT(클릭 통과) + WS_EX_LAYERED(투명도) + WS_EX_NOACTIVATE(포커스 안 뺏기)"""
from i18n import _t, _f  # noqa: E402  (언어: 한국어/English)

import sys

STATES = ("off", "on", "move")
NEXT = {"off": "on", "on": "move", "move": "off"}
LABEL = {"off": _t('꺼짐'), "on": _t('켜짐'), "move": _t('이동 모드')}

GWL_EXSTYLE = -20
WS_EX_TRANSPARENT = 0x00000020
WS_EX_LAYERED = 0x00080000
WS_EX_NOACTIVATE = 0x08000000
WS_EX_TOOLWINDOW = 0x00000080          # 작업 표시줄·Alt+Tab에 안 보이게
GA_ROOT = 2


def hwnd_of(tkwin):
    if sys.platform != "win32":
        return None
    import ctypes
    try:
        tkwin.update_idletasks()
        return ctypes.windll.user32.GetAncestor(tkwin.winfo_id(), GA_ROOT) or None
    except Exception:
        return None


def set_click_through(tkwin, on):
    """on=True면 마우스가 창을 통과. Windows가 아니면 아무것도 안 함 (False 돌려줌)."""
    h = hwnd_of(tkwin)
    if not h:
        return False
    import ctypes
    u = ctypes.windll.user32
    get = getattr(u, "GetWindowLongPtrW", u.GetWindowLongW)
    put = getattr(u, "SetWindowLongPtrW", u.SetWindowLongW)
    style = get(h, GWL_EXSTYLE)
    style |= WS_EX_LAYERED | WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW
    style = (style | WS_EX_TRANSPARENT) if on else (style & ~WS_EX_TRANSPARENT)
    put(h, GWL_EXSTYLE, style)
    return True


class OverlayModes:
    """여러 오버레이 창의 상태를 한곳에서 관리하고 config에 저장.
    register(id, 이름, 창 또는 [창들] 또는 창 목록을 돌려주는 함수, on_mode=함수(state)).
    '보이기' 조건(운전 중/가라지/관전 등)에 안 맞으면 켜짐이어도 잠깐 숨김 (이동 모드에서는 항상 보임)."""

    def __init__(self, cfg, save_cfg=None):
        self.cfg = cfg
        self.save_cfg = save_cfg          # 함수(dict) — 바뀐 상태를 config.json에 저장
        self.items = {}                   # id → dict
        self.order = []
        self.listeners = []

    def register(self, oid, name, win, on_mode=None, default="on", desc=""):
        states = self.cfg.get("overlay_states") or {}
        st = states.get(oid, default)
        if st == "move":                  # 켤 때는 이동 모드로 시작하지 않음
            st = "on"
        self.items[oid] = {"id": oid, "name": name, "win": win, "on_mode": on_mode, "state": None, "desc": desc,
                           "cond": True}
        if oid not in self.order:
            self.order.append(oid)
        self.set(oid, st, save=False)

    def wins(self, oid):
        w = self.items[oid]["win"]
        w = w() if callable(w) else w
        return list(w) if isinstance(w, (list, tuple)) else [w]

    def state(self, oid):
        return self.items[oid]["state"]

    def _apply(self, oid):
        it = self.items[oid]
        st = it["state"]
        show = st == "move" or (st == "on" and it["cond"])
        for win in self.wins(oid):
            try:
                if not show:
                    win.withdraw()
                    continue
                win.deiconify()
                win.attributes("-topmost", True)
                win.lift()
                # deiconify 직후엔 창이 아직 없을 수 있어서 조금 뒤에 한 번 더
                set_click_through(win, st == "on")
                win.after(150, lambda w=win: set_click_through(w, it["state"] == "on"))
            except Exception as e:
                print(f"[오버레이] {it['name']} 표시 실패: {e}")

    def set(self, oid, st, save=True):
        it = self.items.get(oid)
        if not it or st not in STATES:
            return
        it["state"] = st
        self._apply(oid)
        try:
            if it["on_mode"]:
                it["on_mode"](st)
        except Exception as e:
            print(f"[오버레이] {it['name']} 상태 바꾸기 실패: {e}")
        if save:
            self._save()
        for fn in self.listeners:
            try:
                fn(oid, st)
            except Exception:
                pass

    def set_condition(self, oid, ok):
        """보이기 조건 (운전 중 · 가라지 등). 바뀔 때만 창을 숨기거나 보임."""
        it = self.items.get(oid)
        if it and it["cond"] != bool(ok):
            it["cond"] = bool(ok)
            if it["state"] == "on":
                self._apply(oid)

    def cycle(self, oid):
        it = self.items.get(oid)
        if it:
            self.set(oid, NEXT[it["state"]])
            return it["state"]

    def cycle_all(self):
        """단축키(F6): 전부 켜짐 → 이동 모드 → 꺼짐 → 켜짐. 섞여 있으면 켜진 창 기준으로 다음 단계."""
        sts = [self.items[i]["state"] for i in self.order]
        if any(s == "move" for s in sts):
            to = "off"
        elif any(s == "on" for s in sts):
            to = "move"
        else:
            to = "on"
        for i in self.order:
            self.set(i, to, save=False)
        self._save()
        return to

    def move_all(self):
        """켜진 창 전부 이동 모드 ↔ 켜짐."""
        on = [i for i in self.order if self.items[i]["state"] in ("on", "move")]
        to = "on" if any(self.items[i]["state"] == "move" for i in on) else "move"
        for i in on:
            self.set(i, to, save=False)
        self._save()

    def reapply(self):
        """새로고침·테마 변경 뒤 클릭 통과 다시 적용."""
        for oid, it in self.items.items():
            if it["state"] != "off":
                for w in self.wins(oid):
                    set_click_through(w, it["state"] == "on")

    def list(self):
        return [{"id": i, "name": self.items[i]["name"], "state": self.items[i]["state"],
                 "label": LABEL[self.items[i]["state"]], "desc": self.items[i]["desc"],
                 "hidden_by_rule": self.items[i]["state"] == "on" and not self.items[i]["cond"]} for i in self.order]

    def _save(self):
        states = {i: ("on" if it["state"] == "move" else it["state"]) for i, it in self.items.items()}
        self.cfg["overlay_states"] = states
        if self.save_cfg:
            try:
                self.save_cfg({"overlay_states": states})
            except Exception as e:
                print(f"[오버레이] 상태 저장 실패: {e}")


def mode_hook(win, frame, grip, T, F, border=2, move_border=3, on_change=None):
    """이동 모드일 때: 위에 주황 안내줄 + 굵은 테두리 + 크기 손잡이. 켜짐일 때: 깔끔하게(손잡이 숨김)."""
    import tkinter as tk
    lbl = tk.Label(win, text=_t('이동 모드 · 끌어서 옮기기 · ◢ 크기'), font=F(7, "bold"),
                   bg=T.c("accent"), fg="#000000", padx=4, pady=0)

    def on_mode(st):
        try:
            if st == "move":
                lbl.configure(bg=T.c("accent"))
                lbl.pack(side="top", fill="x", before=frame)
                frame.configure(highlightthickness=move_border)
                if grip is not None:
                    grip.place(relx=1.0, rely=1.0, anchor="se")
                    grip.lift()
            else:
                lbl.pack_forget()
                frame.configure(highlightthickness=border)
                if grip is not None:
                    grip.place_forget()
            if on_change:
                on_change(st)
        except tk.TclError:
            pass
    return on_mode
