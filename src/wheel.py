# -*- coding: utf-8 -*-
"""휠 버튼으로 단축키 쓰기 (키보드·Stream Deck 없이 휠만 쓰는 사람용).

쉽게 말하면: 휠·버튼박스·핸드브레이크 같은 게임 컨트롤러의 버튼을 계속 지켜보다가,
설정해 둔 버튼이 눌리면 F13(질문) 같은 단축키를 누른 것과 똑같이 동작한다.
iRacing 창이 앞에 있어도(백그라운드에서도) 읽힌다.

  - 버튼: 휠의 일반 버튼 (Moza처럼 버튼이 32개 넘는 휠도 됨)
  - 방향키(POV/햇): 휠의 십자키·펑키 스위치 위/아래/왼쪽/오른쪽
  - 장치는 고유 번호(GUID)로 기억 → USB 꽂는 순서가 바뀌어도 그대로

iRacing에서 이미 쓰는 버튼을 지정하면 두 동작이 같이 일어나니까, 안 쓰는 버튼을 고를 것."""
from i18n import _t, _f  # noqa: E402  (언어: 한국어/English)

import os
import threading
import time

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
os.environ.setdefault("SDL_JOYSTICK_ALLOW_BACKGROUND_EVENTS", "1")   # iRacing이 앞에 있어도 읽기

HAT_DIRS = {(0, 1): "up", (0, -1): "down", (-1, 0): "left", (1, 0): "right"}
HAT_KO = {"up": _t('위'), "down": _t('아래'), "left": _t('왼쪽'), "right": _t('오른쪽')}


def describe(binding):
    """설정 창에 보일 글자. 예: 'MOZA R9 Base · 버튼 13'"""
    if not binding:
        return _t('없음')
    name = binding.get("name") or _t('컨트롤러')
    if binding.get("kind") == "hat":
        return _f('{0} · 방향키 {1}', name, HAT_KO.get(binding.get('dir'), binding.get('dir')))
    return _f('{0} · 버튼 {1}', name, int(binding.get('index', 0)) + 1)


def same(a, b):
    return (a and b and a.get("guid") == b.get("guid") and a.get("kind") == b.get("kind")
            and a.get("index") == b.get("index") and a.get("dir") == b.get("dir"))


class WheelInput:
    """컨트롤러 버튼을 지켜보는 스레드. actions = {"ask": 함수, ...}, cfg["wheel_buttons"] = {"ask": 바인딩, ...}"""

    def __init__(self, cfg, actions=None, wait=True):
        self.cfg = cfg
        self.actions = actions or {}
        self.ok = False
        self.error = None
        self.devices = []                 # [{name, guid, buttons, hats}]
        self._capture = None              # (callback, deadline) — 설정 창 "휠 버튼 지정" 대기 중
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._ready = threading.Event()
        threading.Thread(target=self._run, daemon=True).start()
        if wait:
            self._ready.wait(3)

    @property
    def ready(self):
        return self._ready.is_set()

    # ------------------------------------------------------------------ 공개
    def set_actions(self, actions):
        self.actions = actions

    def capture(self, callback, timeout=7.0):
        """다음에 눌리는 버튼/방향키를 callback(binding)으로 돌려줌. 시간 안에 없으면 callback(None)."""
        with self._lock:
            self._capture = (callback, time.time() + timeout)

    def cancel_capture(self):
        with self._lock:
            self._capture = None

    def stop(self):
        self._stop.set()

    # ------------------------------------------------------------------ 내부
    def _run(self):
        try:
            import pygame
            pygame.display.init()         # 창은 안 만듦. 컨트롤러 이벤트를 받으려면 필요
            pygame.joystick.init()
        except Exception as e:
            self.error = _f('컨트롤러 읽기 부품을 못 불러옴: {0}', e)
            print(f"[휠] {self.error}")
            self._ready.set()
            return
        self.ok = True
        joys = {}                          # instance_id → Joystick
        prev = {}                          # instance_id → (buttons tuple, hats tuple)

        def rescan():
            joys.clear()
            prev.clear()
            devs = []
            for i in range(pygame.joystick.get_count()):
                try:
                    j = pygame.joystick.Joystick(i)
                    j.init()
                except Exception:
                    continue
                joys[j.get_instance_id()] = j
                devs.append({"name": j.get_name(), "guid": j.get_guid(),
                             "buttons": j.get_numbuttons(), "hats": j.get_numhats()})
            self.devices = devs
            if devs:
                print("[휠] 컨트롤러: " + ", ".join(_f('{0} (버튼 {1}개)', d['name'], d['buttons']) for d in devs))

        rescan()
        try:
            pygame.event.clear()              # 켜기 전에 쌓인 옛 입력은 버림 (갑자기 실행되지 않게)
        except Exception:
            pass
        self._ready.set()
        last_scan = time.time()
        events_ok = False                     # 버튼 이벤트가 한 번이라도 오면 이벤트 방식만 씀
        while not self._stop.is_set():
            try:
                changed = False
                # 1) 이벤트(버퍼) 방식: SDL이 눌림을 차례로 쌓아 둬서, 아주 짧게 눌렀다 떼도 놓치지 않음
                for ev in pygame.event.get():
                    if ev.type in (pygame.JOYDEVICEADDED, pygame.JOYDEVICEREMOVED):
                        changed = True
                    elif ev.type == pygame.JOYBUTTONDOWN:
                        j = joys.get(getattr(ev, "instance_id", None))
                        if j is not None:
                            events_ok = True
                            self._pressed({"guid": j.get_guid(), "name": j.get_name(), "kind": "button",
                                           "index": ev.button})
                    elif ev.type == pygame.JOYHATMOTION:
                        j = joys.get(getattr(ev, "instance_id", None))
                        if j is not None and tuple(ev.value) in HAT_DIRS:
                            events_ok = True
                            self._pressed({"guid": j.get_guid(), "name": j.get_name(), "kind": "hat",
                                           "index": ev.hat, "dir": HAT_DIRS[tuple(ev.value)]})
                if changed or (not joys and time.time() - last_scan > 5):
                    rescan()
                    last_scan = time.time()
                # 2) 예비: 이벤트가 안 오는 환경이면 상태를 비교해서 찾음
                for iid, j in ([] if events_ok else list(joys.items())):
                    btns = tuple(j.get_button(b) for b in range(j.get_numbuttons()))
                    hats = tuple(j.get_hat(h) for h in range(j.get_numhats()))
                    old = prev.get(iid)
                    prev[iid] = (btns, hats)
                    if old is None:
                        continue
                    for b, (now, before) in enumerate(zip(btns, old[0])):
                        if now and not before:
                            self._pressed({"guid": j.get_guid(), "name": j.get_name(), "kind": "button", "index": b})
                    for h, (now, before) in enumerate(zip(hats, old[1])):
                        if now != before and now in HAT_DIRS:
                            self._pressed({"guid": j.get_guid(), "name": j.get_name(), "kind": "hat", "index": h,
                                           "dir": HAT_DIRS[now]})
                with self._lock:
                    cap = self._capture
                    if cap and time.time() > cap[1]:
                        self._capture = None
                        threading.Thread(target=cap[0], args=(None,), daemon=True).start()
            except Exception as e:
                print(f"[휠] 읽기 오류: {e}")
                time.sleep(1)
                rescan()
            time.sleep(0.01)              # 1초에 100번 확인

    def _pressed(self, binding):
        with self._lock:
            cap = self._capture
            self._capture = None
        if cap:                            # 설정 창에서 지정 중 → 동작 대신 지정
            threading.Thread(target=cap[0], args=(binding,), daemon=True).start()
            return
        for action, b in (self.cfg.get("wheel_buttons") or {}).items():
            if same(b, binding) and action in self.actions:
                print(f"[휠] {describe(binding)} → {action}")
                threading.Thread(target=self.actions[action], daemon=True).start()
