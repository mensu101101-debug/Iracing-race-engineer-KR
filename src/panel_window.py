# -*- coding: utf-8 -*-
"""설정 창 전용 창 (WebView2 · pywebview).
Edge 앱 창은 X 버튼을 가로챌 수 없어서, 닫을 때 직접 '종료할까요? 예/아니요'를 물으려고 따로 만든 창.
본 프로그램이 이 창을 별도 실행으로 띄우고, 이 창이 끝나면 본 프로그램도 끝남.
쓸 수 없으면(WebView2 런타임 없음 등) 코드 3으로 끝남 → 본 프로그램이 Edge 앱 창으로 대신 엶."""
from i18n import _t, _f  # noqa: E402  (언어: 한국어/English)
import os
import sys

TITLE = _t('Race Engineer KR · 설정')
FALLBACK = 3


def _with_native(url):
    base, _, frag = url.partition("#")
    base += ("&" if "?" in base else "?") + "native=1"
    return base + ("#" + frag if frag else "")


def _ask_quit():
    """윈도우 기본 '예/아니요' 상자. 예 → True."""
    try:
        import ctypes
        u = ctypes.windll.user32
        h = u.FindWindowW(None, TITLE)
        MB_YESNO, MB_ICONQUESTION, MB_DEFBUTTON2, MB_SETFOREGROUND = 0x4, 0x20, 0x100, 0x10000
        r = u.MessageBoxW(h, _t('종료할까요?\n\n오버레이와 엔지니어도 같이 꺼져요.'), "Race Engineer KR",
                          MB_YESNO | MB_ICONQUESTION | MB_DEFBUTTON2 | MB_SETFOREGROUND)
        return r == 6
    except Exception:
        return True


def run(url, data_dir):
    try:
        import webview
    except Exception as e:
        print(f"[설정 창] pywebview 없음: {e}")
        sys.exit(FALLBACK)
    state = {"yes": False}

    def on_closing():
        if state["yes"]:
            return True
        if _ask_quit():
            state["yes"] = True
            return True
        return False                       # 아니요 → 안 닫힘

    try:
        win = webview.create_window(TITLE, _with_native(url), width=1240, height=860, min_size=(860, 560),
                                    background_color="#0f1216", text_select=True)
        win.events.closing += on_closing
        store = os.path.join(data_dir, "panel_webview")
        os.makedirs(store, exist_ok=True)
        webview.start(gui="edgechromium", private_mode=False, storage_path=store)
    except Exception as e:
        print(f"[설정 창] 전용 창을 못 띄움 → Edge로: {e}")
        sys.exit(FALLBACK)
    sys.exit(0)
