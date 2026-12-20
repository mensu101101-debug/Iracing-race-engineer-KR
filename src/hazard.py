# -*- coding: utf-8 -*-
"""앞쪽 사고 감지 + 데미지 정보.

앞쪽 사고: 트랙 위 내 앞(기본 1.2 km 안)에 멈췄거나 아주 느린 차, 트랙 밖으로 나간 차가 있으면
"앞에 사고! 400미터, 21번 멈춰 있어." 처럼 짧게 알려 줌. 옐로 플래그가 새로 뜨면 "옐로, 조심."
- 차마다 랩 %가 얼마나 움직였는지로 속도를 계산 (iRacing은 다른 차 속도를 직접 주지 않음)
- 피트 도로·피트 박스에 있는 차, 레이스 시작 전·세이프티카(코션) 때는 알리지 않음
- 같은 차는 20초에 한 번만

데미지: iRacing은 차체 데미지를 숫자로 주지 않아서, 대신 이걸로 판단함
- 필수 수리 / 선택 수리 필요 신호와 남은 수리 시간(초)
- 미트볼(수리 깃발), 엔진 경고(수온·유온·유압·연료 압력), 패스트 리페어 남은 개수
- 사고 뒤 랩타임이 얼마나 느려졌는지"""
from i18n import _t, _f  # noqa: E402  (언어: 한국어/English)

import time

# iRacing 값 (irsdk와 같음)
FLAG_YELLOW, FLAG_YELLOW_WAVING = 0x0008, 0x0100
FLAG_CAUTION, FLAG_CAUTION_WAVING = 0x4000, 0x8000
FLAG_REPAIR = 0x100000                      # 미트볼
EW_WATER, EW_FUEL_P, EW_OIL_P, EW_OIL_T = 0x0001, 0x0002, 0x0004, 0x0040
EW_MAND_REPAIR, EW_OPT_REPAIR = 0x0080, 0x0100
SURF_OFF, SURF_STALL, SURF_APPROACH = 0, 1, 2
STATE_RACING = 4

LOOK_AHEAD_M = 1200          # 이만큼 앞까지 봄
SLOW_MPS = 12.0              # 트랙 위인데 이보다 느리면 '멈춤/아주 느림' (약 43 km/h)
OFF_SLOW_MPS = 30.0          # 트랙 밖이면서 이보다 느리면 '트랙 밖'
REPEAT_S = 20.0


class HazardWatch:
    def __init__(self):
        self.prev = {}           # 차 → (session_time, 달린 거리(랩))
        self.speed = {}          # 차 → m/s
        self.bad_since = {}      # 차 → 처음 이상해 보인 시각 (1초 넘게 이어져야 알림)
        self.said = {}           # 차 → 마지막으로 말한 시각
        self.yellow = False

    def _speeds(self, s, track_m):
        t = s.get("session_time")
        if t is None:
            return
        for i, c in (s.get("cars") or {}).items():
            dist = (c.get("lap") or 0) + (c.get("pct") or 0.0)
            p = self.prev.get(i)
            if p is None or t - p[0] >= 0.5:
                if p is not None and 0 < t - p[0] < 5:
                    d = dist - p[1]
                    if -0.5 < d < 0.2:                      # 순간이동·랩 카운트 이상은 무시
                        self.speed[i] = max(0.0, d) * track_m / (t - p[0])
                self.prev[i] = (t, dist)

    def check(self, s, meta, my_idx, now=None):
        """말할 문장 목록을 돌려줌."""
        if now is None:                       # 게임 시간 기준 (일시정지·리플레이에도 맞게)
            now = s.get("session_time")
            now = now if now is not None else time.time()
        out = []
        track_m = (meta or {}).get("track_length_m") or 0
        if not track_m or not s.get("driving"):
            return out
        self._speeds(s, track_m)
        flags = s.get("session_flags") or 0
        state = s.get("session_state")
        racing = state in (None, STATE_RACING) and not flags & (FLAG_CAUTION | FLAG_CAUTION_WAVING)
        if s.get("on_pit_road") or not racing or (s.get("speed") or 0) < 15:
            self.bad_since.clear()
            self.yellow = bool(flags & (FLAG_YELLOW | FLAG_YELLOW_WAVING))
            return out

        yellow = bool(flags & (FLAG_YELLOW | FLAG_YELLOW_WAVING))
        found = None
        cars = s.get("cars") or {}
        me = cars.get(my_idx)
        if me is not None:
            for i, c in cars.items():
                if i == my_idx or c.get("pit") or c.get("surface") in (SURF_STALL, SURF_APPROACH):
                    continue
                ahead_m = ((c["pct"] - me["pct"]) % 1.0) * track_m
                if not (30 < ahead_m < LOOK_AHEAD_M):
                    self.bad_since.pop(i, None)
                    continue
                v = self.speed.get(i)
                if v is None:
                    continue
                off = c.get("surface") == SURF_OFF
                if v < SLOW_MPS:
                    kind = _t('멈춰 있어') if v < 3 else _t('아주 느려')
                elif off and v < OFF_SLOW_MPS:
                    kind = _t('트랙 밖에 있어')
                else:
                    self.bad_since.pop(i, None)
                    continue
                first = self.bad_since.setdefault(i, now)
                if now - first < 1.0 or now - self.said.get(i, 0) < REPEAT_S:
                    continue
                if found is None or ahead_m < found[1]:
                    found = (i, ahead_m, kind, c)
        if yellow and not self.yellow:
            self.yellow_at = now                    # 옐로가 새로 뜸 → 2초 안에 원인(멈춘 차)이 보이면 같이 말함
        self.yellow = yellow
        pending = getattr(self, "yellow_at", None)
        if found:
            i, ahead_m, kind, c = found
            self.said[i] = now
            out.append(_t('앞에 사고.'))                       # 아주 짧게 (거리는 말 안 함)
            self.yellow_at = None
        elif pending is not None and now - pending >= 3.0:
            self.yellow_at = None
            if yellow:
                out.append(_t('옐로 플래그. 앞쪽 조심.'))
        return out


def damage_info(s):
    """지금 데미지 상태 (iRacing이 주는 신호만)."""
    ew = s.get("engine_warnings") or 0
    flags = s.get("session_flags") or 0
    warn = [name for bit, name in ((EW_WATER, _t('수온')), (EW_OIL_T, _t('오일 온도')), (EW_OIL_P, _t('오일 압력')),
                                   (EW_FUEL_P, _t('연료 압력'))) if ew & bit]
    rep = s.get("repair_left_s") or 0
    opt = s.get("opt_repair_left_s") or 0
    return {
        "mandatory_repair": bool(ew & EW_MAND_REPAIR) or rep > 0 or bool(flags & FLAG_REPAIR),
        "optional_repair": bool(ew & EW_OPT_REPAIR) or opt > 0,
        "meatball_flag": bool(flags & FLAG_REPAIR),
        "repair_left_s": round(rep) if rep else None,
        "optional_repair_left_s": round(opt) if opt else None,
        "engine_warnings": warn,
        "fast_repairs_left": s.get("fast_repairs_left"),
        "tow_time_s": round(s["tow_time_s"]) if s.get("tow_time_s") else None,
    }


def damage_say(d, pace=None):
    """'데미지 어때?' 대답: '필수 수리 35초, 선택 수리 80초야.' (엔진 경고는 말 안 함)"""
    if d.get("meatball_flag"):
        return _t('미트볼 깃발이야, 수리하러 들어와야 해.')
    parts = []
    if d.get("mandatory_repair"):
        parts.append(_f('필수 수리 {0}초', d['repair_left_s']) if d.get("repair_left_s") else _t('필수 수리 있음'))
    if d.get("optional_repair"):
        parts.append(_f('선택 수리 {0}초', d['optional_repair_left_s']) if d.get("optional_repair_left_s") else _t('선택 수리 있음'))
    if parts:
        txt = ", ".join(parts)
        from i18n import is_en
        if is_en():
            txt = txt[0].upper() + txt[1:] + "."
        else:
            txt = txt[:-2] + _t('있어.') if txt.endswith(_t('있음')) else txt + _t('야.')
        return txt + (f" {pace}" if pace else "")
    return _t('큰 데미지 없어.') + (f" {pace}" if pace else "")
