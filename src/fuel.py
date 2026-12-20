# -*- coding: utf-8 -*-
"""연료 계산: 랩별 소모량, 평균/지난 5랩/퀄리, 구간별 연료 지도, 브레이킹 구간 찾기."""
from i18n import _t, _f  # noqa: E402  (언어: 한국어/English)

import json
import re
from pathlib import Path

SEGMENTS = 200            # 랩을 200칸으로 나눠 구간별 연료 기록 (노르트 컴바인이면 한 칸 약 127 m)
from paths import DATA_DIR

HISTORY_DIR = DATA_DIR / "history"


def _safe(name):
    return re.sub(r"[^\w\-]+", "_", name or "unknown").strip("_")[:80]


class FuelModel:
    def __init__(self):
        self.reset_session()
        self.track = None
        self.car = None
        self.history = {"laps": [], "zones": {}}   # 트랙+차별로 파일에 저장되는 기록
        self.recorded = []                         # 랩타임까지 채워진 내 랩 (팀원에게 보낼 것)

    # ------------------------------------------------------------------ 세션
    def reset_session(self):
        self.laps = []                 # 이번 실행에서 기록한 랩
        self.prev_completed = None
        self.lap_start_fuel = None
        self.lap_had_pit = False
        self.lap_ok = False            # 이번 랩을 처음부터 기록했는지
        self.lap_saving = False        # 이번 랩에 세이브 지시가 있었는지
        self.prev_fuel = None
        self.prev_pct = None
        self.seg_fuel = [0.0] * SEGMENTS
        self.lap_events = []           # 이번 랩의 리프트 지점들
        self.full_rate_samples = []    # 풀스로틀 때 연료 소모율 (L/s)
        self._lift = None
        self.pending_lap_time = None
        # 실시간 추정: 완전한 랩이 없어도 '달린 거리 ÷ 쓴 연료'로 랩당 소모량·랩타임을 계산
        self.live_chunks = []          # [거리(랩), 연료(L), 시간(초)] — 0.02랩씩 묶음
        self._live_prev = None         # (lap_completed + pct, fuel, session_time)

    def set_car_track(self, track, car):
        if track == self.track and car == self.car:
            return
        self.track, self.car = track, car
        self.reset_session()
        self.history = {"laps": [], "zones": {}}
        path = self._history_path()
        if path.exists():
            try:
                self.history = json.loads(path.read_text(encoding="utf-8"))
            except Exception:
                pass

    def _history_path(self):
        HISTORY_DIR.mkdir(parents=True, exist_ok=True)
        return HISTORY_DIR / f"{_safe(self.track)}__{_safe(self.car)}.json"

    def save_history(self):
        if not self.track:
            return
        self.history["laps"] = self.history["laps"][-300:]
        self._history_path().write_text(json.dumps(self.history, ensure_ascii=False, indent=1), encoding="utf-8")

    # ---------------------------------------------------------------- 업데이트
    def update(self, s, saving=False):
        """텔레메트리 한 번 들어올 때마다 호출. 랩이 끝나면 그 랩 정보를 돌려줌.
        saving=True면 엔지니어가 연료 세이브를 시킨 중 (푸시 기준 평균에서 뺌)."""
        finished = None
        if saving:
            self.lap_saving = True
        fuel, pct, completed = s["fuel"], s["lap_dist_pct"], s["lap_completed"]
        if fuel is None or completed is None or pct is None:
            return None
        if s["on_pit_road"]:
            self.lap_had_pit = True

        # 구간별 연료: 연료가 줄어든 만큼 지금 칸에 더하기 (주유로 늘어난 건 무시)
        if self.prev_fuel is not None and not s["on_pit_road"]:
            used = self.prev_fuel - fuel
            if 0 <= used < 1.0:
                seg = min(int(pct * SEGMENTS), SEGMENTS - 1)
                self.seg_fuel[seg] += used
        self.prev_fuel = fuel

        self._live_update(s, fuel, completed + pct)

        # 풀스로틀 연료 소모율 표본
        if s["throttle"] > 0.97 and s["fuel_use_lps"] > 0 and not s["on_pit_road"]:
            self.full_rate_samples.append(s["fuel_use_lps"])
            if len(self.full_rate_samples) > 3000:
                self.full_rate_samples = self.full_rate_samples[-2000:]

        # 리프트 지점 찾기: 풀스로틀 → 스로틀 뗌 → 브레이크
        if self._lift is None and s["throttle"] < 0.1 and self._was_full:
            self._lift = {"pct": pct, "speed": s["speed"], "braked": False, "min_speed": s["speed"]}
        if self._lift is not None:
            self._lift["min_speed"] = min(self._lift["min_speed"], s["speed"])
            if s["brake"] > 0.2:
                self._lift["braked"] = True
            if s["throttle"] > 0.3:
                if self._lift["braked"]:
                    self.lap_events.append(self._lift)
                self._lift = None
        self._was_full = s["throttle"] > 0.95

        # 랩 경계
        if self.prev_completed is None:
            self.prev_completed = completed
            self.lap_start_fuel = fuel
            self.lap_ok = False             # 중간부터 시작한 랩
        elif completed > self.prev_completed:
            used = self.lap_start_fuel - fuel if self.lap_start_fuel is not None else None
            valid = (self.lap_ok and used is not None and used > 0 and not self.lap_had_pit
                     and completed - self.prev_completed == 1)
            finished = {
                "lap": completed, "fuel_used": round(used, 3) if used is not None else None,
                "fuel_after": round(fuel, 2), "valid": valid, "pit_lap": self.lap_had_pit,
                "session_type": s["session_type"], "lap_time": None, "saving": self.lap_saving,
            }
            self.laps.append(finished)
            if valid:
                self._store_lap_shape(segments=not self.lap_saving)
            self.pending_lap_time = finished
            self.prev_completed = completed
            self.lap_start_fuel = fuel
            self.lap_had_pit = s["on_pit_road"]
            self.lap_ok = True
            self.lap_saving = saving
            self.seg_fuel = [0.0] * SEGMENTS
            self.lap_events = []
        elif completed < self.prev_completed:
            self.reset_session()

        # 랩타임은 결승선 통과 후 조금 뒤에 갱신됨 → 다음 랩 10% 지점에서 채움
        if self.pending_lap_time and pct > 0.1 and pct < 0.5:
            lt = s["lap_last_time"]
            self.pending_lap_time["lap_time"] = lt if lt and lt > 0 else None
            lap = self.pending_lap_time
            if lap["valid"]:
                self.history["laps"].append({k: lap[k] for k in ("fuel_used", "lap_time", "session_type", "saving")})
                self.save_history()
            self.recorded.append(dict(lap))      # 팀 모드: 팀원에게 보낼 랩
            self.pending_lap_time = None
        return finished

    _was_full = False
    LIVE_WINDOW_LAPS = 2.0         # 최근 2랩 거리만 봄 (세이브·피트 후 바뀐 걸 빨리 반영)

    def _live_update(self, s, fuel, dist):
        """한 번 들어올 때마다 지난번과 비교해 달린 거리·쓴 연료·걸린 시간을 쌓음.
        피트·가라지·순간이동(리셋·견인)·주유는 빼고, 트랙 위에서 실제로 달린 것만."""
        t = s.get("session_time")
        prev, self._live_prev = self._live_prev, (dist, fuel, t)
        if prev is None or s.get("on_pit_road") or not s.get("driving", True):
            return
        d = dist - prev[0]
        used = prev[1] - fuel
        dt = (t - prev[2]) if (t is not None and prev[2] is not None) else None
        if not (0 < d < 0.05) or not (0 <= used < 1.0):        # 멈춤·리셋·견인·주유
            return
        if dt is not None and not (0 < dt < 30):
            dt = None
        ch = self.live_chunks
        if ch and ch[-1][0] < 0.02:
            ch[-1][0] += d
            ch[-1][1] += used
            ch[-1][2] = None if (ch[-1][2] is None or dt is None) else ch[-1][2] + dt
        else:
            ch.append([d, used, dt])
        total = sum(c[0] for c in ch)
        while ch and total - ch[0][0] >= self.LIVE_WINDOW_LAPS:
            total -= ch.pop(0)[0]

    def live_estimate(self, min_laps=0.25):
        """{'per_lap': L, 'lap_time': 초, 'laps': 계산에 쓴 거리} — 달린 거리가 min_laps 미만이면 None."""
        dist = sum(c[0] for c in self.live_chunks)
        if dist < min_laps:
            return None
        used = sum(c[1] for c in self.live_chunks)
        if used <= 0:
            return None
        timed = [c for c in self.live_chunks if c[2]]
        tdist = sum(c[0] for c in timed)
        lap_time = sum(c[2] for c in timed) / tdist if tdist >= min_laps else None
        return {"per_lap": used / dist, "lap_time": lap_time, "laps": round(dist, 2)}

    def add_remote_lap(self, lap):
        """팀원이 달린 랩을 내 기록에도 넣음 (같은 트랙·같은 차일 때만)."""
        if lap.get("track") != self.track or lap.get("car") != self.car:
            return False
        rec = {"lap": lap.get("lap"), "fuel_used": lap.get("fuel_used"), "fuel_after": lap.get("fuel_after"),
               "valid": bool(lap.get("valid")), "pit_lap": bool(lap.get("pit_lap")),
               "session_type": lap.get("session_type"), "lap_time": lap.get("lap_time"),
               "saving": bool(lap.get("saving")), "driver": lap.get("driver")}
        if any(l.get("lap") == rec["lap"] and l.get("fuel_used") == rec["fuel_used"] for l in self.laps[-10:]):
            return False                       # 이미 받은 랩
        self.laps.append(rec)
        if rec["valid"]:
            self.history["laps"].append({k: rec[k] for k in ("fuel_used", "lap_time", "session_type", "saving")})
            self.save_history()
        return True

    def _store_lap_shape(self, segments=True):
        """유효 랩의 구간별 연료(세이브 안 한 랩만)와 브레이킹 구간을 누적 평균으로 저장."""
        h = self.history
        if segments:
            n = h.get("shape_laps", 0)
            old = h.get("segments") or [0.0] * SEGMENTS
            h["segments"] = [(o * n + v) / (n + 1) for o, v in zip(old, self.seg_fuel)]
            h["shape_laps"] = n + 1
        zones = h.setdefault("zones", {})
        for e in self.lap_events:
            key = None
            for k, z in zones.items():          # 0.6% 이내면 같은 구간
                if abs(z["pct"] - e["pct"]) < 0.006:
                    key = k
                    break
            if key is None:
                key = str(len(zones) + 1)
                zones[key] = {"pct": e["pct"], "speed": e["speed"], "min_speed": e["min_speed"], "n": 0}
            z = zones[key]
            m = z["n"]
            z["pct"] = (z["pct"] * m + e["pct"]) / (m + 1)
            z["speed"] = (z["speed"] * m + e["speed"]) / (m + 1)
            z["min_speed"] = (z["min_speed"] * m + e["min_speed"]) / (m + 1)
            z["n"] = m + 1
        if self.full_rate_samples:
            rates = sorted(self.full_rate_samples)
            h["full_rate_lps"] = rates[len(rates) // 2]

    # ------------------------------------------------------------------ 결과
    def valid_laps(self, session_type=None):
        return [l for l in self.laps if l["valid"] and (session_type is None or l["session_type"] == session_type)]

    def averages(self):
        """평균 / 지난 5랩 / 퀄리 (iOverlay와 같은 세 가지)."""
        cur = [l["fuel_used"] for l in self.valid_laps()]
        hist_all = [l["fuel_used"] for l in self.history.get("laps", []) if l.get("fuel_used")]
        quali = [l["fuel_used"] for l in self.history.get("laps", [])
                 if l.get("session_type") in ("Qualify", "Lone Qualify", "Open Qualify") and l.get("fuel_used")]
        live = self.live_estimate()
        is_live = False
        if cur:
            avg, src = sum(cur) / len(cur), _t('이번 세션')
        elif live and live["laps"] >= 0.5:               # 반 랩만 달려도 지금 주행으로 계산
            avg, src = live["per_lap"], _f('실시간 추정 ({0:.1f}랩)', live['laps'])
            is_live = True
        elif hist_all:
            avg, src = sum(hist_all[-10:]) / len(hist_all[-10:]), _t('지난 기록')
        elif live:
            avg, src = live["per_lap"], _f('실시간 추정 ({0:.1f}랩)', live['laps'])
            is_live = True
        else:
            avg, src = None, None
        last5 = cur[-5:]
        return {
            "avg": avg,
            "avg_source": src,
            "avg_live": is_live,
            "live": live,
            "last5": sum(last5) / len(last5) if last5 else None,
            "quali": sum(quali[-5:]) / len(quali[-5:]) if quali else None,
            "last_lap": self.laps[-1] if self.laps else None,
            "valid_count": len(cur),
        }

    def push_avg(self):
        """세이브 안 하고 달린 랩의 소모량 (전략 계산의 기준)."""
        cur = [l["fuel_used"] for l in self.valid_laps() if not l.get("saving")][-5:]
        if cur:
            return sum(cur) / len(cur)
        hist = [l["fuel_used"] for l in self.history.get("laps", [])
                if l.get("fuel_used") and not l.get("saving")
                and l.get("session_type") not in ("Qualify", "Lone Qualify", "Open Qualify")][-5:]
        live = self.live_estimate(0.5)
        if live:                                          # 완전한 랩이 없어도 지금 주행 기준
            return live["per_lap"]
        if hist:
            return sum(hist) / len(hist)
        a = self.averages()
        return a["last5"] or a["avg"]

    def lap_time_avg(self):
        times = [l["lap_time"] for l in self.valid_laps() if l.get("lap_time")]
        if times:
            return sum(times[-5:]) / len(times[-5:])
        live = self.live_estimate(0.5)
        if live and live.get("lap_time"):                 # 달린 거리·시간으로 추정
            return live["lap_time"]
        times = [l["lap_time"] for l in self.history.get("laps", []) if l.get("lap_time")][-10:]
        if times:
            return sum(times[-5:]) / len(times[-5:])
        live = self.live_estimate()
        return live.get("lap_time") if live else None

    def zones(self):
        """브레이킹 구간 목록 (랩 순서대로 T1, T2...)."""
        zs = [z for z in self.history.get("zones", {}).values() if z["n"] >= 2]
        zs.sort(key=lambda z: z["pct"])
        return zs

    def sector_fuel(self, sector_starts):
        seg = self.history.get("segments")
        if not seg or not sector_starts:
            return None
        bounds = list(sector_starts) + [1.0]
        out = []
        for i in range(len(sector_starts)):
            a, b = int(bounds[i] * SEGMENTS), int(bounds[i + 1] * SEGMENTS)
            out.append(round(sum(seg[a:b]), 3))
        return out
