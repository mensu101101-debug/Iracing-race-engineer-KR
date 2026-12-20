# -*- coding: utf-8 -*-
"""iRacing에서 값 읽기 (진짜 iRacing / 시뮬레이션 두 가지)."""
from i18n import _t, _f  # noqa: E402  (언어: 한국어/English)

import random
import re
import time

DENSITY_KG_PER_L = 0.75   # 연료 밀도 (FuelUsePerHour가 kg/h라서 리터로 바꿀 때 사용)


def _parse_track_length_m(text):
    """'25.38 km' 같은 문자열을 미터로."""
    if not text:
        return None
    m = re.match(r"([\d.]+)\s*(km|mi)", str(text))
    if not m:
        return None
    v = float(m.group(1))
    return v * (1609.344 if m.group(2) == "mi" else 1000.0)


class IRacingReader:
    """진짜 iRacing에서 읽기 (Windows + iRacing 필요)."""

    def __init__(self):
        import irsdk
        self.ir = irsdk.IRSDK()
        self.connected = False
        self._meta_update = -1
        self._meta = {}
        self._meta_time = 0.0

    def check_connection(self):
        if self.connected and not (self.ir.is_initialized and self.ir.is_connected):
            self.connected = False
            self.ir.shutdown()
            self._meta_update = -1
        elif not self.connected:
            if self.ir.startup() and self.ir.is_initialized and self.ir.is_connected:
                self.connected = True
        return self.connected

    def _get(self, key, default=None):
        try:
            v = self.ir[key]
        except Exception:
            return default
        return default if v is None else v

    def meta(self):
        """세션 정보 (바뀔 때만 다시 읽음)."""
        upd = self.ir.session_info_update
        if upd == self._meta_update:
            return self._meta
        # 레이스 중엔 차가 결승선을 지날 때마다 세션 정보가 바뀜(60대면 1초에 여러 번).
        # 매번 다 읽으면 CPU를 많이 먹고 화면이 버벅이니, 3초에 한 번만 새로 읽음.
        if self._meta and time.monotonic() - self._meta_time < 3.0:
            return self._meta
        self._meta_update = upd
        self._meta_time = time.monotonic()
        t0 = time.perf_counter()
        meta = {"track": None, "car": None, "track_length_m": None, "tank_l": None,
                "sessions": {}, "sectors": [], "drivers": {}, "player_idx": None}
        try:
            w = self.ir["WeekendInfo"] or {}
            name = w.get("TrackDisplayName") or "?"
            cfg = w.get("TrackConfigName")
            meta["track"] = f"{name} - {cfg}" if cfg else name
            meta["track_length_m"] = _parse_track_length_m(w.get("TrackLength"))
            di = self.ir["DriverInfo"] or {}
            idx = di.get("DriverCarIdx")
            meta["player_idx"] = idx
            max_l = di.get("DriverCarFuelMaxLtr")
            max_pct = di.get("DriverCarMaxFuelPct") or 1.0
            if max_l:
                meta["tank_l"] = float(max_l) * float(max_pct)
            meta["tire_types"] = {t.get("TireIndex"): t.get("TireCompoundType")
                                  for t in (di.get("DriverTires") or []) if isinstance(t, dict)}
            for d in di.get("Drivers", []):
                meta["drivers"][d.get("CarIdx")] = {
                    "name": d.get("UserName"), "car_number": d.get("CarNumber"),
                    "class_id": d.get("CarClassID"), "team": d.get("TeamName"),
                    "class_est_lap": d.get("CarClassEstLapTime"),
                    "hidden": d.get("CarIsPaceCar") == 1 or d.get("IsSpectator") == 1,
                    "irating": d.get("IRating"), "lic": d.get("LicString"),
                    "class_color": d.get("CarClassColor"), "class_short": d.get("CarClassShortName"),
                    "car_short": d.get("CarScreenNameShort") or d.get("CarScreenName"),
                    "cust_id": d.get("CustID") or d.get("UserID"), "team_id": d.get("TeamID"),
                    "flag": d.get("FlairName") or d.get("FlairShortName") or d.get("CountryName") or d.get("ClubName"),
                }
                if d.get("CarIdx") == idx:
                    meta["car"] = d.get("CarScreenName")
            si = self.ir["SessionInfo"] or {}
            for s in si.get("Sessions", []):
                meta["sessions"][s.get("SessionNum")] = s.get("SessionType")
                meta.setdefault("session_names", {})[s.get("SessionNum")] = s.get("SessionName")
            meta["subsession_id"] = w.get("SubSessionID")
            meta["incident_limit"] = _incident_limit((w.get("WeekendOptions") or {}).get("IncidentLimit"))
            meta["team_racing"] = bool(w.get("TeamRacing"))
            meta["category"] = w.get("Category")
            meta["results_raw"] = {}
            for ss in si.get("Sessions", []) or []:
                rows = [r for r in (ss.get("ResultsPositions") or []) if isinstance(r, dict)]
                if rows:
                    meta["results_raw"][ss.get("SessionNum")] = [
                        {k: r.get(k) for k in ("CarIdx", "Position", "ClassPosition", "LapsComplete", "ReasonOutId",
                                               "ReasonOutStr")} for r in rows]
            meta["session_results"] = session_results(si, meta["drivers"], idx)
            meta["grid"] = start_grid(self.ir, si)
            sp = self.ir["SplitTimeInfo"] or {}
            meta["sectors"] = [float(x.get("SectorStartPct", 0)) for x in sp.get("Sectors", [])]
        except Exception:
            pass
        ms = (time.perf_counter() - t0) * 1000
        if ms > 150:
            import diag
            diag.log(f"세션 정보 읽기 {ms:.0f}ms (차 {len(meta['drivers'])}대)")
        self._meta = meta
        return meta

    def _cars(self):
        g = self._get
        return _cars_from_arrays(g("CarIdxLapDistPct", []), g("CarIdxLap", []), g("CarIdxEstTime", []),
                                 g("CarIdxOnPitRoad", []), g("CarIdxClassPosition", []),
                                 g("CarIdxTrackSurface", []),
                                 g("CarIdxLastLapTime", []), g("CarIdxBestLapTime", []),
                                 extra={"opos": g("CarIdxPosition", []), "f2": g("CarIdxF2Time", []),
                                        "tire": g("CarIdxTireCompound", []), "cflags": g("CarIdxSessionFlags", []),
                                        "p2p": g("CarIdxP2P_Count", []), "lapc": g("CarIdxLapCompleted", [])})

    def snapshot(self):
        ir = self.ir
        ir.freeze_var_buffer_latest()
        try:
            meta = self.meta()
            session_num = self._get("SessionNum", 0)
            idx = meta.get("player_idx")
            f2 = self._get("CarIdxF2Time", []) or []
            pos = self._get("CarIdxClassPosition", []) or []
            laps_remain = self._get("SessionLapsRemainEx", 32767)
            return {
                "time": time.time(),
                "driving": bool(self._get("IsOnTrack", False)),
                # 가라지(셋업) 화면이 열려 있는지 → 셋업 가림막
                "garage": bool(self._get("IsGarageVisible", False)) or bool(self._get("IsInGarage", False)),
                "session_type": meta["sessions"].get(session_num, "?"),
                "fuel": self._get("FuelLevel"),
                "fuel_use_lps": (self._get("FuelUsePerHour", 0) or 0) / 3600 / DENSITY_KG_PER_L,
                "throttle": self._get("Throttle", 0.0),
                "brake": self._get("Brake", 0.0),
                "speed": self._get("Speed", 0.0),          # m/s
                "lap": self._get("Lap"),
                "lap_completed": self._get("LapCompleted"),
                "lap_dist_pct": self._get("LapDistPct", 0.0),
                "lap_last_time": self._get("LapLastLapTime"),
                "lap_best_time": self._get("LapBestLapTime"),
                "on_pit_road": bool(self._get("OnPitRoad", False)),
                "position": self._get("PlayerCarPosition"),
                "class_position": self._get("PlayerCarClassPosition"),
                "session_num": session_num,
                "session_time": self._get("SessionTime"),
                "cam_idx": self._get("CamCarIdx"), "replay": bool(self._get("IsReplayPlaying", False)),
                "incidents": self._get("PlayerCarMyIncidentCount"),
                "team_incidents": self._get("PlayerCarTeamIncidentCount"),
                "session_flags": self._get("SessionFlags", 0) or 0,
                "car_left_right": self._get("CarLeftRight"),
                "session_state": self._get("SessionState"),
                "engine_warnings": self._get("EngineWarnings", 0) or 0,
                "repair_left_s": self._get("PitRepairLeft"),
                "opt_repair_left_s": self._get("PitOptRepairLeft"),
                "fast_repairs_left": self._get("FastRepairAvailable"),
                "tow_time_s": self._get("PlayerCarTowTime"),
                "water_temp_c": self._get("WaterTemp"),
                "oil_temp_c": self._get("OilTemp"),
                "time_remain": self._get("SessionTimeRemain"),
                "laps_remain": None if laps_remain is None or laps_remain >= 32767 else laps_remain,
                "gaps": _class_gaps(idx, f2, pos, meta.get("drivers", {})),
                "cars": self._cars(),
            }
        finally:
            ir.unfreeze_var_buffer_latest()

    def spotter_snapshot(self):
        """스포터용 가벼운 읽기 (초당 30번): 옆 차 신호 + 차마다 트랙 위치."""
        g = self._get
        meta = self._meta or {}
        return {"clr": g("CarLeftRight"), "pct": g("CarIdxLapDistPct", []) or [],
                "pit": g("CarIdxOnPitRoad", []) or [], "surface": g("CarIdxTrackSurface", []) or [],
                "my_idx": meta.get("player_idx"), "track_m": meta.get("track_length_m"),
                "driving": bool(g("IsOnTrack", False)),
                "cam_idx": g("CamCarIdx"), "replay": bool(g("IsReplayPlaying", False))}


def _incident_limit(v):
    """'17' → 17, 'unlimited' → None"""
    try:
        n = int(str(v).strip())
        return n if n > 0 else None
    except (TypeError, ValueError):
        return None


def _time_s(v):
    """iRacing 랩타임 값 → 초 (없으면 None)."""
    try:
        v = float(v)
        return round(v, 3) if v > 0 else None
    except (TypeError, ValueError):
        return None


def session_results(si, drivers, my_idx):
    """이번 이벤트의 세션별 결과 요약 (연습·퀄리·레이스). 'P1 랩타임', '퀄리 폴 타임' 같은 질문용."""
    out = []
    my_cls = (drivers.get(my_idx) or {}).get("class_id")

    def who(ci):
        d = drivers.get(ci) or {}
        return {"name": d.get("name"), "car_number": d.get("car_number"), "class": d.get("class_short")}
    for s in si.get("Sessions", []) or []:
        res = s.get("ResultsPositions") or []
        if not res:
            continue
        rows = [r for r in res if isinstance(r, dict)]
        summ = {"num": s.get("SessionNum"), "type": s.get("SessionType"), "name": s.get("SessionName")}
        timed = [r for r in rows if _time_s(r.get("FastestTime"))]
        if timed:
            f = min(timed, key=lambda r: _time_s(r["FastestTime"]))
            summ["fastest_overall"] = dict(who(f.get("CarIdx")), time_s=_time_s(f["FastestTime"]))
            mine = [r for r in timed if (drivers.get(r.get("CarIdx")) or {}).get("class_id") == my_cls]
            if mine:
                f = min(mine, key=lambda r: _time_s(r["FastestTime"]))
                summ["fastest_my_class"] = dict(who(f.get("CarIdx")), time_s=_time_s(f["FastestTime"]))
        p1 = [r for r in rows if r.get("Position") == 1]
        if p1:
            summ["p1_overall"] = dict(who(p1[0].get("CarIdx")), best_s=_time_s(p1[0].get("FastestTime")),
                                      laps=p1[0].get("LapsComplete"))
        cls_rows = [r for r in rows if (drivers.get(r.get("CarIdx")) or {}).get("class_id") == my_cls
                    and r.get("ClassPosition") is not None]
        if cls_rows:
            w = min(cls_rows, key=lambda r: r["ClassPosition"])
            summ["p1_my_class"] = dict(who(w.get("CarIdx")), best_s=_time_s(w.get("FastestTime")),
                                       laps=w.get("LapsComplete"))
        me = [r for r in rows if r.get("CarIdx") == my_idx]
        if me:
            m = me[0]
            summ["me"] = {"pos": m.get("Position"), "class_pos": (m.get("ClassPosition") or 0) + 1,
                          "best_s": _time_s(m.get("FastestTime")), "laps": m.get("LapsComplete")}
        out.append(summ)
    return out


def start_grid(ir, si):
    """출발 순위 {차 번호(idx): 순위} — 스탠딩 '순위 변화'용. 퀄리 결과 → 없으면 레이스 첫 결과."""
    out = {}
    try:
        q = (ir["QualifyResultsInfo"] or {}).get("Results") or []
        for r in q:
            if isinstance(r, dict) and r.get("CarIdx") is not None:
                out[r["CarIdx"]] = {"pos": (r.get("Position") or 0) + 1, "class_pos": (r.get("ClassPosition") or 0) + 1}
    except Exception:
        pass
    return out


def _cars_from_arrays(pct, lap, est, pit, cpos, surface, last=None, best=None, extra=None):
    """차마다 트랙 위 위치(랩 %), 랩 수, 그 위치까지 예상 시간(초), 피트 여부, 클래스 순위,
    지난 랩타임·베스트 랩타임(초, 없으면 None)."""
    cars = {}
    for i, p in enumerate(pct or []):
        if p is None or p < 0:
            continue
        if surface and i < len(surface) and surface[i] == -1:     # 트랙에 없음 (접속만 한 차)
            continue
        lt = last[i] if last and i < len(last) else None
        bt = best[i] if best and i < len(best) else None
        cars[i] = {"pct": p, "lap": lap[i] if lap else 0, "est": est[i] if est else 0.0,
                   "pit": bool(pit[i]) if pit else False, "class_pos": cpos[i] if cpos else 0,
                   "last": lt if lt and lt > 0 else None, "best": bt if bt and bt > 0 else None,
                   "surface": surface[i] if surface and i < len(surface) else None}
        for k, arr in (extra or {}).items():
            cars[i][k] = arr[i] if arr and i < len(arr) else None
    return cars


def _class_gaps(idx, f2, pos, drivers):
    """같은 클래스에서 바로 앞차·뒤차와의 간격(초). 레이스 세션에서만 의미 있음."""
    try:
        if idx is None or not f2 or not pos:
            return None
        my_pos = pos[idx]
        if my_pos <= 0:
            return None
        my_cls = drivers.get(idx, {}).get("class_id")
        ahead = behind = None
        for i, p in enumerate(pos):
            if drivers.get(i, {}).get("class_id") != my_cls:
                continue
            if p == my_pos - 1:
                ahead = {"name": drivers[i]["name"], "gap": round(f2[idx] - f2[i], 1)}
            elif p == my_pos + 1:
                behind = {"name": drivers[i]["name"], "gap": round(f2[i] - f2[idx], 1)}
        return {"ahead": ahead, "behind": behind}
    except Exception:
        return None


class SimReader:
    """iRacing 없이 테스트하는 가짜 레이스.
    노르트슐라이페 컴바인 비슷한 길이(25.4 km), 랩 8분 20초, 3시간 레이스.
    speed 배속으로 빨리 돌아감 (기본 10배 → 1랩 50초).
    숫자는 전부 가짜이며 화면·음성·AI 테스트용."""

    TRACK_M = 25378.0
    LAP_S = 500.0
    TANK_L = 105.0
    NATURAL_L_PER_LAP = 4.96       # 아끼지 않을 때 가짜 소모량
    FULL_RATE_LPS = 0.0115         # 풀스로틀 연료 소모 (가짜)
    # (리프트 지점 %, 브레이크 끝 %, 진입 속도 m/s, 최저 속도 m/s)
    ZONES = [(0.035, 0.045, 72, 22), (0.09, 0.097, 60, 30), (0.16, 0.168, 66, 28),
             (0.23, 0.236, 58, 35), (0.31, 0.318, 70, 24), (0.38, 0.385, 55, 38),
             (0.45, 0.458, 64, 27), (0.52, 0.527, 61, 33), (0.60, 0.61, 75, 20),
             (0.68, 0.686, 57, 36), (0.75, 0.758, 68, 25), (0.83, 0.836, 59, 34),
             (0.905, 0.915, 77, 21), (0.96, 0.966, 62, 30)]

    def __init__(self, speed=10.0, session_type="Race"):
        self.speed = speed
        self.session_type = session_type
        self.t0 = time.time()
        self.sim_t = 0.0
        self.last_real = self.t0
        self.fuel = 105.0
        self.save_mult = 1.0
        self.lap_completed = 0
        self.pct = 0.95                 # 첫 랩은 중간부터
        self.last_lap_time = None
        self.lap_start_t = 0.0
        self.pit_until = None
        self.pending_pit_fuel = None
        self.race_s = 3 * 3600.0
        self.gap_ahead = 3.5
        self.gap_behind = 2.1
        # 가짜 상대 차량 15대 (같은 클래스, 속도 조금씩 다름)
        # 멀티 클래스: 3대마다 GTP(빠름), 4대마다 GT4(느림), 나머지 GT3 (나와 같은 클래스)
        classes = {"GT3": (1, "0xffda59", 1.0), "GTP": (2, "0x33ceff", 1.12), "GT4": (3, "0x53ff1a", 0.93)}

        def cls_of(i):
            return "GTP" if i % 3 == 0 else ("GT4" if i % 4 == 0 else "GT3")
        self.field = [{"idx": i, "pct": random.random(), "lap": random.choice([0, 1]),
                       "speed": random.uniform(0.985, 1.02) * classes[cls_of(i)][2], "pit_until": None}
                      for i in range(1, 16)]
        self.drivers = {0: {"name": _t('나 (SIM)'), "car_number": "7", "class_id": 1, "irating": 2350,
                            "lic": "A 3.12", "class_color": "0xffda59", "class_short": "GT3",
                            "class_est_lap": self.LAP_S, "hidden": False, "team": "TRL Racing",
                            "car_short": "296 GT3", "flag": "KR"}}
        for f in self.field:
            cn = cls_of(f["idx"])
            cid, ccol, _sp = classes[cn]
            self.drivers[f["idx"]] = {"name": _f('SIM 드라이버 {0}', f['idx']), "car_number": str(f["idx"] * 7 % 90),
                                      "class_id": cid, "class_short": cn, "irating": random.randint(1100, 4300),
                                      "lic": random.choice(["A", "B", "C"]) + f" {random.uniform(1, 4.99):.2f}",
                                      "class_color": ccol, "class_est_lap": self.LAP_S / classes[cn][2],
                                      "hidden": False, "team": _f('SIM 팀 {0}', f['idx']),
                                      "car_short": {"GT3": "296 GT3", "GTP": "963 GTP", "GT4": "M4 GT4"}[cn],
                                      "flag": random.choice(["KR", "JP", "US", "DE", "GB", "BR"])}

    def check_connection(self):
        return True

    def meta(self):
        return {"track": "SIM - Nurburgring Combined", "car": "Ferrari 296 GT3 (SIM)",
                "track_length_m": self.TRACK_M, "tank_l": self.TANK_L,
                "sectors": [0.0, 0.33, 0.66], "drivers": self.drivers, "player_idx": 0,
                "incident_limit": 17, "session_names": {0: "RACE"},
                "grid": {i: {"pos": (i * 5) % 16 + 1, "class_pos": (i * 3) % 6 + 1} for i in self.drivers}}

    def request_pit(self, add_l):
        """다음 랩 끝에 피트 (엔진이 피트 랩에 호출)."""
        self.pending_pit_fuel = add_l

    def set_target(self, target_per_lap):
        """엔지니어 목표에 맞춰 가짜 드라이버가 연료를 아낌 (조금 덜 아끼는 버릇 포함)."""
        if target_per_lap:
            self.save_mult = min(1.0, target_per_lap / self.NATURAL_L_PER_LAP * 0.998)

    def _inputs(self, pct):
        for lift, brake_end, v_in, v_min in self.ZONES:
            if lift <= pct < lift + 0.002:
                return 0.0, 0.0, v_in                   # 코스팅
            if lift + 0.002 <= pct < brake_end:
                k = (pct - lift) / (brake_end - lift)
                return 0.0, 0.9, v_in - (v_in - v_min) * k
            if brake_end <= pct < brake_end + 0.01:
                return 0.6, 0.0, v_min + 20 * (pct - brake_end) / 0.01
        return 1.0, 0.0, 65.0

    def snapshot(self):
        now = time.time()
        dt = (now - self.last_real) * self.speed
        self.last_real = now
        self.sim_t += dt
        on_pit = False
        if self.pit_until is not None:
            on_pit = True
            if self.sim_t >= self.pit_until:
                self.pit_until = None
            throttle, brake, spd = 0.3, 0.0, 22.0
        else:
            throttle, brake, spd = self._inputs(self.pct)
            self.pct += dt / self.LAP_S * random.uniform(0.98, 1.02)
            if self.pct >= 1.0:
                self.pct -= 1.0
                self.lap_completed += 1
                self.last_lap_time = self.LAP_S + random.uniform(-3, 3) + (1 - self.save_mult) * 40
                if self.pending_pit_fuel:
                    self.fuel = min(self.fuel + self.pending_pit_fuel, self.TANK_L)
                    self.pit_until = self.sim_t + 65.0
                    self.pending_pit_fuel = None
                    on_pit = True
                self.gap_ahead = max(0.3, self.gap_ahead + random.uniform(-0.6, 0.5))
                self.gap_behind = max(0.3, self.gap_behind + random.uniform(-0.5, 0.6))
        self._sim_crash()
        clr = self._sim_side()
        for f in self.field:
            if f["pit_until"] is not None:
                if self.sim_t >= f["pit_until"]:
                    f["pit_until"] = None
                continue
            if f is getattr(self, "side_car", None):        # 스포터 테스트: 내 옆을 지나가는 차
                continue
            if f.get("stopped_until"):                       # 가짜 사고: 잠깐 멈춤
                if self.sim_t < f["stopped_until"]:
                    continue
                f["stopped_until"] = None
            f["pct"] += dt / self.LAP_S * f["speed"]
            if f["pct"] >= 1.0:
                f["pct"] -= 1.0
                f["lap"] += 1
                f["last"] = self.LAP_S / f["speed"] + random.uniform(-2, 2)
                f["best"] = min(f.get("best") or 9e9, f["last"])
                if random.random() < 0.05:
                    f["pit_until"] = self.sim_t + 60
        rate = self.FULL_RATE_LPS * (0.15 + 0.85 * throttle) * self.save_mult
        self.fuel = max(self.fuel - rate * dt, 0.0)
        cars = self._sim_cars(on_pit)
        overall = sorted(cars, key=lambda i: -(cars[i]["lap"] + cars[i]["pct"]))
        return {
            "cars": cars,
            "session_num": 0,
            "position": overall.index(0) + 1,
            "class_position": cars[0]["class_pos"],
            "time": now,
            "driving": not getattr(self, "spectate", False),
            "cam_idx": getattr(self, "cam_idx", 0), "replay": bool(getattr(self, "spectate", False)),
            "garage": False,
            "session_type": self.session_type,
            "fuel": self.fuel,
            "fuel_use_lps": rate,
            "throttle": throttle,
            "brake": brake,
            "speed": spd,
            "lap": self.lap_completed + 1,
            "lap_completed": self.lap_completed,
            "lap_dist_pct": self.pct,
            "lap_last_time": self.last_lap_time,
            "lap_best_time": self.last_lap_time,
            "on_pit_road": on_pit,
            "session_time": self.sim_t,
            "incidents": self._sim_incidents(dt),
            "team_incidents": None,
            "session_flags": 0x0008 if any(f.get("stopped_until") for f in self.field) else 0x0004,
            "car_left_right": clr,
            "session_state": 4,
            "engine_warnings": 0x0100 if self.inc >= 4 else 0,
            "repair_left_s": 0.0,
            "opt_repair_left_s": 12.0 if self.inc >= 4 else 0.0,
            "fast_repairs_left": 1,
            "tow_time_s": 0.0,
            "time_remain": max(self.race_s - self.sim_t, 0.0),
            "laps_remain": None,
            "gaps": None,
        }

    CAR_L = 4.6

    def _sim_side(self):
        """가짜 옆 차: 게임 시간 30~60초마다 한 대가 왼쪽/오른쪽에서 12 m 뒤 → 12 m 앞으로 천천히 지나감."""
        now = self.sim_t
        ev = getattr(self, "side_ev", None)
        if ev is None and now >= getattr(self, "next_side", 20):
            free = [f for f in self.field if f["pit_until"] is None and not f.get("stopped_until")]
            if free:
                f = random.choice(free)
                ev = self.side_ev = {"car": f, "side": random.choice([2, 3]), "t0": now,
                                     "dur": random.uniform(12, 20), "dir": random.choice([1, -1])}
                self.side_car = f
        if ev is None:
            return 1
        k = (now - ev["t0"]) / ev["dur"]
        if k >= 1:
            self.side_ev = self.side_car = None
            self.next_side = now + random.uniform(30, 60)
            return 1
        off = (-12 + 24 * k) * ev["dir"]
        ev["car"]["pct"] = (self.pct + off / self.TRACK_M) % 1.0
        self.side_off = off
        return ev["side"] if abs(off) < self.CAR_L + 0.6 else 1

    def spotter_snapshot(self):
        cars = {f["idx"]: f for f in self.field}
        n = max(cars) + 1 if cars else 1
        pct = [-1.0] * n
        pit = [False] * n
        surf = [3] * n
        pct[0] = self.pct
        for i, f in cars.items():
            pct[i] = f["pct"]
            pit[i] = f["pit_until"] is not None
            if f.get("stopped_until"):
                surf[i] = 0
        ev = getattr(self, "side_ev", None)
        clr = 1
        if ev is not None:
            clr = ev["side"] if abs(getattr(self, "side_off", 99)) < self.CAR_L + 0.6 else 1
        return {"clr": clr, "pct": pct, "pit": pit, "surface": surf, "my_idx": 0,
                "track_m": self.TRACK_M, "driving": not getattr(self, "spectate", False),
                "cam_idx": getattr(self, "cam_idx", 0), "replay": bool(getattr(self, "spectate", False))}

    def _sim_crash(self):
        """가짜 앞쪽 사고: 게임 시간 15~30분(약 2~4랩)에 한 번, 내 앞 700 m에 차 한 대가 20초 멈춤."""
        if self.sim_t < getattr(self, "next_crash", 600):
            return
        self.next_crash = self.sim_t + random.uniform(900, 1800)
        free = [f for f in self.field if f["pit_until"] is None and not f.get("stopped_until")]
        if free:                                   # 트랙이 길어 차가 드물어서, 한 대를 내 앞 700 m에 세움 (테스트용)
            f = random.choice(free)
            f["pct"] = (self.pct + 700.0 / self.TRACK_M) % 1.0
            f["stopped_until"] = self.sim_t + 20

    def _sim_incidents(self, dt):
        """가짜 인시던트: 평균 20분(게임 시간, 약 2랩 반)에 한 번 1x·2x·4x."""
        self.inc = getattr(self, "inc", 0)
        if random.random() < dt / 1200:
            self.inc += random.choice([1, 1, 2, 4])
        return self.inc

    def _sim_cars(self, me_pit):
        everyone = [(0, self.lap_completed, self.pct, me_pit, self.last_lap_time, self.last_lap_time)] + \
                   [(f["idx"], f["lap"], f["pct"], f["pit_until"] is not None, f.get("last"), f.get("best"))
                    for f in self.field]
        order = sorted(everyone, key=lambda c: -(c[1] + c[2]))
        out, count = {}, {}
        for i, lap, p, pit, lt, bt in order:              # 클래스별 순위
            cid = self.drivers[i]["class_id"]
            count[cid] = count.get(cid, 0) + 1
            stopped = i != 0 and any(f["idx"] == i and f.get("stopped_until") for f in self.field)
            out[i] = {"pct": p, "lap": lap, "est": p * self.LAP_S, "pit": pit, "class_pos": count[cid],
                      "last": lt, "best": bt, "surface": (1 if pit and i % 2 else 0) if pit else (0 if stopped else 3),
                      "opos": len(out) + 1, "lapc": lap, "tire": 0, "cflags": 0, "p2p": None,
                      "f2": (order[0][1] + order[0][2] - lap - p) * self.LAP_S}
        return out
