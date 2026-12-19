# -*- coding: utf-8 -*-
"""실시간 간격 (Relative 방식).

결승선을 지날 때만 바뀌는 순위 간격(F2Time) 대신, 차마다 계속 들어오는
'트랙 위 위치(랩 %)'와 '그 위치까지 걸리는 예상 시간(EstTime)'으로 매 순간 간격을 계산한다.
  - 같은 클래스 순위 바로 앞/뒤 차와의 간격 (몇 랩 차이인지 포함)
  - 트랙 위에서 물리적으로 가까운 앞/뒤 차 (다른 클래스·랩다운 차 포함)"""


def _wrap(x, period):
    """x를 (-period/2, period/2] 범위로."""
    x = x % period
    return x - period if x > period / 2 else x


def _pair(cars, a, b, lap_time):
    """b가 a보다 트랙에서 몇 초 앞에 있는지(물리적 거리), 몇 랩 앞인지."""
    ca, cb = cars[a], cars[b]
    if ca.get("est") and cb.get("est") is not None and ca["est"] > 0:
        near = _wrap(cb["est"] - ca["est"], lap_time)        # 트랙 위 가까운 쪽 기준 시간 차
    else:                                                    # 예상 시간이 없으면(리플레이 등) 위치 × 랩타임
        near = _wrap((cb["pct"] - ca["pct"]) * lap_time, lap_time)
    pct_near = _wrap(cb["pct"] - ca["pct"], 1.0)
    laps = round((cb["lap"] + cb["pct"]) - (ca["lap"] + ca["pct"]) - pct_near)
    return near, laps


def live_gaps(s, meta, n_track=3, me=None):
    """me: 기준 차 (기본 = 내 차). 리플레이 · 관전에서는 카메라가 따라가는 차."""
    cars = s.get("cars") or {}
    me = meta.get("player_idx") if me is None else me
    drivers = meta.get("drivers") or {}
    if me is None or me not in cars:
        return None
    lap_time = drivers.get(me, {}).get("class_est_lap") or 0
    if not lap_time or lap_time <= 0:
        # 리플레이 파일 등에서 클래스 예상 랩타임이 0으로 올 때 → 실제 랩타임으로 대신
        cands = [c.get("best") or c.get("last") for c in cars.values() if (c.get("best") or c.get("last"))]
        mine = cars[me].get("best") or cars[me].get("last")
        lap_time = mine or (sorted(cands)[len(cands) // 2] if cands else 0)
    if not lap_time or lap_time <= 0:
        return None
    my_cls = drivers.get(me, {}).get("class_id")

    def info(i, near, laps):
        d = drivers.get(i, {})
        return {"name": d.get("name"), "car_number": d.get("car_number"),
                "same_class": d.get("class_id") == my_cls, "class_pos": cars[i]["class_pos"],
                "in_pit": cars[i]["pit"], "laps": laps,
                "irating": d.get("irating"), "lic": d.get("lic"), "class_color": d.get("class_color"),
                "class_short": d.get("class_short"),
                "last_lap_s": round(cars[i]["last"], 2) if cars[i].get("last") else None,
                "best_lap_s": round(cars[i]["best"], 2) if cars[i].get("best") else None,
                "idx": i}

    out = {"on_track_ahead": [], "on_track_behind": [], "ahead_in_class": None, "behind_in_class": None}

    # 트랙 위 물리적으로 가까운 차 (Relative 화면과 같은 기준)
    rel = []
    for i in cars:
        if i == me or drivers.get(i, {}).get("hidden"):
            continue
        near, laps = _pair(cars, me, i, lap_time)
        rel.append((near, i, laps))
    ahead = sorted([r for r in rel if r[0] > 0])[:n_track]
    behind = sorted([r for r in rel if r[0] <= 0], reverse=True)[:n_track]
    out["on_track_ahead"] = [dict(info(i, near, laps), gap_s=round(near, 1)) for near, i, laps in ahead]
    out["on_track_behind"] = [dict(info(i, near, laps), gap_s=round(-near, 1)) for near, i, laps in behind]

    out["me"] = dict(info(me, 0.0, 0), gap_s=0.0)

    # 같은 클래스 순위 바로 앞/뒤 (레이스 순위 경쟁 상대). 랩 차이까지 넣은 실제 시간 차
    my_pos = cars[me]["class_pos"]
    if my_pos and my_pos > 0:
        for i, c in cars.items():
            if i == me or drivers.get(i, {}).get("class_id") != my_cls or not c["class_pos"]:
                continue
            if c["class_pos"] in (my_pos - 1, my_pos + 1):
                near, laps = _pair(cars, me, i, lap_time)
                total = near + laps * lap_time                    # +면 그 차가 앞
                key = "ahead_in_class" if c["class_pos"] == my_pos - 1 else "behind_in_class"
                out[key] = dict(info(i, near, laps), gap_s=round(abs(total), 1))

    # 선두와의 차이 (백마커일 때 "나 몇 랩 뒤처졌어?")
    def leader_info(i):
        if i is None or i == me:
            return {"name": None, "is_me": True, "laps_down": 0, "behind_laps": 0.0, "gap_s": 0.0}
        prog_diff = (cars[i]["lap"] + cars[i]["pct"]) - (cars[me]["lap"] + cars[me]["pct"])
        near, laps = _pair(cars, me, i, lap_time)
        total = near + laps * lap_time                           # 선두가 몇 초 앞인지 (대략)
        d = drivers.get(i, {})
        return {"name": d.get("name"), "car_number": d.get("car_number"), "is_me": False, "idx": i,
                "last_lap_s": cars[i].get("last"), "best_lap_s": cars[i].get("best"),
                "laps_down": max(0, int(prog_diff // 1)),          # 선두에게 몇 번 따라잡혔나 = 몇 랩 다운
                "behind_laps": round(max(prog_diff, 0.0), 2),     # 소수 포함 (예: 1.4랩 뒤)
                "gap_s": round(max(total, 0.0), 1)}

    def progress(i):
        return cars[i]["lap"] + cars[i]["pct"]
    race_cars = [i for i in cars if not drivers.get(i, {}).get("hidden") and cars[i]["lap"] is not None]
    if race_cars:
        class_cars = [i for i in race_cars if drivers.get(i, {}).get("class_id") == my_cls]
        p1 = [i for i in class_cars if cars[i]["class_pos"] == 1]
        cls_leader = p1[0] if p1 else (max(class_cars, key=progress) if class_cars else None)
        out["class_leader"] = leader_info(cls_leader)
        out["overall_leader"] = leader_info(max(race_cars, key=progress))
        # 전체(모든 클래스) 순서에서 바로 앞/뒤 차 — "전체 클래스에서 앞차 몇 초?"
        order = sorted(race_cars, key=progress, reverse=True)
        if me in order:
            k = order.index(me)
            out["overall_pos"] = k + 1
            for key, j in (("overall_ahead", k - 1), ("overall_behind", k + 1)):
                if 0 <= j < len(order):
                    i = order[j]
                    near, laps = _pair(cars, me, i, lap_time)
                    total = near + laps * lap_time
                    out[key] = dict(info(i, near, laps), gap_s=round(abs(total), 1))
    return out
