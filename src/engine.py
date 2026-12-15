# -*- coding: utf-8 -*-
"""엔진: iRacing 읽기 → 연료 계산 → 전략 → 음성 알림. 오버레이와 AI가 여기 상태를 읽음."""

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


class Engine:
    def __init__(self, reader, cfg, voice):
        self.reader = reader
        self.cfg = cfg
        self.voice = voice
        self.fuel = FuelModel()
        self.lock = threading.Lock()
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

    def _load_corners(self):
        try:
            return json.loads(resource("corners.json").read_text(encoding="utf-8"))
        except Exception:
            return {}

    # ---------------------------------------------------------------- 루프
    def run(self, hz=10):
        while True:
            try:
                self.tick()
            except Exception as e:
                print(f"[엔진] 오류: {e}")
            time.sleep(1.0 / hz)

    def tick(self):
        if not self.reader.check_connection():
            with self.lock:
                self.connected = False
            time.sleep(1)
            return
        s = self.reader.snapshot()
        meta = self.reader.meta()
        self.fuel.set_car_track(meta.get("track"), meta.get("car"))
        if not s["driving"]:
            with self.lock:
                self.connected, self.state, self.meta = True, s, meta
            return
        saving = bool(self.result.get("ok") and self.result["plan"]["saving_per_lap"] > 0)
        finished = self.fuel.update(s, saving)
        live = None
        try:
            live = live_gaps(s, meta)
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
                if self.fuel.averages()["valid_count"] >= 3:     # 데이터가 적은 초반엔 조용히
                    self.voice.say(f"전략 변경: {best['name']}.")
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
        lap, pct = s["lap"], s["lap_dist_pct"]
        if not res.get("ok"):
            return
        plan = res["plan"]
        pit = plan["next_pit_lap"]

        # 피트 알림 3단계
        if pit is not None:
            if lap == pit - 2 and pct < 0.5:
                self._once(("pit2", pit), f"두 랩 뒤에 박스. {pit}랩 끝에 들어와.")
            if lap == pit and pct < 0.5:
                self._once(("pit0", pit), f"이번 랩 박스, 박스. 연료 {plan['fuel_to_add']:.0f}리터 넣을 거야.", urgent=True)
            if lap == pit and pct > 0.85:
                self._once(("pitlast", pit), "박스 박스 박스. 피트 입구 확인.", urgent=True)

        # 연료 부족 경고 (피트 계획이 없는데 연료가 모자랄 때)
        laps_on_fuel = res.get("laps_on_fuel") or 99
        short = laps_on_fuel + 0.05 < res["remain_laps"]
        if short and laps_on_fuel < 1.5 and (pit is None or pit > lap):
            self._once(("lowfuel", lap), "연료 위험해. 한 랩 반 남았어.", urgent=True)

        # 랩 끝날 때: 세이브 목표 확인
        if finished and finished["valid"] and plan["saving_per_lap"] > 0:
            used, target = finished["fuel_used"], plan["target_per_lap"]
            if used > target + 0.03:
                self.voice.say(f"목표보다 {used - target:.2f}리터 더 썼어. 리프트 조금 더.")
                self._fuel_ok_counter = 0
            else:
                self._fuel_ok_counter += 1
                if self._fuel_ok_counter % 3 == 1:
                    self.voice.say(f"연료 좋아. 지난 랩 {used:.2f}리터, 목표 {target:.2f}.")

    # ------------------------------------------------------------ 조작
    def set_strategy(self, key, announce=True):
        """'push'(풀푸시), 'save'(피트 1회 줄이는 세이브), 'stopN'(피트 N회), None(자동 추천)."""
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
                self.voice.say("그 전략은 지금 연료로는 불가능해.")
            return False
        self.selected = key
        self._called = {c for c in self._called if c[0] not in ("pit2", "pit0", "pitlast")}
        if not announce:
            return True
        if key is None:
            self.voice.say("전략 자동 추천으로 돌아갈게.")
        else:
            o = opts[key]
            extra = f" 랩당 {o['saving_per_lap']:.2f}리터 아껴야 해." if o["saving_per_lap"] > 0 else ""
            self.voice.say(f"{o['name']}로 간다.{extra}")
        return True

    def briefing(self):
        with self.lock:
            s, res, avgs = self.state, self.result, self.averages
        if not s or not s.get("driving"):
            self.voice.say("지금은 운전 중이 아니야.")
            return
        parts = []
        if s.get("fuel") is not None and res.get("laps_on_fuel"):
            parts.append(f"연료 {s['fuel']:.1f}리터, {res['laps_on_fuel']:.1f}랩 분량.")
        if res.get("ok"):
            p = res["plan"]
            parts.append(f"전략 {p['name']}.")
            if p["next_pit_lap"]:
                parts.append(f"다음 피트 {p['next_pit_lap']}랩, 주유 {p['fuel_to_add']:.0f}리터.")
            if p["saving_per_lap"] > 0:
                parts.append(f"목표 랩당 {p['target_per_lap']:.2f}리터.")
        live = self.live or {}
        a, b = live.get("ahead_in_class"), live.get("behind_in_class")
        if a is None and live.get("on_track_ahead"):
            a = live["on_track_ahead"][0]
        if b is None and live.get("on_track_behind"):
            b = live["on_track_behind"][0]
        tr = self.gap_trend() or {}
        if a:
            ch = tr.get("ahead_change_s")
            trend = "" if ch is None or abs(ch) < 0.1 else (" 줄어드는 중." if ch < 0 else " 벌어지는 중.")
            parts.append(f"앞차 {a['gap_s']}초.{trend}")
        if b:
            ch = tr.get("behind_change_s")
            trend = "" if ch is None or abs(ch) < 0.1 else (" 붙고 있어." if ch < 0 else " 멀어지는 중.")
            parts.append(f"뒤차 {b['gap_s']}초.{trend}")
        self.voice.say(" ".join(parts) or "아직 데이터가 부족해. 한두 랩만 더 돌자.")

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
        with self.lock:
            s, res, avgs, meta = self.state, self.result, self.averages, self.meta
        if not s:
            return {"connected": False}
        ctx = {
            "track": meta.get("track"), "car": meta.get("car"), "tank_l": meta.get("tank_l"),
            "session_type": s.get("session_type"), "driving": s.get("driving"),
            "lap": s.get("lap"), "lap_pct": round((s.get("lap_dist_pct") or 0) * 100),
            "position": s.get("position"), "class_position": s.get("class_position"),
            "time_remain_min": round((s.get("time_remain") or 0) / 60, 1),
            "fuel_l": round(s["fuel"], 2) if s.get("fuel") is not None else None,
            "live_gaps": self.live,          # 실시간(Relative 방식) 간격. gap_s = 초, laps = 몇 랩 앞(+)/뒤(-)
            "gap_trend": self.gap_trend(),   # 같은 클래스 앞/뒤차: 최근 30초 간격 변화. 음수 = 좁혀지는 중
            "track_trend": self.track_trend(),  # 트랙 위 바로 앞/뒤 차: 최근 30초 간격 변화
            "my_last_lap_s": round(s["lap_last_time"], 2) if s.get("lap_last_time") else None,
            "my_best_lap_s": round(s["lap_best_time"], 2) if s.get("lap_best_time") else None,
            "fuel_per_lap": {k: (round(v, 3) if isinstance(v, float) else v)
                             for k, v in avgs.items() if k in ("avg", "last5", "quali", "push", "valid_count", "avg_source")},
            "avg_lap_time": fmt_lap_time(self.fuel.lap_time_avg()),
            "recent_laps": [{"lap": l["lap"], "fuel_l": l["fuel_used"], "valid": l["valid"],
                             "time": fmt_lap_time(l.get("lap_time"))} for l in self.fuel.laps[-5:]],
            "sector_fuel_l": self.fuel.sector_fuel(meta.get("sectors")),
            "pit_loss_s_setting": self.cfg["pit_loss_s"],
            "strategy_selected_by_driver": self.selected,
        }
        if res.get("ok"):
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
        else:
            ctx["strategy_unavailable_reason"] = res.get("reason")
        return ctx

    def save_options_for(self, saving_per_lap):
        """AI가 '랩당 X리터 아끼려면?' 같은 걸 물을 때 쓰는 계산."""
        meta = self.meta
        corners = self.corners.get(meta.get("track") or "", [])
        return strat.save_plan(self.fuel.zones(), saving_per_lap, self.fuel.history.get("full_rate_lps"), corners)
