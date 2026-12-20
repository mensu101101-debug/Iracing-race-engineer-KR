# -*- coding: utf-8 -*-
"""스탠딩 데이터 만들기 (화면은 standings_window.py).
- 클래스별 순위표 + 클래스 헤더 (이름 · 대수 · SOF · 베스트 랩)
- 차마다 기록: 랩타임(5랩 · 10랩 평균), 피트레인 · 피트박스 시간, 스틴트 랩
- iRating 예상 변화: 지금 순위대로 끝나면 몇 점 오르내리는지 (커뮤니티에서 쓰는 iRacing 공식 근사)"""
from i18n import _t, _f  # noqa: E402  (언어: 한국어/English)

import math

BR1 = 1600 / math.log(2)
MODEL = None                 # iRating 예상 공식 숫자 (설정 창에서 맞추면 바뀜, irlog.load_model)


def ir_changes(rows):
    """rows: [(key, irating, 순위 1부터)] — 같은 클래스 차들. → {key: 예상 변화(정수)}
    iRacing 공식 근사 (iRating 계산기들이 쓰는 식): 기대 점수 vs 실제 순위."""
    rows = [(k, r if r and r > 0 else 1350, p) for k, r, p in rows if p and p > 0]
    n = len(rows)
    if n < 2:
        return {}

    def chance(a, b):
        ea, eb = math.exp(-a / BR1), math.exp(-b / BR1)
        return ((1 - ea) * eb) / ((1 - eb) * ea + (1 - ea) * eb)

    out = {}
    for k, r, p in rows:
        expected = sum(chance(r, o) for _, o, _ in rows) - 0.5
        fudge = ((n / 2) - p) / 100
        out[k] = round((n - p - expected - fudge) * 200 / n)
    return out


def _avg(xs):
    xs = [x for x in xs if x]
    return sum(xs) / len(xs) if xs else None


class History:
    """차마다 랩타임 · 피트 기록 (화면 새로고침마다 update)."""

    def __init__(self):
        self.cars = {}
        self.session = None

    def update(self, s, meta):
        key = (s.get("session_num"), meta.get("subsession_id"))
        if key != self.session:
            self.session, self.cars = key, {}
        t = s.get("session_time") or 0.0
        for i, c in (s.get("cars") or {}).items():
            h = self.cars.setdefault(i, {"laps": [], "last_seen_last": None, "last_lap_no": None, "pit_in_t": None,
                                         "pit_lane_s": None, "box_in_t": None, "box_s": None,
                                         "stint_start_lap": c.get("lap") or 0, "was_pit": False})
            lap_no = c.get("lapc") if c.get("lapc") is not None else c.get("lap")
            if c.get("last") and lap_no != h["last_lap_no"]:
                if h["last_lap_no"] is not None and c["last"] != h["last_seen_last"]:
                    h["laps"] = (h["laps"] + [c["last"]])[-10:]
                h["last_lap_no"], h["last_seen_last"] = lap_no, c["last"]
            pit = bool(c.get("pit"))
            if pit and not h["was_pit"]:
                h["pit_in_t"] = t
            if not pit and h["was_pit"]:
                if h["pit_in_t"] is not None:
                    h["pit_lane_s"] = t - h["pit_in_t"]
                h["pit_in_t"] = None
                h["stint_start_lap"] = c.get("lap") or 0
            h["was_pit"] = pit
            in_box = c.get("surface") == 1
            if in_box and h["box_in_t"] is None:
                h["box_in_t"] = t
            if not in_box and h["box_in_t"] is not None:
                h["box_s"] = t - h["box_in_t"]
                h["box_in_t"] = None
            h["now"] = t

    def get(self, i):
        return self.cars.get(i) or {}


def _is_wet(compound, meta):
    """타이어: 드라이/웻만 구분. 차의 타이어 목록(DriverTires)에 'Wet'이 있으면 그 번호가 웻."""
    if compound is None or compound < 0:
        return None
    types = meta.get("tire_types") or {}
    t = types.get(compound)
    if t is not None:
        return "wet" in str(t).lower()
    return compound >= 1 if types == {} and compound in (0, 1) else False


def _color(c):
    if not c:
        return "#888888"
    c = str(c)
    if c.startswith("0x"):
        c = "#" + c[2:].rjust(6, "0")
    return c if c.startswith("#") and len(c) == 7 else "#888888"


def build(s, meta, hist, oc, race=True):
    """→ {"classes": [...], "me": idx}. 각 클래스: name color count sof best rows(표시할 줄, None = '…')."""
    cars = s.get("cars") or {}
    drivers = meta.get("drivers") or {}
    me = meta.get("player_idx")
    grid = meta.get("grid") or {}
    my_cls = (drivers.get(me) or {}).get("class_id")
    my_car = cars.get(me) or {}

    groups = {}
    for i, c in cars.items():
        d = drivers.get(i) or {}
        if d.get("hidden"):
            continue
        groups.setdefault(d.get("class_id"), []).append(i)

    def progress(i):
        c = cars[i]
        return (c.get("lap") or 0) + (c.get("pct") or 0)

    classes = []
    for cid, idxs in groups.items():
        def sort_key(i):
            cp = cars[i].get("class_pos") or 0
            if cp > 0:
                return (0, cp)
            if not race:
                b = cars[i].get("best")
                return (1, b or 9e9)
            return (2, -progress(i))
        idxs.sort(key=sort_key)
        leader = idxs[0]
        est = (drivers.get(leader) or {}).get("class_est_lap") or 0
        irs = [(drivers.get(i) or {}).get("irating") for i in idxs]
        irs = [x for x in irs if x and x > 0]
        sof = round(BR1 * math.log(len(irs) / sum(math.exp(-x / BR1) for x in irs))) if irs else None
        bests = [cars[i].get("best") for i in idxs if cars[i].get("best")]
        deltas = {}
        if race:
            import irlog
            rows_ir = [{"key": i, "ir": (drivers.get(i) or {}).get("irating"), "pos": n + 1, "started": True}
                       for n, i in enumerate(idxs)]
            absent = [j for j, dd in drivers.items() if dd.get("class_id") == cid and not dd.get("hidden")
                      and j not in cars]                 # 등록했지만 안 나온 차 (출발 못 함)
            rows_ir += [{"key": j, "ir": drivers[j].get("irating"), "pos": len(idxs) + 1 + n, "laps": 0}
                        for n, j in enumerate(absent)]
            deltas = {k_: round(v_) for k_, v_ in irlog.predict(rows_ir, MODEL).items()}
        rows = []
        lead_c = cars[leader]
        for n, i in enumerate(idxs):
            c, d, h = cars[i], drivers.get(i) or {}, hist.get(i)
            pos = n + 1
            prev = cars[idxs[n - 1]] if n else None
            interval = gap = None
            if race and c.get("f2") is not None and lead_c.get("f2") is not None:
                gap = (c["f2"] or 0) - (lead_c["f2"] or 0)
                if prev is not None and prev.get("f2") is not None:
                    interval = (c["f2"] or 0) - (prev["f2"] or 0)
            elif not race:
                if c.get("best") and lead_c.get("best"):
                    gap = c["best"] - lead_c["best"]
                if prev is not None and c.get("best") and prev.get("best"):
                    interval = c["best"] - prev["best"]
            laps_down = max(0, int(progress(leader) - progress(i))) if race else 0
            rel = None
            if my_car and i != me and est:
                dp = (c.get("pct") or 0) - (my_car.get("pct") or 0)
                if dp > 0.5:
                    dp -= 1
                elif dp < -0.5:
                    dp += 1
                rel = dp * est
            g = grid.get(i) or {}
            gained = (g.get("class_pos") - pos) if g.get("class_pos") and race else None
            stint = None
            if h:
                stint = max(0, (c.get("lap") or 0) - (h.get("stint_start_lap") or 0))
            pit_lane = h.get("pit_lane_s")
            if h.get("pit_in_t") is not None and h.get("now") is not None:
                pit_lane = h["now"] - h["pit_in_t"]
            box = h.get("box_s")
            if h.get("box_in_t") is not None and h.get("now") is not None:
                box = h["now"] - h["box_in_t"]
            flags = c.get("cflags") or 0
            rows.append({
                "idx": i, "me": i == me, "pos": pos, "opos": c.get("opos"), "num": d.get("car_number"),
                "name": d.get("name"), "team": d.get("team"), "flag": d.get("flag"), "lic": d.get("lic"),
                "ir": d.get("irating"), "ir_delta": deltas.get(i), "car": d.get("car_short"),
                "interval": interval, "gap": gap, "last": c.get("last"), "best": c.get("best"),
                "best_of_class": bool(bests) and c.get("best") == min(bests),
                "tire": c.get("tire"), "wet": _is_wet(c.get("tire"), meta), "stint": stint, "lap_delta": laps_down, "pit": bool(c.get("pit")),
                "in_box": c.get("surface") == 1, "pit_lane": pit_lane, "pit_box": box, "rel": rel,
                "gained": gained, "black": bool(flags & 0x00010000), "avg5": _avg(h.get("laps", [])[-5:]),
                "avg10": _avg(h.get("laps", [])[-10:]), "p2p": c.get("p2p"),
                "class_color": _color(d.get("class_color")),
            })
        classes.append({"id": cid, "name": (drivers.get(leader) or {}).get("class_short") or _t('클래스'),
                        "color": _color((drivers.get(leader) or {}).get("class_color")), "count": len(idxs),
                        "sof": sof, "best": min(bests) if bests else None, "est": est or 9e9,
                        "mine": cid == my_cls, "all": rows})

    classes.sort(key=lambda k: k["est"])          # 빠른 클래스부터
    top_n, other_top, around = int(oc.get("top_n", 10)), int(oc.get("other_top", 1)), int(oc.get("around", 0))
    multi = len(classes) > 1
    for k in classes:
        rows = k["all"]
        if k["mine"] or not multi:
            want = set(range(min(top_n, len(rows))))
            mine = next((n for n, r in enumerate(rows) if r["me"]), None)
            if mine is not None:
                want |= {n for n in range(mine - around, mine + around + 1) if 0 <= n < len(rows)}
                want.add(mine)
        else:
            want = set(range(min(other_top, len(rows))))
        out, last = [], -1
        for n in sorted(want):
            if last >= 0 and n != last + 1:
                out.append(None)                     # 건너뛴 줄 표시
            out.append(rows[n])
            last = n
        k["rows"] = out
    return {"classes": [k for k in classes if k["rows"]], "me": me, "multi": multi}
