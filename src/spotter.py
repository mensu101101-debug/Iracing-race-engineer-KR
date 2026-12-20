# -*- coding: utf-8 -*-
"""스포터: 내 옆·앞·뒤 차가 몇 미터 떨어져 있는지.

iRacing이 주는 것
- CarLeftRight: 옆에 차가 있는지만 (왼쪽 / 오른쪽 / 양쪽 / 왼쪽 2대 / 오른쪽 2대). 거리는 안 줌
- 차마다 트랙 위 위치(랩 %): 이걸 트랙 길이로 곱하면 '앞뒤로 몇 m'가 나옴 (옆으로는 모름)

그래서 이렇게 합침
- 옆 신호가 있을 때: 앞뒤로 가까운 차부터 그 쪽 옆 차로 정함. 한 번 정한 차는 계속 같은 쪽으로 기억
  (양쪽에 차가 있을 때 누가 왼쪽인지 헷갈리지 않게, 먼저 옆에 온 차의 쪽을 유지)
- 옆 신호가 없는 가까운 차: 같은 줄에서 앞/뒤에 있는 차로 봄
거리 = 차 중심끼리 앞뒤 거리. 차 길이(약 4.6 m)보다 가까우면 '겹침'."""
from i18n import _t, _f  # noqa: E402  (언어: 한국어/English)

CAR_LEN_M = 4.6
SIDE_RANGE_M = 9.0          # 옆 차 후보로 볼 앞뒤 거리
INLINE_RANGE_M = 25.0       # 같은 줄 앞/뒤 차를 보여 줄 거리
SIDES = {2: (1, 0), 3: (0, 1), 4: (1, 1), 5: (2, 0), 6: (0, 2)}     # CarLeftRight → (왼쪽 대수, 오른쪽 대수)


class SpotterTracker:
    def __init__(self):
        self.side_of = {}       # 차 → "left"/"right" (옆에 있는 동안 기억)

    def update(self, sp, drivers=None, watch=False):
        """sp: reader.spotter_snapshot() → 화면용 dict
        watch: 운전 중이 아닐 때(리플레이 · 관전) 카메라가 따라가는 차 기준으로 보기.
          이때 iRacing은 옆 신호(왼쪽/오른쪽)를 내 차가 운전 중일 때만 줘서, 보통은 '옆에 있음 + 거리'만 알 수 있음
          → beside(좌우 모름)로 내보냄. 내 차 리플레이에서 옆 신호가 들어오면 그때는 좌우까지."""
        drivers = drivers or {}
        me = sp.get("my_idx")
        track_m = sp.get("track_m") or 0
        pct = sp.get("pct") or []
        mode = "live"
        if not sp.get("driving"):
            cam = sp.get("cam_idx")
            if watch and cam is not None and cam >= 0:
                me, mode = cam, ("replay" if sp.get("replay") else "watch")
            else:
                me = None
        out = {"left": [], "right": [], "beside": [], "ahead": None, "behind": None, "active": False,
               "mode": mode, "base_num": (drivers.get(me) or {}).get("car_number") if me is not None else None,
               "clr": sp.get("clr"), "ok": bool(track_m and me is not None and me < len(pct)
                                                  and pct[me] is not None and pct[me] >= 0)}
        if not out["ok"]:
            self.side_of.clear()
            return out
        sided = mode == "live" or (me == sp.get("my_idx") and sp.get("clr") in (1, 2, 3, 4, 5, 6))
        out["sided"] = sided
        mine = pct[me]
        pit = sp.get("pit") or []
        surf = sp.get("surface") or []
        near = []
        for i, p in enumerate(pct):
            if i == me or p is None or p < 0:
                continue
            if (i < len(pit) and pit[i]) or (i < len(surf) and surf[i] in (-1, 1, 2)):
                continue
            d = ((p - mine + 0.5) % 1.0 - 0.5) * track_m          # + 앞, − 뒤 (m)
            if abs(d) <= INLINE_RANGE_M:
                near.append((abs(d), i, d))
        near.sort()

        def info(i, d):
            dr = drivers.get(i) or {}
            gap = abs(d) - CAR_LEN_M
            return {"idx": i, "num": dr.get("car_number"), "d_m": round(d, 2),
                    "overlap": gap < 0, "gap_m": round(abs(gap), 1),
                    "class_color": dr.get("class_color")}
        if not sided:                            # 좌우를 모를 때: 앞뒤로 겹친(또는 거의 겹친) 차 = 옆
            used = set()
            for a, i, d in near:
                if a < CAR_LEN_M + 1.0 and len(out["beside"]) < 2:
                    out["beside"].append(info(i, d))
                    used.add(i)
            for a, i, d in near:
                if i in used:
                    continue
                if d > 0 and out["ahead"] is None:
                    out["ahead"] = info(i, d)
                elif d < 0 and out["behind"] is None:
                    out["behind"] = info(i, d)
            self.side_of.clear()
            out["active"] = bool(out["beside"])
            return out
        nl, nr = SIDES.get(sp.get("clr"), (0, 0))
        cands = [(a, i, d) for a, i, d in near if a <= SIDE_RANGE_M]
        # 이미 기억한 차부터 같은 쪽에 놓고, 남은 자리는 가까운 차로
        slots = {"left": nl, "right": nr}
        chosen = {"left": [], "right": []}
        for a, i, d in cands:
            s = self.side_of.get(i)
            if s and len(chosen[s]) < slots[s]:
                chosen[s].append((i, d))
        used = {i for s in chosen for i, _ in chosen[s]}
        for a, i, d in cands:
            if i in used:
                continue
            for s in ("left", "right"):
                if len(chosen[s]) < slots[s]:
                    chosen[s].append((i, d))
                    used.add(i)
                    break
        self.side_of = {i: s for s in chosen for i, _ in chosen[s]}
        for s in ("left", "right"):
            out[s] = [info(i, d) for i, d in sorted(chosen[s], key=lambda x: -x[1])]
        for a, i, d in near:
            if i in used:
                continue
            if d > 0 and out["ahead"] is None:
                out["ahead"] = info(i, d)
            elif d < 0 and out["behind"] is None:
                out["behind"] = info(i, d)
        out["active"] = bool(out["left"] or out["right"])
        return out


def describe(side_cars):
    """'2.1m 겹침' / '앞 0.8m' / '뒤 1.5m'"""
    out = []
    for c in side_cars:
        if c["overlap"]:
            out.append(_f('{0:.1f}m 겹침', c['gap_m']))
        else:
            out.append((_t('앞 ') if c["d_m"] > 0 else _t('뒤 ')) + f"{c['gap_m']:.1f}m")
    return out
