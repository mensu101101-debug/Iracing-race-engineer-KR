# -*- coding: utf-8 -*-
"""엔진: iRacing 읽기 → 연료 계산 → 전략 → 음성 알림. 오버레이와 AI가 여기 상태를 읽음."""
from i18n import _t, _f  # noqa: E402  (언어: 한국어/English)

import json
import threading
import time
from pathlib import Path

import strategy as strat
from fuel import FuelModel
from relative import live_gaps

from paths import resource


def fmt_lap_time(t):
    if not t:
        return "-"
    return f"{int(t // 60)}:{t % 60:04.1f}"


def incident_message(add, n, team_n=None, meta=None):
    """'인시던트 2개 늘었어, 지금 6개. 조심하자.' (한도가 가까우면 남은 개수)"""
    meta = meta or {}
    limit = meta.get("incident_limit")
    count = team_n if (meta.get("team_racing") and team_n is not None) else n
    who = _t('팀 ') if (meta.get("team_racing") and team_n is not None) else ""
    msg = _f('인시던트 {0}개 늘었어, 지금 {1}{2}개.', add, who, count)
    left = (limit - count) if limit else None
    if left is not None and left <= 0:
        return msg + _t(' 한도 넘었어. 페널티 확인해.')
    if left is not None and left <= 4:
        return msg + _f(' 한도까지 {0}개 남았어. 무리하지 마.', left)
    if add >= 4:
        return msg + _t(' 숨 한번 쉬고 다음 코너부터 깔끔하게.')
    return msg + _t(' 조심하자.')


class Engine:
    def __init__(self, reader, cfg, voice):
        self.reader = reader
        self.cfg = cfg
        self.voice = voice
        self.fuel = FuelModel()
        self.lock = threading.Lock()
        self.spotter = None
        self.state = None            # 마지막 텔레메트리
        self.meta = {}
        self.result = {"ok": False}  # 마지막 전략 계산
        self.averages = {}
        self.selected = None         # 사용자가 고른 전략 키 (None = 자동 추천)
        self.auto_key = None         # 자동 추천 중인 전략 (자주 바뀌지 않게 고정)
        self._switch_since = None
        self.connected = False
        self.last_said = ""
        self._called = set()         # 이미 한 알림 (중복 방지)
        self.live = None             # 실시간 간격 (Relative 방식)
        self.cover_force = None      # 가림막 수동 켜기/끄기 (가라지 상태가 바뀌면 자동으로 풀림)
        self._last_garage = None
        self._gap_hist = []          # (시각, 앞차 간격, 뒤차 간격) → 줄고 있는지 판단
        self._car_hist = {}          # 차 번호(idx)별 (시각, 트랙 위 간격) → 트랙 앞/뒤차 간격 변화
        self._fuel_ok_counter = 0
        self.corners = self._load_corners()
        # ---- 팀 모드
        self.team = None             # team.TeamNode (팀 창에서 방 만들기/참가하면 씀)
        self.team_view = None        # 팀원(운전자)이 보낸 마지막 데이터 {payload, at, name, frm}
        self._team_sent = 0.0
        self._was_driving = False
        self._team_called = set()
        from lapstats import LapStats
        self.lapstats = LapStats()   # 모든 차 랩타임 → 평균 랩타임

    def _load_corners(self):
        try:
            return json.loads(resource("corners.json").read_text(encoding="utf-8"))
        except Exception:
            return {}

    # ---------------------------------------------------------------- 루프
    SPOT_HZ = 30          # 스포터는 초당 30번 (옆 차는 늦으면 쓸모없음), 나머지 계산은 초당 10번

    def run(self, hz=10):
        import diag
        from spotter import SpotterTracker
        self.spot_tracker = SpotterTracker()
        every = max(1, round(self.SPOT_HZ / hz))
        n = 0
        while True:
            t0 = time.perf_counter()
            if n % every == 0:
                try:
                    self.tick()
                except Exception as e:
                    print(f"[엔진] 오류: {e}")
                ms = (time.perf_counter() - t0) * 1000
                if ms > 300 and self.connected:
                    diag.log(f"엔진 계산 느림 {ms:.0f}ms")
            n += 1
            self._spot()
            time.sleep(max(0.0, 1.0 / self.SPOT_HZ - (time.perf_counter() - t0)))

    def _spot(self):
        if not self.connected or not hasattr(self.reader, "spotter_snapshot"):
            self.spotter = None
            return
        try:
            sp = self.reader.spotter_snapshot()
            import ovcfg
            watch = bool(ovcfg.get(self.cfg, "spotter").get("show_spectating"))   # 보이기 탭 '관전 · 리플레이'
            self.spotter = self.spot_tracker.update(sp, (self.meta or {}).get("drivers"), watch=watch)
        except Exception as e:
            self.spotter = None
            if not getattr(self, "_spot_err", False):
                self._spot_err = True
                print(f"[스포터] {e}")

    def tick(self):
        if not self.reader.check_connection():
            with self.lock:
                self.connected = False
            time.sleep(1)
            return
        s = self.reader.snapshot()
        meta = self.reader.meta()
        if meta is not getattr(self, "_logged_meta", None):     # 세션 정보가 바뀌면 결과 저장
            self._logged_meta = meta
            try:
                import session_log
                session_log.record(meta)
            except Exception as e:
                print(f"[기록] {e}")
        self.fuel.set_car_track(meta.get("track"), meta.get("car"))
        self._track_laps(s, meta)
        if not s["driving"]:
            live = None                     # 리플레이 · 관전: 카메라가 따라가는 차 기준 Relative
            cam = s.get("cam_idx")
            if cam is not None and cam >= 0:
                try:
                    live = live_gaps(s, meta, n_track=8, me=cam)
                except Exception as e:
                    live = None
                    if not getattr(self, "_watch_err", False):
                        self._watch_err = True
                        print(f"[Relative] 관전 · 리플레이 간격 계산 오류: {e}")
                if live is None and not getattr(self, "_watch_none", False):
                    self._watch_none = True
                    d = (meta.get("drivers") or {}).get(cam) or {}
                    print(f"[Relative] 관전 · 리플레이: 카메라 차 {cam} 간격 없음 (트랙 위 {cam in (s.get('cars') or {})},"
                          f" 예상 랩 {d.get('class_est_lap')})")
            with self.lock:
                self.connected, self.state, self.meta = True, s, meta
                self.live = live
            self._was_driving = False
            self._team_callouts()
            return
        if not self._was_driving:
            self._was_driving = True
            self._take_over_from_team()
        self._hazard_callout(s, meta)
        saving = bool(self.result.get("ok") and self.result["plan"]["saving_per_lap"] > 0)
        finished = self.fuel.update(s, saving)
        live = None
        try:
            live = live_gaps(s, meta, n_track=8)
        except Exception as e:
            print(f"[간격] 계산 오류: {e}")
        if live:
            a, b = live.get("ahead_in_class"), live.get("behind_in_class")
            self._gap_hist.append((s["time"], a["gap_s"] if a else None, b["gap_s"] if b else None,
                                   a["car_number"] if a else None, b["car_number"] if b else None))
            self._gap_hist = [h for h in self._gap_hist if s["time"] - h[0] <= 120]
            for key in ("on_track_ahead", "on_track_behind"):
                for c in (live.get(key) or [])[:1]:
                    h = self._car_hist.setdefault(c["idx"], [])
                    h.append((s["time"], c["gap_s"]))
                    self._car_hist[c["idx"]] = [x for x in h if s["time"] - x[0] <= 120]
        avgs = self.fuel.averages()
        avgs["push"] = self.fuel.push_avg()
        avg = avgs["push"]
        cfg = dict(self.cfg, _corners=self.corners.get(meta.get("track") or "", []))
        res = strat.compute(s, avg, self.fuel.lap_time_avg(), meta.get("tank_l"), cfg,
                            zones=self.fuel.zones(), full_rate=self.fuel.history.get("full_rate_lps"),
                            selected=self.selected or self._sticky_auto(None))
        if res.get("ok") and self.selected is None:
            key = self._sticky_auto(res)
            if key != res["selected"]:
                res = strat.compute(s, avg, self.fuel.lap_time_avg(), meta.get("tank_l"), cfg,
                                    zones=self.fuel.zones(), full_rate=self.fuel.history.get("full_rate_lps"),
                                    selected=key)
        with self.lock:
            self.connected, self.state, self.meta = True, s, meta
            self.averages, self.result = avgs, res
            self.live = live
        self._callouts(s, res, finished)
        self._team_publish(s, meta, res, avgs, live)
        # 시뮬레이션: 엔지니어 계획대로 피트
        if hasattr(self.reader, "request_pit") and res.get("ok"):
            p = res["plan"]
            self.reader.set_target(p["target_per_lap"] if p["saving_per_lap"] > 0 else None)
            if p["next_pit_lap"] == s["lap"] and s["lap_dist_pct"] > 0.9:
                self.reader.request_pit(p["fuel_to_add"])

    def _sticky_auto(self, res):
        """자동 추천 전략을 고정해 두고, 불가능해지거나 확실히 나빠질 때만 바꾼다."""
        if res is None:
            return self.auto_key
        opts = {o["key"]: o for o in res["options"]}
        best = opts[res["recommended"]]
        cur = opts.get(self.auto_key)
        now = time.time()
        if self.auto_key is None:
            self.auto_key = best["key"]
        elif cur is None or cur["score"] > best["score"] + 2 * self.cfg["tie_seconds"]:
            # 바로 바꾸지 않고 몇 초 동안 계속 그럴 때만 바꿈 (계산이 오락가락하는 것 방지)
            if self._switch_since is None:
                self._switch_since = now
            elif now - self._switch_since >= self.cfg.get("strategy_switch_delay_s", 8):
                self.auto_key = best["key"]
                self._switch_since = None
                if (self.fuel.averages()["valid_count"] >= 3      # 데이터가 적은 초반엔 조용히
                        and self.cfg.get("voice_auto_strategy_change", False)):
                    self.voice.say(_f('전략 변경: {0}.', best['name']))
                self._called = {c for c in self._called if c[0] not in ("pit2", "pit0", "pitlast")}
        else:
            self._switch_since = None
        if self.auto_key not in opts:      # 지금 전략이 불가능하면 일단 추천으로 계산
            return best["key"]
        return self.auto_key

    # ------------------------------------------------------------ 음성 알림
    def _once(self, key, text, urgent=False):
        if key in self._called:
            return
        self._called.add(key)
        self.voice.say(text, urgent)

    def _callouts(self, s, res, finished):
        """자동으로 말하는 알림. 설정 창 '자동 음성' 탭에서 켠 것만 말함 (인시던트 말고는 기본 꺼짐)."""
        self._auto_briefing()
        self._incident_callout(s)
        lap, pct = s["lap"], s["lap_dist_pct"]
        if not res.get("ok"):
            return
        plan = res["plan"]
        pit = plan["next_pit_lap"]

        # 피트 알림 3단계
        if pit is not None and self.cfg.get("voice_auto_pit", False):
            if lap == pit - 2 and pct < 0.5:
                self._once(("pit2", pit), _f('두 랩 뒤에 박스. {0}랩 끝에 들어와.', pit))
            if lap == pit and pct < 0.5:
                self._once(("pit0", pit), _f('이번 랩 박스, 박스. 연료 {0:.0f}리터 넣을 거야.', plan['fuel_to_add']), urgent=True)
            if lap == pit and pct > 0.85:
                self._once(("pitlast", pit), _t('박스 박스 박스. 피트 입구 확인.'), urgent=True)

        # 연료 부족 경고 (피트 계획이 없는데 연료가 모자랄 때)
        laps_on_fuel = res.get("laps_on_fuel") or 99
        short = laps_on_fuel + 0.05 < res["remain_laps"]
        if (short and laps_on_fuel < 1.5 and (pit is None or pit > lap)
                and self.cfg.get("voice_auto_low_fuel", False)):
            self._once(("lowfuel", lap), _t('연료 위험해. 한 랩 반 남았어.'), urgent=True)

        # 랩 끝날 때: 세이브 목표 확인
        if (finished and finished["valid"] and plan["saving_per_lap"] > 0
                and self.cfg.get("voice_auto_save_feedback", False)):
            used, target = finished["fuel_used"], plan["target_per_lap"]
            if used > target + 0.03:
                self.voice.say(_f('목표보다 {0:.2f}리터 더 썼어. 리프트 조금 더.', used - target))
                self._fuel_ok_counter = 0
            else:
                self._fuel_ok_counter += 1
                if self._fuel_ok_counter % 3 == 1:
                    self.voice.say(_f('연료 좋아. 지난 랩 {0:.2f}리터, 목표 {1:.2f}.', used, target))

    def _hazard_callout(self, s, meta):
        """앞쪽 사고 (멈춘 차·트랙 밖 차·옐로 플래그)를 바로 알려 줌. 설정에서 끌 수 있음."""
        if not hasattr(self, "hazard"):
            from hazard import HazardWatch
            self.hazard = HazardWatch()
        try:
            msgs = self.hazard.check(s, meta, meta.get("player_idx"))
        except Exception as e:
            print(f"[사고 감지] {e}")
            return
        if msgs and self.cfg.get("voice_auto_incident_ahead", True):
            for m in msgs:
                self.voice.say(m, urgent=True)

    def damage_report(self, s=None):
        """데미지 정보 + 페이스가 얼마나 떨어졌는지."""
        from hazard import damage_info
        s = s or self.state or {}
        d = damage_info(s)
        last = s.get("lap_last_time")
        avg = self.fuel.lap_time_avg()
        d["pace_note"] = None
        if last and avg and last > 0 and last - avg > 1.0:
            d["pace_note"] = _f('지난 랩이 평균보다 {0:.1f}초 느려.', last - avg)
        return d

    INC_SETTLE_S = 2.5          # 인시던트가 연달아 붙는 경우(1x → 2x → 4x) 다 붙은 뒤 한 번만 말함

    def _incident_callout(self, s):
        """인시던트가 늘면 짧게 '조심하자'. 한도가 가까우면 남은 개수도."""
        n = s.get("incidents")
        if n is None:
            return
        key = (s.get("session_num"), (self.meta or {}).get("subsession_id"))
        now = time.time()
        if getattr(self, "_inc_key", None) != key or n < getattr(self, "_inc_said", 0):
            self._inc_key, self._inc_said, self._inc_seen, self._inc_at = key, n, n, now   # 새 세션: 지금 값부터
            return
        if n != self._inc_seen:
            self._inc_seen, self._inc_at = n, now
            return
        if n <= self._inc_said or now - self._inc_at < self.INC_SETTLE_S:
            return
        add, self._inc_said = n - self._inc_said, n
        if not self.cfg.get("voice_auto_incidents", True):
            return
        msg = incident_message(add, n, s.get("team_incidents"), self.meta or {})
        try:
            from hazard import damage_info
            d = damage_info(s)
            level = 2 if d["mandatory_repair"] else (1 if d["optional_repair"] else 0)
            if level > getattr(self, "_dmg_level", 0):        # 새로 생겼거나 더 심해졌을 때만
                msg += _t(' 필수 수리 떴어.') if level == 2 else _t(' 데미지 있어.')
            self._dmg_level = level
        except Exception:
            pass
        self.voice.say(msg)

    def _auto_briefing(self):
        """정기 브리핑: 설정한 초마다 브리핑 (0이면 끔)."""
        every = float(self.cfg.get("voice_auto_briefing_s", 0) or 0)
        if every <= 0:
            self._next_briefing = None
            return
        now = time.time()
        if getattr(self, "_next_briefing", None) is None:
            self._next_briefing = now + every
        elif now >= self._next_briefing:
            self._next_briefing = now + every
            self.briefing()

    # ------------------------------------------------------------ 조작
    def set_strategy(self, key, announce=True):
        """'push'(풀푸시), 'save'(피트 1회 줄이는 세이브), 'stopN'(피트 N회), None(자동 추천).
        내가 운전 중이 아니고 팀원이 운전 중이면 → 그 운전자에게 지시를 보냄."""
        v = self.view()
        if v["source"] == "team":
            return self._team_strategy(key, v, announce)
        with self.lock:
            options = self.result.get("options", []) if self.result.get("ok") else []
        opts = {o["key"]: o for o in options}
        if key == "push" and options:
            key = max(options, key=lambda o: o["stops"])["key"]
        elif key == "save" and options:
            most = max(o["stops"] for o in options)
            fewer = [o for o in options if o["stops"] == most - 1]
            key = fewer[0]["key"] if fewer else "none"
        if key is not None and key not in opts:
            if announce:
                self.voice.say(_t('그 전략은 지금 연료로는 불가능해.'))
            return False
        self.selected = key
        self._called = {c for c in self._called if c[0] not in ("pit2", "pit0", "pitlast")}
        if not announce:
            return True
        if key is None:
            self.voice.say(_t('전략 자동 추천으로 돌아갈게.'))
        else:
            o = opts[key]
            extra = _f(' 랩당 {0:.2f}리터 아껴야 해.', o['saving_per_lap']) if o["saving_per_lap"] >= 0.005 else ""
            self.voice.say(_f('{0}로 간다.{1}', o['name'], extra))
        return True

    def briefing(self):
        v = self.view()
        s, res, live = v["state"], v["result"], v["live"] or {}
        if not v["source"]:
            self.voice.say(_t('지금은 운전 중이 아니야.') + (_t(' 팀원 데이터도 아직 없어.') if self.team_on() else ""))
            return
        parts = []
        if v["source"] == "team":
            parts.append(_f('{0} 주행 중, {1}랩.', v['driver'], s.get('lap')))
        if s.get("fuel") is not None and res.get("laps_on_fuel"):
            parts.append(_f('연료 {0:.1f}리터, {1:.1f}랩 분량.', s['fuel'], res['laps_on_fuel']))
        if res.get("ok"):
            p = res["plan"]
            parts.append(_f('전략 {0}.', p['name']))
            if p["next_pit_lap"]:
                after = p["next_pit_lap"] - (s.get("lap") or 0)
                when = _t('이번 랩 끝') if after <= 0 else _f('{0}랩 뒤, {1}랩 끝', after, p['next_pit_lap'])
                parts.append(_f('다음 피트 {0}. 주유 {1:.0f}리터.', when, p['fuel_to_add']))
            if p["saving_per_lap"] > 0:
                parts.append(_f('목표 랩당 {0:.2f}리터.', p['target_per_lap']))
        a, b = live.get("ahead_in_class"), live.get("behind_in_class")
        if a is None and live.get("on_track_ahead"):
            a = live["on_track_ahead"][0]
        if b is None and live.get("on_track_behind"):
            b = live["on_track_behind"][0]
        tr = (self.gap_trend() if v["source"] == "local" else v["gap_trend"]) or {}
        if a:
            ch = tr.get("ahead_change_s")
            trend = "" if ch is None or abs(ch) < 0.1 else (_t(' 줄어드는 중.') if ch < 0 else _t(' 벌어지는 중.'))
            parts.append(_f('앞차 {0}초.{1}', a['gap_s'], trend))
        if b:
            ch = tr.get("behind_change_s")
            trend = "" if ch is None or abs(ch) < 0.1 else (_t(' 붙고 있어.') if ch < 0 else _t(' 멀어지는 중.'))
            parts.append(_f('뒤차 {0}초.{1}', b['gap_s'], trend))
        self.voice.say(" ".join(parts) or _t('아직 데이터가 부족해. 한두 랩만 더 돌자.'))

    def gap_trend(self, seconds=30):
        """최근 seconds초 동안 앞차/뒤차 간격이 얼마나 변했는지 (+면 벌어짐, -면 좁혀짐). 상대가 바뀌면 계산 안 함."""
        if len(self._gap_hist) < 2:
            return None
        now = self._gap_hist[-1]
        old = next((h for h in self._gap_hist if now[0] - h[0] <= seconds), None)
        if old is None or now[0] - old[0] < 5:
            return None
        out = {"over_seconds": round(now[0] - old[0])}
        if now[1] is not None and old[1] is not None and now[3] == old[3]:
            out["ahead_change_s"] = round(now[1] - old[1], 2)
        if now[2] is not None and old[2] is not None and now[4] == old[4]:
            out["behind_change_s"] = round(now[2] - old[2], 2)
        return out

    def track_trend(self, seconds=30):
        """트랙 위 바로 앞/뒤 차와의 간격이 최근 seconds초 동안 얼마나 변했는지 (-면 좁혀짐)."""
        out = {}
        live = self.live or {}
        for key, name in (("on_track_ahead", "ahead"), ("on_track_behind", "behind")):
            cars = live.get(key) or []
            if not cars:
                continue
            h = self._car_hist.get(cars[0]["idx"], [])
            if len(h) < 2:
                continue
            old = next((x for x in h if h[-1][0] - x[0] <= seconds), None)
            if old and h[-1][0] - old[0] >= 5:
                out[f"{name}_change_s"] = round(h[-1][1] - old[1], 2)
                out[f"{name}_over_seconds"] = round(h[-1][0] - old[0])
        return out or None

    # ------------------------------------------------------- 셋업 가림막
    def cover_show(self):
        """OBS 가림막을 지금 보여야 하는지."""
        c = self.cfg
        with self.lock:
            s, connected = self.state, self.connected
        garage = bool(connected and s and s.get("garage"))
        if garage != self._last_garage:           # 셋업 화면이 열리거나 닫히면 수동 설정은 풀림
            self._last_garage = garage
            self.cover_force = None
        if self.cover_force is not None:
            return self.cover_force
        if not c.get("cover_enabled", True):
            return False
        mode = c.get("cover_mode", "auto")
        return True if mode == "always" else (garage if mode == "auto" else False)

    def toggle_cover(self):
        """단축키·메뉴로 가림막 직접 켜기/끄기 (셋업 화면이 열리거나 닫히면 다시 자동으로)."""
        self.cover_force = not self.cover_show()
        print(f"[가림막] 수동 {'켬' if self.cover_force else '끔'}")
        return self.cover_force

    # ------------------------------------------------------- AI용 요약
    def context(self):
        """AI 엔지니어에게 넘길 지금 상황 (JSON으로 변환 가능한 dict)."""
        v = self.view()
        s, res, avgs, meta = v["state"], v["result"], v["averages"], v["meta"]
        if not s:
            return {"connected": False, "team": self.team_info()}
        team_src = v["source"] == "team"
        ctx = {
            "data_source": (_t('팀원 ') + v["driver"] + _t('의 차 데이터 (내가 아니라 팀원이 운전 중)')) if team_src
                           else (_t('내 차 (내가 운전 중)') if v["source"] == "local" else _t('운전 중 아님')),
            "team": self.team_info(),
            "track": meta.get("track"), "car": meta.get("car"), "tank_l": meta.get("tank_l"),
            "session_type": s.get("session_type"), "driving": s.get("driving"),
            "driver": v["driver"],
            "lap": s.get("lap"), "lap_pct": round((s.get("lap_dist_pct") or 0) * 100),
            "position": s.get("position"), "class_position": s.get("class_position"),
            "time_remain_min": round((s.get("time_remain") or 0) / 60, 1),
            "fuel_l": round(s["fuel"], 2) if s.get("fuel") is not None else None,
            "damage": self.damage_report(s) if v["source"] == "local" else None,
            "incidents": {"mine": s.get("incidents"), "team": s.get("team_incidents") if meta.get("team_racing") else None,
                          "limit": meta.get("incident_limit")},
            "live_gaps": self._live_with_pace(v["live"], meta),   # 실시간 간격 + 각 차 페이스(avg5_s)
            "gap_trend": v["gap_trend"],     # 같은 클래스 앞/뒤차: 최근 30초 간격 변화. 음수 = 좁혀지는 중
            "track_trend": v["track_trend"],  # 트랙 위 바로 앞/뒤 차: 최근 30초 간격 변화
            "my_pace": self.my_pace(s, meta) if v["source"] == "local" else None,   # 나 = 드라이버
            "_field_pace": self.field_pace(meta),     # 빠른 대답용 (AI에겐 안 보냄)
            "fuel_per_lap": {k: (round(v, 3) if isinstance(v, float) else v)
                             for k, v in avgs.items() if k in ("avg", "last5", "quali", "push", "valid_count", "avg_source", "avg_live")},
            "avg_lap_time": fmt_lap_time(self.fuel.lap_time_avg()),
            "recent_laps": [{"lap": l["lap"], "fuel_l": l["fuel_used"], "valid": l["valid"],
                             "time": fmt_lap_time(l.get("lap_time")),
                             **({"driver": l["driver"]} if l.get("driver") else {})} for l in self.fuel.laps[-5:]],
            "sector_fuel_l": self.fuel.sector_fuel(meta.get("sectors")),
            "pit_loss_s_setting": self.cfg["pit_loss_s"],
            "strategy_selected_by_driver": v["selected"],
        }
        # 평균 랩타임 (이 세션, 프로그램이 본 랩만)
        try:
            pace = self.lapstats.summary(meta)
            if pace:
                ctx["lap_stats_this_session"] = pace
        except Exception:
            pass
        # 세션 결과: 이번 이벤트(연습·퀄리·레이스) + 예전에 같은 트랙·차로 달린 이벤트
        if meta.get("session_results"):
            ctx["results_this_event"] = meta["session_results"]
        try:
            import session_log
            prev = session_log.previous_events(meta.get("track"), meta.get("car"), meta.get("subsession_id"))
            if prev:
                ctx["previous_events"] = [{"date": e["date"], "sessions": e.get("sessions"),
                                           "pace": [{k: p.get(k) for k in ("type", "my_class", "by_class_avg_s")}
                                                    for p in e.get("pace", [])]} for e in prev]
        except Exception:
            pass
        if res.get("ok"):
            p = res["plan"]
            if p.get("next_pit_lap") is not None and s.get("lap") is not None:
                ctx["next_pit"] = {"at_end_of_lap": p["next_pit_lap"],          # 몇 번째 랩 끝에
                                   "laps_after_this_lap": max(0, p["next_pit_lap"] - s["lap"]),  # 몇 랩 뒤에
                                   "fuel_to_add_l": p.get("fuel_to_add")}
            else:
                ctx["next_pit"] = None
            ctx["strategy"] = {
                "remain_laps": res["remain_laps"], "final_lap": res["final_lap"],
                "recommended": res["recommended"], "current": res["selected"],
                "options": [{k: o[k] for k in ("key", "name", "stops", "target_per_lap", "saving_per_lap",
                                               "save_pct", "time_loss_s", "risk_penalty_s",
                                               "next_pit_lap", "fuel_to_add", "stints")}
                            for o in res["options"]],
                "where_to_save": res.get("where_to_save"),
            }
            ctx["braking_zone_count"] = len(self.fuel.zones())   # 자세한 건 plan_fuel_saving 도구로
            if team_src:
                ctx["strategy_note"] = _t('set_strategy를 쓰면 운전 중인 팀원 PC로 지시가 전달됨')
        else:
            ctx["strategy_unavailable_reason"] = res.get("reason")
        return ctx

    # ------------------------------------------------------- 다른 차 페이스
    def _live_with_pace(self, live, meta):
        """간격 정보의 각 차에 최근 5랩 평균(avg5_s)을 붙임 (원본은 안 바꿈)."""
        if not live:
            return live
        import copy
        live = copy.deepcopy(live)

        def add(c):
            if isinstance(c, dict) and c.get("idx") is not None:
                p = self.lapstats.car_pace(c["idx"])
                if p:
                    c["avg5_s"] = p["avg5_s"]
                    c["best_lap_s"] = min(x for x in (c.get("best_lap_s"), p["best_s"]) if x) if (
                        c.get("best_lap_s") or p["best_s"]) else None
        for k, val in live.items():
            if isinstance(val, list):
                for c in val:
                    add(c)
            else:
                add(val)
        return live

    def my_pace(self, s, meta):
        """나(드라이버)의 페이스 — 다른 차와 섞이지 않게 따로."""
        me = meta.get("player_idx")
        p = self.lapstats.car_pace(me) if me is not None else None
        laps = [l for l in self.fuel.laps if l.get("valid") and l.get("lap_time")]
        own = [l["lap_time"] for l in laps[-5:]]
        out = {"last_s": s.get("lap_last_time") if (s.get("lap_last_time") or 0) > 0 else None,
               "best_s": s.get("lap_best_time") if (s.get("lap_best_time") or 0) > 0 else None,
               "avg5_s": round(sum(own) / len(own), 3) if own else (p or {}).get("avg5_s")}
        if p:
            out["last_s"] = out["last_s"] or p["last_s"]
            out["best_s"] = out["best_s"] or p["best_s"]
        cands = [x for x in [out["best_s"]] + own + ([p["best_s"]] if p else []) if x]
        if cands:
            out["best_s"] = min(cands)                     # 베스트는 내가 본 랩 중 가장 빠른 것
        return {k: (round(v, 3) if isinstance(v, float) else v) for k, v in out.items()}

    def field_pace(self, meta):
        """모든 차 페이스 (번호로 물어볼 때 — 빠른 대답용, AI에겐 안 보냄)."""
        drivers = meta.get("drivers") or {}
        me = meta.get("player_idx")
        out = []
        for i, d in drivers.items():
            if d.get("hidden") or i == me:
                continue
            p = self.lapstats.car_pace(i)
            if not p:
                continue
            out.append(dict(p, idx=i, name=d.get("name"), num=str(d.get("car_number") or ""),
                            cls=d.get("class_short")))
        return out

    # ------------------------------------------------------- 평균 랩타임 · 결과 저장
    def _track_laps(self, s, meta):
        key = (s.get("session_num"), meta.get("track"), s.get("session_type"))
        ls = self.lapstats
        if ls.key is not None and key != ls.key and ls.laps:
            # 세션이 바뀜 (연습 → 퀄리 → 레이스) → 끝난 세션의 평균 랩타임 자동 저장
            self._save_pace(meta, ls.key, manual=False)
        try:
            ls.update(s, meta)
        except Exception as e:
            print(f"[랩 기록] {e}")

    def _save_pace(self, meta, key, manual):
        import session_log
        pace = self.lapstats.summary(meta)
        session = {"num": key[0], "type": key[2]} if key else None
        ok = session_log.record(meta, pace=pace, session=session, manual=manual)
        if ok:
            print(f"[기록] {'수동' if manual else '자동'} 저장: {session} 평균 랩타임 "
                  f"{(pace or {}).get('my_class', {}) and pace['my_class'].get('drivers')}명")
        return ok

    def save_results(self):
        """'레이스 결과 저장' 버튼: 지금 세션 결과 + 모든 차 평균 랩타임을 파일에 저장."""
        with self.lock:
            meta = self.meta
        if not meta:
            self.voice.say(_t('iRacing에 연결돼 있을 때 저장할 수 있어.'))
            return False
        ok = self._save_pace(meta, self.lapstats.key, manual=True)
        n = len(self.lapstats.laps)
        if ok:
            self.voice.say(_f('결과 저장했어. 차 {0}대 랩타임 기록.', n) if n else _t('결과 저장했어.'))
        else:
            self.voice.say(_t('저장할 결과가 아직 없어.'))
        return ok

    # ------------------------------------------------------- 팀 모드
    TEAM_FRESH_S = 6.0

    def team_on(self):
        return bool(self.team and self.team.role in ("host", "member"))

    def team_info(self):
        if not self.team_on():
            return None
        snap = self.team.snapshot()
        tv = self.team_view
        driving_id = tv["frm"] if tv and time.time() - tv["at"] < self.TEAM_FRESH_S else None
        with self.lock:
            me_driving = bool(self.state and self.state.get("driving"))
        return {"room": snap["room"], "i_am_host": snap["role"] == "host",
                "members": [{"name": m["name"], "host": m["id"] == snap["host_id"], "me": m["id"] == snap["me"],
                             "driving": (m["id"] == snap["me"] and me_driving) or m["id"] == driving_id}
                            for m in snap["members"]]}

    def view(self):
        """화면·AI·브리핑이 볼 데이터. 내가 운전 중이면 내 것, 아니면 팀원(운전자)이 보낸 것."""
        with self.lock:
            s, res, avgs, meta, live, sel = (self.state, self.result, dict(self.averages), self.meta,
                                             self.live, self.selected)
            connected = self.connected
        if connected and s and s.get("driving"):
            return {"source": "local", "state": s, "result": res, "averages": avgs, "meta": meta, "live": live,
                    "selected": sel, "driver": None, "gap_trend": self.gap_trend(), "track_trend": self.track_trend(),
                    "age": 0.0, "connected": True}
        tv = self.team_view
        if self.team_on() and tv and time.time() - tv["at"] < self.TEAM_FRESH_S:
            p = tv["payload"]
            m = dict(meta or {})
            m.update(p.get("meta") or {})
            return {"source": "team", "state": p["state"], "result": p["result"], "averages": p["averages"],
                    "meta": m, "live": p.get("live"), "selected": p.get("selected"), "driver": tv["name"],
                    "gap_trend": p.get("gap_trend"), "track_trend": p.get("track_trend"),
                    "age": time.time() - tv["at"], "connected": True}
        return {"source": None, "state": s, "result": res, "averages": avgs, "meta": meta, "live": live,
                "selected": sel, "driver": None, "gap_trend": None, "track_trend": None, "age": None,
                "connected": connected}

    def _team_publish(self, s, meta, res, avgs, live):
        """운전 중일 때: 0.5초마다 내 데이터를 팀에 보냄 + 기록된 랩도 보냄."""
        if not self.team_on():
            self.fuel.recorded.clear()
            return
        while self.fuel.recorded:
            lap = self.fuel.recorded.pop(0)
            self.team.send({"t": "lap", "lap": dict(lap, track=self.fuel.track, car=self.fuel.car,
                                                     driver=self.team.name)})
        now = time.time()
        if now - self._team_sent < 0.5:
            return
        self._team_sent = now
        state = {k: v for k, v in s.items() if k not in ("cars",)}
        payload = {
            "state": state, "result": res,
            "averages": {k: v for k, v in avgs.items()},
            "meta": {k: meta.get(k) for k in ("track", "car", "tank_l", "sectors", "track_length_m")},
            "live": live, "selected": self.selected,
            "gap_trend": self.gap_trend(), "track_trend": self.track_trend(),
        }
        self.team.send({"t": "data", "payload": payload})

    def on_team_message(self, msg):
        """팀원에게서 온 메시지 (TeamNode가 호출)."""
        t = msg.get("t")
        with self.lock:
            me_driving = bool(self.state and self.state.get("driving"))
        if t == "data":
            if not me_driving:
                self.team_view = {"payload": msg["payload"], "at": time.time(),
                                  "name": msg.get("frm_name") or _t('팀원'), "frm": msg.get("frm")}
        elif t == "lap":
            lap = msg.get("lap") or {}
            if self.fuel.track is None and lap.get("track"):
                self.fuel.set_car_track(lap.get("track"), lap.get("car"))
            if self.fuel.add_remote_lap(lap):
                print(f"[팀] {lap.get('driver')} 랩 {lap.get('lap')} 기록 받음 ({lap.get('fuel_used')} L)")
        elif t == "cmd":
            if not me_driving:
                return
            if "strategy" in msg:
                key = msg["strategy"]
                if not self.cfg.get("voice_team_orders", False):
                    self.set_strategy(key, announce=False)
                    print(f"[팀] {msg.get('frm_name')} 지시로 전략 변경: {key or '자동'} (음성 알림 꺼짐)")
                    return
                ok = self.set_strategy(key, announce=False)
                who = msg.get("frm_name") or _t('팀원')
                if not ok:
                    self.voice.say(_f('{0} 지시가 왔는데, 그 전략은 지금 연료로는 불가능해.', who))
                    return
                with self.lock:
                    res = self.result
                name = _t('자동 추천') if key is None else (res.get("plan", {}).get("name") if res.get("ok") else key)
                extra = ""
                if res.get("ok") and key is not None and res["plan"]["saving_per_lap"] > 0:
                    extra = _f(' 랩당 {0:.2f}리터 아껴.', res['plan']['saving_per_lap'])
                self.voice.say(_f('팀 지시, {0}. {1}로 간다.{2}', who, name, extra), True)

    def _team_strategy(self, key, v, announce):
        res = v["result"] or {}
        options = res.get("options", []) if res.get("ok") else []
        opts = {o["key"]: o for o in options}
        if key == "push" and options:
            key = max(options, key=lambda o: o["stops"])["key"]
        elif key == "save" and options:
            most = max(o["stops"] for o in options)
            fewer = [o for o in options if o["stops"] == most - 1]
            key = fewer[0]["key"] if fewer else "none"
        if key is not None and key not in opts:
            if announce:
                self.voice.say(_t('그 전략은 지금 연료로는 불가능해.'))
            return False
        self.team.send({"t": "cmd", "strategy": key})
        if announce:
            name = _t('자동 추천') if key is None else opts[key]["name"]
            self.voice.say(_f('{0}한테 {1} 지시 보냈어.', v['driver'], name))
        return True

    def _take_over_from_team(self):
        """드라이버 교대: 내가 운전을 시작하면 팀원이 쓰던 전략을 이어받음."""
        tv = self.team_view
        if not (self.team_on() and tv and time.time() - tv["at"] < 180):
            return
        self.selected = tv["payload"].get("selected")
        self._called = set()
        self.team_view = None
        print(f"[팀] 교대: {tv['name']}의 전략 이어받음 ({self.selected or '자동'})")

    def _team_callouts(self):
        """내가 안 달리는 중: 팀 운전자의 피트가 다가오면 알려 줌 (교대 준비)."""
        if not self.cfg.get("team_callouts", False):
            return
        v = self.view()
        if v["source"] != "team" or not (v["result"] or {}).get("ok"):
            return
        s, p = v["state"], v["result"]["plan"]
        pit, lap, pct = p.get("next_pit_lap"), s.get("lap"), s.get("lap_dist_pct") or 0
        if pit is None or lap is None:
            return
        key = None
        if lap == pit - 2 and pct < 0.5:
            key, text = ("pit2", pit), _f('팀 알림. {0} 두 랩 뒤 피트. 교대 준비해.', v['driver'])
        elif lap == pit and pct < 0.5:
            key, text = ("pit0", pit), _f('팀 알림. {0} 이번 랩 피트 들어와.', v['driver'])
        if key and key not in self._team_called:
            self._team_called.add(key)
            self.voice.say(text)

    def save_options_for(self, saving_per_lap):
        """AI가 '랩당 X리터 아끼려면?' 같은 걸 물을 때 쓰는 계산."""
        meta = self.meta
        corners = self.corners.get(meta.get("track") or "", [])
        return strat.save_plan(self.fuel.zones(), saving_per_lap, self.fuel.history.get("full_rate_lps"), corners)
