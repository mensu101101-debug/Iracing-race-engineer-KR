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


def record(meta):
    """meta의 세션 결과를 저장 (같은 이벤트면 덮어씀)."""
    results = meta.get("session_results") or []
    sub = meta.get("subsession_id")
    if not results or not sub or not meta.get("track"):
        return
    events = [e for e in _load() if e.get("subsession") != sub]
    events.append({"subsession": sub, "track": meta.get("track"), "car": meta.get("car"),
                   "date": time.strftime("%Y-%m-%d"), "sessions": results})
    events = events[-KEEP_EVENTS:]
    try:
        LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
        LOG_FILE.write_text(json.dumps(events, ensure_ascii=False), encoding="utf-8")
    except Exception as e:
        print(f"[기록] 세션 결과 저장 실패: {e}")


def previous_events(track, car, current_sub=None, n=3):
    """같은 트랙·같은 차로 예전에 달린 이벤트 (최근 것부터)."""
    out = [e for e in _load() if e.get("track") == track and e.get("car") == car
           and e.get("subsession") != current_sub]
    return list(reversed(out))[:n]
