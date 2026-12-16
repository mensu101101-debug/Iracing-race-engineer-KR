# -*- coding: utf-8 -*-
"""모든 차의 랩타임 기록 → 평균 랩타임 계산 ("사람들 평균 랩타임 몇이야?").

iRacing은 각 차의 '지난 랩'과 '베스트 랩'만 알려 줌. 그래서 지난 랩 값이 바뀔 때마다
차마다 랩타임을 모아 두고 평균을 냄.
  - 깨끗한 평균: 피트 들어간 랩, 사고 등으로 많이 느린 랩(그 차 중앙값보다 7% 이상 느림)은 뺌
  - 이 프로그램이 세션에 들어가 있는 동안 지나간 랩만 셈"""

import statistics

SLOW_FACTOR = 1.07


def clean(times):
    if not times:
        return []
    med = statistics.median(times)
    return [t for t in times if t <= med * SLOW_FACTOR]


class LapStats:
    def __init__(self):
        self.reset(None)

    def reset(self, key):
        self.key = key                 # (세션 번호, 트랙) — 바뀌면 새로 셈
        self.laps = {}                 # idx → [랩타임]
        self._last = {}                # idx → 마지막으로 본 '지난 랩' 값
        self._pit = {}                 # idx → 이번 랩 중 피트에 들어갔는지

    def update(self, s, meta):
        key = (s.get("session_num"), meta.get("track"), s.get("session_type"))
        if key != self.key:
            self.reset(key)
        for i, c in (s.get("cars") or {}).items():
            if c.get("pit"):
                self._pit[i] = True
            last = c.get("last")
            if not last or last <= 0:
                continue
            if self._last.get(i) is None:
                self._last[i] = last           # 처음 본 값은 언제 랩인지 몰라서 기록 안 함
                continue
            if abs(last - self._last[i]) > 1e-3:
                self._last[i] = last
                if not self._pit.get(i):
                    self.laps.setdefault(i, []).append(round(last, 3))
                self._pit[i] = False

    def car_pace(self, idx, n=5):
        """한 차의 페이스: 지난 랩, 베스트, 최근 n랩 평균(느린 랩 뺌)."""
        times = self.laps.get(idx) or []
        if not times:
            return None
        recent = times[-n:]
        med = statistics.median(times)
        clean_recent = [t for t in recent if t <= med * SLOW_FACTOR] or recent
        return {"last_s": times[-1], "best_s": min(times),
                "avg5_s": round(sum(clean_recent) / len(clean_recent), 3), "avg5_laps": len(clean_recent),
                "laps_seen": len(times)}

    def per_driver(self, meta):
        drivers = meta.get("drivers") or {}
        out = []
        for i, times in self.laps.items():
            d = drivers.get(i) or {}
            if d.get("hidden"):
                continue
            c = clean(times)
            if not c:
                continue
            out.append({"idx": i, "name": d.get("name"), "num": d.get("car_number"), "cls": d.get("class_short"),
                        "class_id": d.get("class_id"), "avg_s": round(sum(c) / len(c), 3),
                        "best_s": round(min(times), 3), "laps": len(times), "clean_laps": len(c)})
        return out

    def summary(self, meta):
        """AI용 요약: 내 클래스·전체 평균, 내 클래스 평균 순위 상위 5명, 나."""
        rows = self.per_driver(meta)
        if not rows:
            return None
        me = meta.get("player_idx")
        my_cls = ((meta.get("drivers") or {}).get(me) or {}).get("class_id")

        def block(rs):
            if not rs:
                return None
            avgs = [r["avg_s"] for r in rs]
            ranked = sorted(rs, key=lambda r: r["avg_s"])
            out = {"drivers": len(rs), "field_avg_s": round(sum(avgs) / len(avgs), 3),
                   "field_median_s": round(statistics.median(avgs), 3),
                   "top5": [{k: r[k] for k in ("name", "num", "avg_s", "best_s", "clean_laps")} for r in ranked[:5]]}
            mine = [r for r in ranked if r["idx"] == me]
            if mine:
                out["me"] = {"avg_s": mine[0]["avg_s"], "best_s": mine[0]["best_s"],
                             "rank_by_avg": ranked.index(mine[0]) + 1}
            return out
        res = {"my_class": block([r for r in rows if r["class_id"] == my_cls])}
        classes = {r["cls"] for r in rows}
        if len(classes) > 1:
            res["by_class_avg_s"] = {c: round(sum(r["avg_s"] for r in rows if r["cls"] == c) /
                                              len([r for r in rows if r["cls"] == c]), 3) for c in classes if c}
        return res
