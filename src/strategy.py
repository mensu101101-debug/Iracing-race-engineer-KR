# -*- coding: utf-8 -*-
"""전략 계산: 남은 거리, 피트 횟수별 전략 비교·추천, 다음 피트 랩, 주유량, 어디서 아낄지."""
from i18n import _t, _f  # noqa: E402  (언어: 한국어/English)

import math

def lift_time_factor(zone):
    """리프트 1초당 잃는 시간(초) 추정.
    브레이킹 구간이 길수록(속도가 많이 떨어질수록) 일찍 떼도 손해가 적다.
    → 0.06 ~ 0.18 사이. 리프트앤코스트 랩 데이터가 쌓이면 보정할 값."""
    v, vmin = zone["speed"], zone["min_speed"]
    drop = max(0.0, min(1.0, (v - vmin) / v)) if v > 0 else 0.0
    return 0.18 - 0.12 * drop


def zone_name(i, zone, corners):
    best = None
    for c in corners or []:
        d = abs(c["pct"] - zone["pct"])
        if d < 0.015 and (best is None or d < best[0]):
            best = (d, c["name"])
    return best[1] if best else f"T{i + 1}"


def save_plan(zones, need_per_lap, full_rate_lps, corners=None, step_m=25, max_m=200):
    """랩당 need_per_lap 리터를 아끼려면 어느 브레이킹 구간 앞에서 몇 m 일찍 떼야 하는지."""
    if not zones or not full_rate_lps or need_per_lap <= 0:
        return None
    named = [dict(z, name=zone_name(i, z, corners), index=i) for i, z in enumerate(zones)]
    ranked = sorted(named, key=lift_time_factor)         # 손해가 적은 구간부터
    lift = {z["index"]: 0 for z in ranked}
    saved = lost = 0.0
    # 손해가 적은 구간부터 차례로 최대 max_m까지 → 드라이버가 기억할 코너 수를 줄임
    for z in ranked:
        while saved < need_per_lap and lift[z["index"]] < max_m:
            t = step_m / z["speed"]                           # 늘어나는 코스팅 시간
            saved += full_rate_lps * 0.85 * t                  # 코스팅 중에도 15%는 씀
            lost += lift_time_factor(z) * t
            lift[z["index"]] += step_m
        if saved >= need_per_lap:
            break
    picks = [dict(name=z["name"], pct=round(z["pct"] * 100, 1), meters=lift[z["index"]],
                  speed_kmh=round(z["speed"] * 3.6))
             for z in named if lift[z["index"]] > 0]
    return {"zones": picks, "saving_per_lap": round(saved, 3), "time_loss_per_lap": round(lost, 2),
            "enough": saved >= need_per_lap}


def time_per_liter_saved(zones, full_rate_lps, default=2.0):
    if not zones or not full_rate_lps:
        return default
    best = sorted(lift_time_factor(z) for z in zones)[:5]
    f = sum(best) / len(best)
    return f / (full_rate_lps * 0.85)


def remaining_laps(s, lap_time, buffer=0.15):
    """지금부터 체커까지 남은 거리 (랩 단위, 소수).
    시간제 레이스는 랩이 하나 더 생길지 애매할 때(buffer 랩 이내) 한 랩 더 있다고 보고 계산 (안전 쪽)."""
    pct = s["lap_dist_pct"] or 0.0
    if s.get("laps_remain") is not None:
        return max(s["laps_remain"] + (1.0 - pct), 0.0)
    if s.get("time_remain") is None or not lap_time:
        return None
    if s["time_remain"] <= 0:          # 시간 끝남 → 지금 랩이 마지막
        return max(1.0 - pct, 0.0)
    # 시간제 레이스: 시간이 끝난 뒤 지금 돌고 있는 랩을 마치면 체커
    return max(math.ceil(pct + s["time_remain"] / lap_time + buffer) - pct, 0.0)


def compute(s, avg, lap_time, tank, cfg, zones=None, full_rate=None, selected=None):
    """전략 옵션을 모두 계산하고 추천을 고른다."""
    out = {"ok": False}
    fuel = s["fuel"]
    if fuel is None or not avg:
        out["reason"] = _t('유효 랩이 아직 없어서 평균 소모량을 모름')
        return out
    pct = s["lap_dist_pct"] or 0.0
    lap = s["lap"] or 1
    out["laps_on_fuel"] = fuel / avg
    remain = remaining_laps(s, lap_time, cfg.get("timed_race_buffer_laps", 0.15))
    if remain is None:
        out["reason"] = _t('남은 레이스 거리를 모름')
        return out
    # 여유 연료: 기본 0.3랩, 남은 거리가 짧으면 그 10%까지만 (마지막 랩에 쓸데없이 피트 안 하게)
    margin_l = min(cfg["fuel_margin_laps"], max(remain * 0.1, 0.05)) * avg
    tank = tank or cfg["tank_l_fallback"]
    usable = tank - margin_l
    need_total = remain * avg + margin_l
    extra = need_total - fuel
    push_stops = 0 if extra <= 0 else math.ceil(extra / usable)
    final_lap = lap - 1 + round(pct + remain)
    tpl = time_per_liter_saved(zones, full_rate, cfg["save_seconds_per_liter_default"])

    options = []
    for k in range(push_stops, max(push_stops - 3, -1), -1):
        available = fuel + k * usable
        target = (available - margin_l) / remain if remain > 0 else avg
        target = min(target, avg) if k == push_stops else target
        saving = max(avg - target, 0.0)
        save_pct = saving / avg
        if save_pct > cfg["max_save_pct"]:
            continue
        total_add = max(remain * target + margin_l - fuel, 0.0)
        pit_time = k * cfg["pit_loss_s"] + total_add / cfg["refuel_rate_lps"]
        save_time = saving * remain * tpl
        risk = 0.0
        if save_pct > cfg["max_save_pct"] * 0.5:
            risk = cfg["risk_weight_s"] * (save_pct / cfg["max_save_pct"]) ** 2
        opt = {
            "key": f"stop{k}", "name": _f('{0} (피트 {1}회)', _t('세이브') if saving > 0.0005 else _t('풀푸시'), k),
            "stops": k, "target_per_lap": round(target, 3), "saving_per_lap": round(saving, 3),
            "save_pct": round(save_pct * 100, 1), "time_loss_s": round(pit_time + save_time, 1),
            "risk_penalty_s": round(risk, 1), "score": pit_time + save_time + risk,
        }
        opt.update(_pit_plan(fuel, pct, lap, remain, target, k, tank, margin_l, final_lap))
        options.append(opt)

    if not options:
        out["reason"] = _t('가능한 전략이 없음')
        return out
    best = min(options, key=lambda o: o["score"])
    # 차이가 작으면 덜 아끼는(더 안정적인) 쪽
    for o in sorted(options, key=lambda o: o["saving_per_lap"]):
        if o["score"] - best["score"] <= cfg["tie_seconds"]:
            best = o
            break
    for o in options:
        o["recommended"] = o is best
    chosen = next((o for o in options if o["key"] == selected), best)
    out.update({
        "ok": True, "remain_laps": round(remain, 2), "final_lap": final_lap, "options": options,
        "recommended": best["key"], "selected": chosen["key"], "plan": chosen,
        "need_total": round(need_total, 1), "tank": tank,
    })
    if chosen["saving_per_lap"] > 0:
        out["where_to_save"] = save_plan(zones, chosen["saving_per_lap"], full_rate, cfg.get("_corners"))
    return out


def _pit_plan(fuel, pct, lap, remain, target, stops, tank, margin_l, final_lap):
    """다음 피트 랩, 주유량, 스틴트 배분."""
    if stops == 0:
        return {"next_pit_lap": None, "fuel_to_add": 0.0, "stints": [final_lap - lap + 1]}
    reach = (fuel - margin_l) / target                # 지금부터 갈 수 있는 거리(랩)
    pit_lap = lap + math.floor(pct + reach) - 1        # 이 랩 끝에 피트
    pit_lap = max(pit_lap, lap)
    after = final_lap - pit_lap
    base, extra = divmod(after, stops)
    later = [base + (1 if i < extra else 0) for i in range(stops)]
    fuel_at_pit = fuel - (pit_lap - lap + 1 - pct) * target
    if stops == 1:
        add = later[0] * target + margin_l - fuel_at_pit
    else:
        add = tank - fuel_at_pit
    add = max(0.0, min(add, tank - max(fuel_at_pit, 0.0)))
    return {"next_pit_lap": pit_lap, "fuel_to_add": round(add, 1),
            "stints": [pit_lap - lap + 1] + later}
