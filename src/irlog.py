# -*- coding: utf-8 -*-
"""iRating 예상 맞추기.
1) 레이스가 끝나면 자동 저장 (data/ir_log/<subsession>_<session>.json)
   같은 클래스 전원의 순위 · 출발 iRating · 완주 랩 · 기권 여부 · 그때 예상한 변화
2) 내 실제 변화: 다음에 iRacing 세션에 들어가면 새 iRating이 보임 → 저장해 둔 레이스와 비교해서 자동 기록
3) 결과 파일 넣기 (설정 창): iRacing 홈페이지 결과 내보내기(CSV · JSON) → 참가자 전원의 실제 변화
4) 맞추기: 쌓인 데이터로 공식 숫자(K · 퍼지 · 기준)를 PC 안에서 조정 → config.json "ir_model"
아무것도 서버로 보내지 않음."""
from i18n import _t, _f  # noqa: E402  (언어: 한국어/English)

import csv
import io
import json
import math
import re
import threading
import time

from paths import DATA_DIR

LOG_DIR = DATA_DIR / "ir_log"
DEFAULT_MODEL = {"k": 200.0, "fudge": 100.0, "br": 1600.0}


# ------------------------------------------------------------------ 공식
def predict(rows, model=None):
    """rows: [{"key", "ir", "pos"(클래스 순위 1부터), "started"(bool)}] → {key: 예상 변화(실수)}
    커뮤니티 iRating 계산기 공식 (출발 못 한 차 처리 포함). model로 숫자 조정."""
    m = dict(DEFAULT_MODEL, **(model or {}))
    br1 = m["br"] / math.log(2)
    rows = [dict(r, ir=(r.get("ir") if r.get("ir") and r["ir"] > 0 else 1350)) for r in rows if r.get("pos")]
    # 한 랩도 못 돌고 끊긴 차들은 같은 순위로 침 (그 차들 순위의 평균). 실격(DQ)은 제 순위 그대로.
    # 실제 결과 5개(솔로 · 멀티클래스 · 팀 내구)와 비교해 확인 — 솔로는 평균 0.3~0.5점 차이
    zero = [r for r in rows if r.get("laps") == 0 and not r.get("dq")]
    if len(zero) > 1:
        avg = sum(r["pos"] for r in zero) / len(zero)
        for r in zero:
            r["pos"] = avg
    n = len(rows)
    if n < 2:
        return {}

    def chance(a, b):
        ea, eb = math.exp(-a / br1), math.exp(-b / br1)
        return ((1 - ea) * eb) / ((1 - eb) * ea + (1 - ea) * eb)

    exp = {r["key"]: sum(chance(r["ir"], o["ir"]) for o in rows) - 0.5 for r in rows}
    starters = [r for r in rows if r.get("started", True)]
    non = [r for r in rows if not r.get("started", True)]
    ns = len(starters) or 1
    out = {}
    for r in starters:
        fudge = ((n - len(non) / 2) / 2 - r["pos"]) / m["fudge"]
        out[r["key"]] = (n - r["pos"] - exp[r["key"]] - fudge) * m["k"] / ns
    if non:
        total = sum(out.values())
        avg_exp = sum(exp[r["key"]] for r in non) / len(non) or 1
        for r in non:
            out[r["key"]] = -total / len(non) * exp[r["key"]] / avg_exp
    return out


def load_model(cfg):
    mm = cfg.get("ir_model") if isinstance(cfg.get("ir_model"), dict) else {}
    return dict(DEFAULT_MODEL, **{k: float(v) for k, v in mm.items() if k in DEFAULT_MODEL})


# ------------------------------------------------------------------ 레이스 끝 자동 저장
class Logger:
    """main에서 시작. 2초마다 엔진 상태를 보고 레이스가 끝나면 저장 · 내 실제 변화 채우기."""

    def __init__(self, engine, cfg):
        self.engine, self.cfg = engine, cfg
        self.saved = set()
        self.racing_seen = {}
        self.last_my_ir = None
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        threading.Thread(target=self._loop, daemon=True, name="irlog").start()

    def _loop(self):
        while True:
            time.sleep(2)
            try:
                self.tick()
            except Exception as e:
                print(f"[iR 기록] {e}")

    def tick(self):
        v = self.engine.view()
        if not v.get("connected"):
            return
        s, meta = v.get("state") or {}, v.get("meta") or {}
        sub, sn = meta.get("subsession_id"), s.get("session_num")
        if not sub or sn is None:
            return
        self._fill_my_actual(meta)
        if "race" not in str(s.get("session_type", "")).lower():
            return
        key = f"{sub}_{sn}"
        st = s.get("session_state")
        if st == 4:
            self.racing_seen[key] = True
        # 체커(5) 뒤 쿨다운(6)이 되거나, 체커 뒤 90초 지나면 저장
        if key in self.saved or not self.racing_seen.get(key):
            return
        if st == 6 or (st == 5 and self._since(key) > 90):
            self.save(s, meta, key)

    def _since(self, key):
        t = getattr(self, "_chk", {})
        self._chk = t
        t.setdefault(key, time.time())
        return time.time() - t[key]

    def save(self, s, meta, key):
        drivers = meta.get("drivers") or {}
        cars = s.get("cars") or {}
        me = meta.get("player_idx")
        my_cls = (drivers.get(me) or {}).get("class_id")
        res = {r.get("CarIdx"): r for r in (meta.get("results_raw") or {}).get(s.get("session_num"), [])}
        rows = []
        for i, d in drivers.items():
            if d.get("hidden") or d.get("class_id") != my_cls:
                continue
            c, r = cars.get(i) or {}, res.get(i) or {}
            cpos = r.get("ClassPosition")
            pos = (cpos + 1) if cpos is not None else (c.get("class_pos") or 0)
            laps = r.get("LapsComplete") if r.get("LapsComplete") is not None else c.get("lapc")
            rows.append({"idx": i, "cust_id": d.get("cust_id"), "name": d.get("name"), "ir": d.get("irating"),
                         "pos": pos, "laps": laps, "reason_out": r.get("ReasonOutStr"),
                         "started": True, "me": i == me})
        rows = [r for r in rows if r["pos"]]
        if len(rows) < 2:
            return
        rows.sort(key=lambda r: r["pos"])
        model = load_model(self.cfg)
        pred = predict([dict(r, key=r["idx"]) for r in rows], model)
        for r in rows:
            r["pred"] = round(pred.get(r["idx"], 0), 1)
            r["actual"] = None
        mine = next((r for r in rows if r["me"]), None)
        data = {"subsession_id": meta.get("subsession_id"), "session_num": s.get("session_num"),
                "track": meta.get("track"), "car": meta.get("car"), "category": meta.get("category"),
                "team": bool(meta.get("team_racing")), "time": time.strftime("%Y-%m-%d %H:%M"),
                "model": model, "my_cust_id": mine and mine.get("cust_id"), "my_ir_before": mine and mine.get("ir"),
                "rows": rows}
        (LOG_DIR / f"{key}.json").write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
        self.saved.add(key)
        print(f"[iR 기록] 레이스 결과 저장: {key} ({len(rows)}명, 내 예상 {mine and mine['pred']})")

    def _fill_my_actual(self, meta):
        """다른 세션에 들어가서 내 iRating이 바뀌어 있으면 → 가장 최근 저장한 레이스의 내 실제 변화."""
        me = (meta.get("drivers") or {}).get(meta.get("player_idx")) or {}
        ir, cid = me.get("irating"), me.get("cust_id")
        if not ir or ir == self.last_my_ir:
            return
        self.last_my_ir = ir
        logs = sorted(LOG_DIR.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
        for p in logs[:1]:
            try:
                d = json.loads(p.read_text(encoding="utf-8"))
            except Exception:
                continue
            if d.get("subsession_id") == meta.get("subsession_id"):
                return                        # 아직 그 레이스 세션 안
            if d.get("category") != meta.get("category") or d.get("my_cust_id") != cid:
                return                        # 다른 종류(로드/오벌 등) iRating이면 비교 불가
            for r in d["rows"]:
                if r.get("me") and r.get("actual") is None and d.get("my_ir_before"):
                    r["actual"] = ir - d["my_ir_before"]
                    p.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
                    print(f"[iR 기록] 내 실제 변화 {r['actual']:+d} (예상 {r['pred']:+.0f}) — {p.name}")


# ------------------------------------------------------------------ 결과 파일 넣기
def _num(v):
    try:
        return int(float(str(v).replace(",", "").strip()))
    except (TypeError, ValueError):
        return None


def parse_results(raw, filename=""):
    """iRacing 결과 파일(CSV 또는 JSON) → (subsession_id 또는 None, [{cust_id, old, new, name}])"""
    text = raw.decode("utf-8-sig", errors="replace")
    sub = None
    out = []
    if text.lstrip().startswith(("{", "[")):
        data = json.loads(text)

        def walk(o):
            nonlocal sub
            if isinstance(o, dict):
                if sub is None and o.get("subsession_id"):
                    sub = _num(o["subsession_id"])
                if "oldi_rating" in o and "newi_rating" in o and o.get("cust_id"):
                    out.append({"cust_id": _num(o["cust_id"]), "old": _num(o["oldi_rating"]),
                                "new": _num(o["newi_rating"]), "name": o.get("display_name")})
                for v in o.values():
                    walk(v)
            elif isinstance(o, list):
                for v in o:
                    walk(v)
        walk(data)
        return sub, out
    m = re.search(r"(?:Sub ?Session|Session) ?ID\D{0,6}(\d{6,})", text, re.I) or \
        re.search(r"eventresult_(\d{6,})", filename or "", re.I)
    if m:
        sub = int(m.group(1))
    rows = list(csv.reader(io.StringIO(text)))
    for n, r in enumerate(rows):
        low = [c.strip().lower() for c in r]
        if any("cust" in c for c in low) and any("irating" in c.replace(" ", "") for c in low):
            def col(*names):
                for i, c in enumerate(low):
                    cc = c.replace(" ", "").replace("_", "")
                    if any(nm in cc for nm in names):
                        return i
                return None
            ci, oi, ni, nm = col("custid"), col("oldirating", "oldir"), col("newirating", "newir"), col("name")
            pi, li, cl, ou = col("finpos"), col("lapscomp"), col("carclassid"), col("out")
            ti = col("teamid")
            ou = low.index("out") if "out" in low else ou          # 'Out ID'(숫자) 말고 'Out'(글자)
            if None in (ci, oi, ni):
                continue

            def g(r2, i):
                return r2[i] if i is not None and i < len(r2) else None
            for r2 in rows[n + 1:]:
                if len(r2) <= max(ci, oi, ni):
                    continue
                cid = _num(r2[ci])
                if cid:
                    tid = _num(g(r2, ti))
                    out.append({"cust_id": cid, "old": _num(r2[oi]), "new": _num(r2[ni]), "name": g(r2, nm),
                                "pos": _num(g(r2, pi)), "laps": _num(g(r2, li)), "class_id": _num(g(r2, cl)),
                                "out": g(r2, ou), "team_id": tid,
                                "is_team": tid is not None and tid < 0 and tid == cid})
            break
    return sub, out


def import_results(raw, filename=""):
    """결과 파일을 저장해 둔 레이스와 짝지어 실제 변화 채우기 → 요약 dict"""
    sub, res = parse_results(raw, filename)
    if not res:
        return {"ok": False, "msg": _t('파일에서 참가자 iRating(이전/이후)을 못 찾았어요. iRacing 결과 화면에서 내보낸 CSV/JSON인지 확인해 주세요.')}
    by_cust = {r["cust_id"]: r for r in res if r.get("cust_id")}
    best, best_hit = None, 0
    for p in LOG_DIR.glob("*.json"):
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            continue
        hit = sum(1 for r in d["rows"] if r.get("cust_id") in by_cust)
        if sub and d.get("subsession_id") == sub:
            hit += 1000
        if hit > best_hit:
            best, best_hit = (p, d), hit
    if not best or best_hit < 2:
        best = _race_from_file(sub, res)            # 기록이 없어도 결과 파일만으로 비교 가능 (순위 · 이전 iR · 랩 수가 다 있음)
        if not best:
            return {"ok": False, "msg": _t('이 파일에 순위 · 이전 iRating이 없어서 비교할 수 없어요.')}
    p, d = best
    filled = 0
    if d.get("source") == "file":
        errs = [abs(r["pred"] - r["actual"]) for r in d["rows"] if r.get("actual") is not None]
        return {"ok": True, "race": p.stem, "track": d.get("track"), "time": d.get("time"),
                "filled": len(errs), "team": d.get("team"),
                "mae": round(sum(errs) / len(errs), 1) if errs else None, "max": round(max(errs), 1) if errs else None}
    for r in d["rows"]:
        x = by_cust.get(r.get("cust_id"))
        if x and x.get("old") is not None and x.get("new") is not None and x["old"] > 0:
            r["actual"] = x["new"] - x["old"]
            r["ir_official_old"] = x["old"]
            filled += 1
    p.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    errs = [abs(r["pred"] - r["actual"]) for r in d["rows"] if r.get("actual") is not None]
    return {"ok": True, "race": p.stem, "track": d.get("track"), "time": d.get("time"), "filled": filled,
            "mae": round(sum(errs) / len(errs), 1) if errs else None, "max": round(max(errs), 1) if errs else None}


def _race_from_file(sub, res):
    """결과 파일만으로 레이스 기록 만들기 (클래스별로 따로 계산).
    팀 레이스: 팀 하나를 한 명처럼 계산 — 팀 iRating = 드라이버 iRating을 '달린 랩 수'로 가중 평균,
    팀이 얻은 점수를 드라이버들이 달린 랩 비율대로 나눠 가짐 (실제 결과와 비교해 확인)."""
    team_rows = [r for r in res if r.get("is_team")]
    entries = []
    if team_rows:
        for t in team_rows:
            ds = [r for r in res if not r.get("is_team") and r.get("team_id") == t["team_id"] and r.get("old")]
            if not ds:
                continue
            L = sum(d.get("laps") or 0 for d in ds)
            ir = (sum(d["old"] * (d.get("laps") or 0) for d in ds) / L) if L else sum(d["old"] for d in ds) / len(ds)
            act = sum(d["new"] - d["old"] for d in ds if d.get("new") is not None)
            entries.append({"key": t["team_id"], "cust_id": t["team_id"], "name": t.get("name"), "ir": round(ir, 1),
                            "fpos": t["pos"], "laps": t.get("laps"), "class_id": t.get("class_id"), "out": t.get("out"),
                            "actual": act, "drivers": [{"cust_id": d["cust_id"], "name": d.get("name"),
                                                        "laps": d.get("laps"), "old": d["old"], "new": d.get("new")}
                                                       for d in ds]})
    else:
        for r in res:
            if r.get("pos") and r.get("old"):
                entries.append({"key": r["cust_id"], "cust_id": r["cust_id"], "name": r.get("name"), "ir": r["old"],
                                "fpos": r["pos"], "laps": r.get("laps"), "class_id": r.get("class_id"),
                                "out": r.get("out"),
                                "actual": (r["new"] - r["old"]) if r.get("new") is not None else None})
    if len(entries) < 2:
        return None
    by_cls = {}
    for e in entries:
        by_cls.setdefault(e["class_id"], []).append(e)
    out_rows = []
    for cid, es in by_cls.items():
        es.sort(key=lambda e: e["fpos"])
        rows = []
        for n, e in enumerate(es):              # 클래스 안 순위로 다시 매김
            rows.append({"idx": f"{cid}-{e['key']}", "cust_id": e["cust_id"], "name": e["name"], "ir": e["ir"],
                         "pos": n + 1, "laps": e["laps"], "class_id": cid, "reason_out": e.get("out"),
                         "dq": "dq" in str(e.get("out") or "").lower() or "disq" in str(e.get("out") or "").lower(),
                         "started": True, "me": False, "actual": e.get("actual"), "drivers": e.get("drivers")})
        pr = predict([dict(r, key=r["idx"]) for r in rows])
        for r in rows:
            r["pred"] = round(pr.get(r["idx"], 0), 1)
        out_rows += rows
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    p = LOG_DIR / f"file_{sub or int(time.time())}.json"
    d = {"subsession_id": sub, "source": "file", "team": bool(team_rows), "time": time.strftime("%Y-%m-%d %H:%M"),
         "rows": out_rows, "multi_class": len(by_cls) > 1}
    p.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    return p, d


# ------------------------------------------------------------------ 맞추기
def _points():
    races = []
    for p in LOG_DIR.glob("*.json"):
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            continue
        if any(r.get("actual") is not None for r in d.get("rows", [])):
            races.append(d)
    return races


def _error(races, model):
    errs = []
    for d in races:
        groups = {}
        for r in d["rows"]:
            groups.setdefault(r.get("class_id"), []).append(r)
        for rs in groups.values():
            rows = [dict(r, key=r["idx"], ir=r.get("ir_official_old") or r.get("ir")) for r in rs]
            pr = predict(rows, model)
            errs += [abs(pr.get(r["idx"], 0) - r["actual"]) for r in rs if r.get("actual") is not None]
    return (sum(errs) / len(errs)) if errs else None, len(errs)


def status(cfg):
    logs = list(LOG_DIR.glob("*.json")) if LOG_DIR.exists() else []
    races = _points()
    model = load_model(cfg)
    mae, n = _error(races, model)
    base, _ = _error(races, DEFAULT_MODEL)
    return {"logged": len(logs), "with_actual": len(races), "points": n, "model": model,
            "mae": round(mae, 1) if mae is not None else None,
            "mae_default": round(base, 1) if base is not None else None,
            "custom": model != DEFAULT_MODEL}


def fit(cfg, save_cfg):
    """쌓인 실제 변화로 K · 퍼지 · 기준을 조정 (격자 탐색 → 더 촘촘히). 데이터 적으면 안 바꿈."""
    races = _points()
    base, n = _error(races, DEFAULT_MODEL)
    if n < 8:
        return {"ok": False, "msg": _f('데이터가 아직 적어요 ({0}개). 결과 파일을 1~2개 더 넣어 주세요.', n), "points": n}
    best = (base, dict(DEFAULT_MODEL))
    for k in range(150, 261, 10):
        for fd in (50, 75, 100, 150, 200, 400):
            for br in (1400, 1500, 1600, 1700, 1800):
                m = {"k": float(k), "fudge": float(fd), "br": float(br)}
                e, _ = _error(races, m)
                if e is not None and e < best[0]:
                    best = (e, m)
    m0 = best[1]
    for k in (m0["k"] - 4, m0["k"] - 2, m0["k"] + 2, m0["k"] + 4):
        m = dict(m0, k=k)
        e, _ = _error(races, m)
        if e < best[0]:
            best = (e, m)
    if best[0] >= base - 0.2:                # 거의 차이 없으면 기본 공식 유지
        save_cfg({"ir_model": {}})
        cfg["ir_model"] = {}
        return {"ok": True, "changed": False, "mae": round(base, 1), "points": n,
                "msg": _f('기본 공식이 이미 잘 맞아요 (평균 {0:.1f}점 차이).', base)}
    save_cfg({"ir_model": best[1]})
    cfg["ir_model"] = best[1]
    return {"ok": True, "changed": True, "mae": round(best[0], 1), "mae_before": round(base, 1), "points": n,
            "model": best[1], "msg": _f('공식을 맞췄어요: 평균 차이 {0:.1f}점 → {1:.1f}점', base, best[0])}
