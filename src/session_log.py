# -*- coding: utf-8 -*-
"""세션 결과 기록 — "지난 레이스 1등 랩타임 알려줘" 같은 질문용.

iRacing은 지금 들어가 있는 이벤트(연습·퀄리·레이스)의 결과만 알려 줌.
그래서 결과가 나올 때마다 data/session_results.json에 저장해 두고,
다음에 같은 트랙·같은 차로 연습할 때 예전 이벤트 결과도 물어볼 수 있게 함.
(이 프로그램을 켜 두고 달린 이벤트만 저장됨)"""

import json
import time

from paths import DATA_DIR

LOG_FILE = DATA_DIR / "session_results.json"
KEEP_EVENTS = 40


def _load():
    try:
        return json.loads(LOG_FILE.read_text(encoding="utf-8"))
    except Exception:
        return []


def _key(meta):
    sub = meta.get("subsession_id")
    return sub if sub else f"local-{meta.get('track')}-{time.strftime('%Y-%m-%d')}"


def record(meta, pace=None, session=None, manual=False):
    """세션 결과(+ 평균 랩타임)를 저장. 같은 이벤트면 합쳐서 덮어씀.
    pace = lapstats 요약, session = {"num", "type"} (어느 세션의 평균인지)."""
    results = meta.get("session_results") or []
    if not meta.get("track") or (not results and not pace):
        return False
    key = _key(meta)
    events = _load()
    old = next((e for e in events if e.get("subsession") == key), None)
    events = [e for e in events if e.get("subsession") != key]
    ev = old or {"subsession": key, "track": meta.get("track"), "car": meta.get("car"),
                 "date": time.strftime("%Y-%m-%d"), "sessions": [], "pace": []}
    if results:
        ev["sessions"] = results
    if pace and session:
        ev.setdefault("pace", [])
        ev["pace"] = [p for p in ev["pace"] if p.get("num") != session.get("num")]
        ev["pace"].append(dict(session, saved=time.strftime("%H:%M"), **pace))
    if manual:
        ev["manual"] = True
    events.append(ev)
    events = events[-KEEP_EVENTS:]
    try:
        LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
        LOG_FILE.write_text(json.dumps(events, ensure_ascii=False), encoding="utf-8")
        return True
    except Exception as e:
        print(f"[기록] 세션 결과 저장 실패: {e}")
        return False


def previous_events(track, car, current_sub=None, n=3):
    """같은 트랙·같은 차로 예전에 달린 이벤트 (최근 것부터)."""
    cur = current_sub if current_sub else None
    out = [e for e in _load() if e.get("track") == track and e.get("car") == car
           and (cur is None or e.get("subsession") != cur)]
    return list(reversed(out))[:n]
