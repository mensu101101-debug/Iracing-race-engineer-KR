# -*- coding: utf-8 -*-
"""TRL 레이스 엔지니어 실행 파일.

    python main.py            ← 실제 iRacing
    python main.py --sim      ← iRacing 없이 가짜 레이스로 테스트 (10배속)
    python main.py --sim --type   ← 질문을 글자로 입력해서 AI 테스트 (마이크 없이)
"""
from i18n import _t, _f  # noqa: E402  (언어: 한국어/English)

import argparse
import json
import os
import sys
import threading
import time
from pathlib import Path

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))

from paths import APP_DIR, ensure_config   # noqa: E402
from engine import Engine          # noqa: E402
from voice import Voice            # noqa: E402


FRESH_INSTALL = [False]


def load_config():
    from paths import APP_DIR as _AD
    if not (_AD / "config.json").exists():
        FRESH_INSTALL[0] = True                  # 처음 설치 → '새로 추가된 것' 알림 대신 처음 안내
    cfg = json.loads(ensure_config().read_text(encoding="utf-8-sig"))
    # 예전 버전에서 만든 config.json에는 새로 생긴 설정이 없을 수 있음 → 기본값으로 채움 (파일은 안 바꿈)
    try:
        from paths import resource
        example = json.loads(resource("config.example.json").read_text(encoding="utf-8-sig"))
        for k, v in example.items():
            if k in ("hotkeys_v051",):                  # '이미 바꿈' 표시는 채우면 안 됨 (단축키 이전이 안 됨)
                continue
            cfg.setdefault(k, v)
    except Exception as e:
        print(f"[설정] 기본값을 못 읽음: {e}")
    if not cfg.get("anthropic_api_key"):
        cfg["anthropic_api_key"] = os.environ.get("ANTHROPIC_API_KEY", "")
    return cfg


REFRESH = [lambda: None]      # 화면 새로고침 (오버레이가 만들어진 뒤에 채워짐)
PANEL = [lambda: None]        # 설정 패널 열기
MOVE = [lambda: None]         # 켜진 오버레이 전부 이동 모드 ↔ 켜짐
CYCLE = [lambda: None]        # 오버레이 전부 켜짐 → 이동 모드 → 꺼짐 (F6)
HK_DONE = [False]
HK_LOCK = threading.Lock()

DEFAULT_HOTKEYS = {"ask": "f5", "overlay_cycle": "f6", "briefing": "f14", "mute": "f17", "cover_toggle": "f18",
                   "refresh": "f19", "panel": "f20"}


class _Tee:
    """콘솔에 찍는 글을 data/console_log.txt에도 남김 (콘솔 창을 숨겨도 기록은 남게)."""

    def __init__(self, stream, f):
        self.stream, self.f = stream, f

    def write(self, s):
        try:
            if self.stream:
                self.stream.write(s)
        except Exception:
            pass
        try:
            self.f.write(s)
            self.f.flush()
        except Exception:
            pass

    def flush(self):
        try:
            if self.stream:
                self.stream.flush()
        except Exception:
            pass

    def reconfigure(self, **kw):
        try:
            self.stream.reconfigure(**kw)
        except Exception:
            pass


def start_console_log():
    try:
        from paths import DATA_DIR
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        p = DATA_DIR / "console_log.txt"
        if p.exists() and p.stat().st_size > 2_000_000:
            p.replace(DATA_DIR / "console_log_old.txt")
        f = open(p, "a", encoding="utf-8", errors="replace")
        f.write(f"\n===== {time.strftime('%Y-%m-%d %H:%M:%S')} =====\n")
        sys.stdout = _Tee(sys.stdout, f)
        sys.stderr = _Tee(sys.stderr, f)
    except Exception as e:
        print(f"[기록] 콘솔 기록 실패: {e}")


def show_console(show):
    """검은 콘솔 창 보이기/숨기기 (Windows). 설정 패널이 본체라 기본은 숨김."""
    if sys.platform != "win32":
        return
    try:
        import ctypes
        k32 = ctypes.windll.kernel32
        h = k32.GetConsoleWindow()
        if h:
            ctypes.windll.user32.ShowWindow(h, 5 if show else 0)
        # CMD 창을 마우스로 클릭하면 Windows가 글자 출력을 멈춰서 프로그램 전체가 멈출 수 있음 → 빠른 편집 모드 끔
        hin = k32.GetStdHandle(-10)
        mode = ctypes.c_uint32()
        if hin and k32.GetConsoleMode(hin, ctypes.byref(mode)):
            k32.SetConsoleMode(hin, (mode.value & ~0x0040) | 0x0080)    # QUICK_EDIT 끔, EXTENDED_FLAGS
    except Exception:
        pass


def migrate_hotkeys(cfg):
    """v0.5.1: 질문 F13 → F5, 오버레이 켜기/이동/끄기 F6, 전략 단축키 없앰 (한 번만)."""
    if cfg.get("hotkeys_v051"):
        return cfg
    hk = dict(cfg.get("hotkeys") or {})
    if hk.get("ask", "f13") == "f13":
        hk["ask"] = "f5"
    hk.setdefault("overlay_cycle", "f6")
    for k in ("strategy_push", "strategy_save", "overlay_move"):
        hk.pop(k, None)
    used = [v for k, v in hk.items() if k not in ("ask", "overlay_cycle")]
    if "f5" in used or "f6" in used:                      # 겹치면 다른 기능 쪽을 비움
        hk = {k: v for k, v in hk.items() if k in ("ask", "overlay_cycle") or v not in ("f5", "f6")}
    from paths import update_config
    update_config({"hotkeys": hk, "hotkeys_v051": True})
    cfg["hotkeys"], cfg["hotkeys_v051"] = hk, True
    print("[단축키] 바뀜: AI 질문 = F5, 오버레이 켜기/이동/끄기 = F6 (설정 → 단축키에서 바꿀 수 있어요)")
    return cfg


def build_actions(engine, ai, voice):
    """단축키·휠 버튼이 부를 동작들."""
    return {
        "ask": ai.on_ask_button if ai else (lambda: voice.say(_t('AI가 꺼져 있어.'))),
        "briefing": engine.briefing,
        "strategy_push": lambda: engine.set_strategy("push"),
        "strategy_save": lambda: engine.set_strategy("save"),
        "mute": lambda: print("[음성] 음소거" if voice.toggle_mute() else "[음성] 켬"),
        "cover_toggle": engine.toggle_cover,
        "refresh": lambda: REFRESH[0](),
        "panel": lambda: PANEL[0](),
        "overlay_move": lambda: MOVE[0](),
        "overlay_cycle": lambda: CYCLE[0](),
    }


def setup_hotkeys(cfg, engine, ai, voice):
    """단축키 등록. 설정 창에서 바꾸면 다시 불려서 예전 키는 지우고 새로 등록."""
    with HK_LOCK:
        _setup_hotkeys(cfg, engine, ai, voice)


def _setup_hotkeys(cfg, engine, ai, voice):
    try:
        import keyboard
    except Exception as e:
        print(f"[단축키] keyboard 모듈 없음: {e}")
        return
    try:
        keyboard.unhook_all_hotkeys()
    except Exception:
        pass
    hk = dict(DEFAULT_HOTKEYS, **(cfg.get("hotkeys") or {}))      # 예전 config에 없는 키는 기본값으로
    actions = build_actions(engine, ai, voice)
    for name, fn in actions.items():
        key = hk.get(name)
        if key:
            try:
                keyboard.add_hotkey(key, lambda f=fn, n=name: (print(f"[단축키] {n} 눌림", flush=True),
                                                               threading.Thread(target=f, daemon=True).start()))
            except Exception as e:
                print(f"[단축키] '{key}' 등록 실패: {e}")
    HK_DONE[0] = True
    print("[단축키] " + ", ".join(f"{k}={v}" for k, v in hk.items()))


def main():
    for stream in (sys.stdout, sys.stderr):      # 한글이 안 찍히는 콘솔에서도 멈추지 않게
        try:
            stream.reconfigure(errors="replace")
        except Exception:
            pass
    p = argparse.ArgumentParser(description="iRacing Race Engineer KR")
    p.add_argument("--sim", action="store_true", help=_t('iRacing 없이 가짜 레이스'))
    p.add_argument("--speed", type=float, default=10.0, help=_t('시뮬레이션 배속'))
    p.add_argument("--no-voice", action="store_true")
    p.add_argument("--no-ai", action="store_true")
    p.add_argument("--type", action="store_true", help=_t('콘솔에 질문을 글자로 입력'))
    p.add_argument("--voice-preview", action="store_true", help=_t('한국어 목소리 미리 듣기'))
    p.add_argument("--setup", action="store_true", help=_t('AI 키 설정 창 열기'))
    # 팀 모드 테스트용 (한 PC에서 두 개 띄울 때)
    p.add_argument("--spectate", action="store_true", help=_t('(--sim) 운전 안 하는 팀원 흉내'))
    p.add_argument("--team-port", type=int, help=_t('팀 포트 (기본 8791)'))
    p.add_argument("--team-name", help=_t('팀에서 보일 이름'))
    p.add_argument("--team-host", metavar=_t('방이름'), help=_t('켜자마자 팀 방 만들기'))
    p.add_argument("--team-join", metavar=_t('주소:포트'), help=_t('켜자마자 팀 방 참가'))
    args = p.parse_args()
    from credits import BANNER, VERSION
    print(BANNER)
    import diag
    diag.startup_info(VERSION)
    print(f"폴더: {APP_DIR}")
    if args.voice_preview:
        import voice_preview
        voice_preview.main()
        return
    if args.setup:
        from setup_wizard import SetupWizard
        SetupWizard().run()
        return

    cfg = migrate_hotkeys(load_config())
    if FRESH_INSTALL[0] or not cfg.get("seen_version"):
        # 처음 설치면 이번 버전은 본 것으로. 예전 버전에서 업데이트(seen_version 없음)면 알림을 보여 주도록 표시
        if FRESH_INSTALL[0]:
            from paths import update_config as _uc
            _uc({"seen_version": VERSION})
            cfg["seen_version"] = VERSION
        else:
            cfg["seen_version"] = "0.4.99"           # 0.4.x 어느 버전인지 모름 → 0.5부터 보여 줌
    start_console_log()
    # 이미 켜져 있으면: 그 프로그램의 설정 패널만 열고 끝 (팀 테스트로 한 PC에 두 개 띄울 때는 빼고)
    if not args.team_port:
        import panel as panel_mod
        from paths import DATA_DIR as _DD
        if panel_mod.try_existing(int(cfg.get("panel_port", panel_mod.DEFAULT_PORT) or panel_mod.DEFAULT_PORT), _DD):
            print("[패널] 이미 실행 중이라 설정 패널만 열었어요.")
            return
    # 처음 실행: AI 키가 하나도 없으면 설정 창을 한 번 띄움 ("나중에 하기"를 누르면 다음부터는 안 뜸)
    if False and not cfg.get("setup_shown"):           # v0.5.1부터 처음 설정은 설정 패널에서
        try:
            from setup_wizard import SetupWizard, has_any_key
            if not has_any_key(cfg):
                SetupWizard(first_run=True).run()
            cfg_path = ensure_config()
            data = json.loads(cfg_path.read_text(encoding="utf-8-sig"))
            data["setup_shown"] = True
            cfg_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
            cfg = load_config()
        except Exception as e:
            print(f"[설정] 설정 창을 열 수 없음: {e}")
    voice = Voice(cfg, enabled=not args.no_voice)

    if args.sim:
        from telemetry import SimReader
        reader = SimReader(speed=args.speed)
        reader.spectate = args.spectate
        print(f"[시뮬레이션] 가짜 레이스 {args.speed:g}배속 (숫자는 테스트용)"
              + (_t(' · 관전 (운전 안 함)') if args.spectate else ""))
    else:
        from telemetry import IRacingReader
        reader = IRacingReader()

    if args.team_port:
        cfg["team_port"] = args.team_port
    if args.team_name:
        cfg["team_name"] = args.team_name
    engine = Engine(reader, cfg, voice)
    threading.Thread(target=engine.run, daemon=True).start()

    # 팀 모드: 팀 창을 열거나 방을 만들/참가할 때 처음 켜짐 (안 쓰면 네트워크를 안 건드림)
    def make_team_node(name=None, on_event=None):
        import getpass
        from team import TeamNode
        if not name:
            try:
                name = getpass.getuser()
            except Exception:
                name = _t('드라이버')
        node = TeamNode(cfg, name=name, on_message=engine.on_team_message,
                        on_event=lambda t: (print(f"[팀] {t}"), on_event and on_event(t)))
        return node
    if args.team_host or args.team_join:
        engine.team = make_team_node(cfg.get("team_name"))
        if args.team_host:
            engine.team.host(args.team_host)
        else:
            ip, _, port = args.team_join.partition(":")
            engine.team.join(ip, int(port or 8791), room=None)

    ai = None
    if not args.no_ai:
        from ai_engineer import AIEngineer
        ai = AIEngineer(engine, voice, cfg)
        if not args.type:
            ai.start_voice_input()       # 음성인식 모델 미리 불러오기

    setup_hotkeys(cfg, engine, ai, voice)

    # 휠·버튼박스 버튼 (설정 창 → 단축키 → 휠 버튼 지정)
    # 휠 버튼을 하나라도 지정했을 때만 켬 (안 쓰면 켜는 시간·CPU 절약). 기다리지 않고 뒤에서 켬.
    WHEEL = [None]

    def get_wheel():
        if WHEEL[0] is None:
            try:
                from wheel import WheelInput
                WHEEL[0] = WheelInput(cfg, build_actions(engine, ai, voice), wait=False)
            except Exception as e:
                print(f"[휠] 휠 버튼 기능을 켤 수 없음: {e}")
                return None
        return WHEEL[0]
    if any((cfg.get("wheel_buttons") or {}).values()):
        from wheel import describe
        get_wheel()
        for act, b in (cfg.get("wheel_buttons") or {}).items():
            if b:
                print(f"[휠] {act} = {describe(b)}")

    if args.type and ai:
        def console():
            print("질문을 입력하고 엔터 (예: 전략 뭐 할까? / 어디서 아껴? / 앞차랑 몇 초야?)")
            for line in sys.stdin:
                if line.strip():
                    ai.ask_text(line.strip())
        threading.Thread(target=console, daemon=True).start()

    def apply_settings(new):
        """설정 창에서 저장 → 실행 중인 프로그램에 바로 반영 (음성·장치는 다음 말부터, 단축키·AI 키는 즉시)."""
        cfg.update(new)                       # 엔진·음성·AI가 모두 같은 cfg를 보고 있음
        if "show_console" in new:
            show_console(bool(new["show_console"]))
        if "hotkeys" in new or not HK_DONE[0]:
            # 키보드 후킹 라이브러리는 화면(Tk) 스레드에서 부르지 않음 → 혹시 걸려도 설정 창 · 오버레이는 안 멈춤
            threading.Thread(target=lambda: setup_hotkeys(cfg, engine, ai, voice), daemon=True,
                             name="hotkeys").start()
        try:
            ov.apply_theme()                  # 오버레이 색 바로 반영
        except Exception as e:
            print(f"[설정] 색 적용 오류: {e}")
        if ai:
            ai.reload()
            # 음성인식 방식·마이크·대기 시간이 바뀌었을 수 있으니 다음 질문 때 새로 만듦
            ai.recorder, ai.stt = None, None
        print("[설정] 적용 완료")

    # OBS 셋업 가림막 (브라우저 소스용 작은 웹서버)
    cover_server = None
    if cfg.get("cover_enabled", True):
        from cover import CoverServer
        cover_server = CoverServer(cfg, engine.cover_show)
        cover_server.start()

    from overlay import Overlay
    ov = Overlay(engine, voice, cfg, on_quit=lambda: os._exit(0))
    ov.on_toggle_cover = engine.toggle_cover

    def refresh_all():
        from setup_wizard import SetupWizard
        ov.refresh_windows()
        SetupWizard.refresh_all()
        print("[화면] 새로고침")
    REFRESH[0] = lambda: ov.root.after(0, refresh_all)
    ov.on_refresh = refresh_all
    from team_window import TeamWindow
    team_win = TeamWindow(ov.root, engine, cfg,
                          make_node=lambda name, on_event: make_team_node(name, on_event))
    ov.on_team = team_win.open

    def open_settings(tab=None):
        from setup_wizard import SetupWizard
        def cover_test(seconds=5):
            engine.cover_force = True
            ov.root.after(seconds * 1000, lambda: setattr(engine, "cover_force", None))
        SetupWizard(master=ov.root, tab=tab, voice=voice, on_saved=apply_settings,
                    on_cover_test=cover_test if cover_server else None, wheel=get_wheel,
                    classes_fn=session_classes)

    def session_classes():
        """지금 세션의 클래스 [(짧은 이름, iRacing 색)] — 오버레이 색 탭에 표시."""
        meta = engine.view().get("meta") or {}
        seen = {}
        me = meta.get("player_idx")
        drivers = meta.get("drivers") or {}
        order = [drivers.get(me)] + list(drivers.values()) if me in drivers else list(drivers.values())
        for d in order:
            if d and d.get("class_short") and d["class_short"] not in seen and not d.get("hidden"):
                seen[d["class_short"]] = d.get("class_color")
        return list(seen.items())

    def check_update(manual=False):
        import updater

        def show(info):
            ov.root.after(0, lambda: updater.UpdateDialog(ov.root, info, on_quit=lambda: os._exit(0)))
        if manual:
            def run():
                try:
                    info = updater.check()
                    if info:
                        show(info)
                    else:
                        voice.say(_t('최신 버전이야.'))
                except Exception as e:
                    print(f"[업데이트] 확인 실패: {e}")
                    voice.say(_t('업데이트 확인에 실패했어. 인터넷을 확인해줘.'))
            threading.Thread(target=run, daemon=True).start()
        else:
            updater.check_async(show)

    ov.on_settings = open_settings
    ov.on_diag = diag.open_file

    # 설정 패널 (웹 화면 앱 창)
    import panel as panel_mod
    from paths import DATA_DIR as _DD, update_config
    panel_actions = {
        "settings": lambda tab=None: open_settings(tab),
        "team": team_win.open,
        "save_results": lambda: threading.Thread(target=engine.save_results, daemon=True).start(),
        "cover_toggle": engine.toggle_cover,
        "mute": voice.toggle_mute,
        "check_update": lambda: check_update(manual=True),
        "diag": diag.open_file,
        "refresh": refresh_all,
        "quit": lambda: ov.root.after(300, quit_all),
    }
    def cover_test(seconds=5):
        engine.cover_force = True
        ov.root.after(seconds * 1000, lambda: setattr(engine, "cover_force", None))
    panel_actions["cover_test"] = cover_test
    def quit_all():
        """프로그램 끝: 설정 패널 창 · 오버레이 · 콘솔 모두."""
        try:
            panel.close_window()
        except Exception:
            pass
        os._exit(0)
    def restart_all():
        """언어를 바꾼 뒤: 2초 뒤에 같은 프로그램을 새로 켜고 지금 것은 끝냄."""
        import subprocess
        frozen = getattr(sys, "frozen", False)
        me = [sys.executable] + ([] if frozen else [os.path.abspath(__file__)]) + \
            [a for a in sys.argv[1:] if not a.startswith("--panel-window")]
        try:
            if sys.platform == "win32":
                line = subprocess.list2cmdline(me)
                subprocess.Popen(f'cmd /c ping -n 3 127.0.0.1 >nul & start "" {line}',
                                 creationflags=0x08000000, close_fds=True)
            else:
                subprocess.Popen(["sh", "-c", "sleep 2; exec \"$0\" \"$@\""] + me, close_fds=True)
        except Exception as e:
            print(f"[language] restart failed: {e}")
        quit_all()
    panel_actions["restart"] = lambda: ov.root.after(300, restart_all)
    panel = panel_mod.Panel(cfg, ov, engine, voice, panel_actions, VERSION, update_config, _DD,
                            hooks={"apply_settings": apply_settings, "get_wheel": get_wheel,
                                   "session_classes": session_classes, "quit": quit_all})
    ov.on_quit = quit_all
    if panel.start():
        PANEL[0] = panel.open
        ov.on_panel = panel.open
        from setup_wizard import has_any_key
        # 설정 패널이 프로그램 본체 창: 항상 열림. 닫으면 프로그램도 끝 (iOverlay처럼)
        ov.root.after(800, lambda: panel.open(None if has_any_key(cfg) else "ai"))
        show_console(bool(cfg.get("show_console", False)))
    MOVE[0] = lambda: ov.root.after(0, ov.modes.move_all)
    CYCLE[0] = lambda: ov.root.after(0, ov.modes.cycle_all)
    diag.screen_info(ov.root)
    diag.watch_ui(ov.root)
    try:
        import irlog
        irlog.Logger(engine, cfg)              # 레이스 끝나면 iRating 예상 맞추기용 기록 자동 저장
    except Exception as e:
        print(f"[iR 기록] 시작 실패: {e}")
    ov.on_check_update = lambda: check_update(manual=True)
    if cfg.get("check_updates", True):
        ov.root.after(3000, check_update)
    ov.run()


if __name__ == "__main__":
    if len(sys.argv) >= 4 and sys.argv[1] == "--panel-window":     # 설정 창만 띄우는 보조 실행
        import panel_window
        panel_window.run(sys.argv[2], sys.argv[3])
    else:
        main()
