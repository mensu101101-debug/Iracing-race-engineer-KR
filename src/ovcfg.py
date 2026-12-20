# -*- coding: utf-8 -*-
"""오버레이마다 따로 저장하는 설정 (config.json의 "overlays": {id: {...}}).

탭 구성 (설정 패널):
  배치   : 위치(x, y) · 크기(%) · 투명도(%)
  보이기 : 운전 중 · 가라지(셋업) · 관전 중(팀원 운전) · iRacing 꺼져 있을 때
  일반   : 창마다 다름 (Relative 앞뒤 대수 · 줄 높이 등, 스포터 모양 등)
  내용   : 보일 칸/줄 · 순서 · 레이스/퀄리/연습별로 보일지
  헤더   : 제목 · 세션 정보"""
from i18n import _t, _f  # noqa: E402  (언어: 한국어/English)

import copy

SESSIONS = ("race", "qual", "prac")

# 내용 항목: id → 이름
RELATIVE_ITEMS = [
    ("pos", _t('순위')), ("class_bar", _t('클래스 색 막대')), ("num", _t('차 번호')), ("name", _t('드라이버 이름')),
    ("lic", _t('라이선스 (SR 색)')), ("ir", "iRating"), ("gap", _t('간격 (초)')), ("last", _t('지난 랩타임')),
    ("best", _t('가장 빠른 랩')), ("pit", _t('피트 표시')),
]
RELATIVE_ON = {"pos", "class_bar", "num", "name", "lic", "ir", "gap"}

# 엔지니어(연료) 카드 블록. 큰 블록(연료 · 막대 · 전략 · 아낄 곳)은 한 줄 전체, 나머지는 작은 칸 2개씩 나란히
FUEL_ITEMS = [
    ("fuel", _t('큰 숫자: 남은 연료 · 남은 랩')), ("bar", _t('연료 막대 (체커까지 필요한 양 표시)')), ("strat", _t('전략 띠')),
    ("avg", _t('칸: 소모 평균 · 5랩 · 퀄리')), ("target", _t('칸: 목표 / 지난 랩 소모')), ("pit", _t('칸: 다음 피트')),
    ("stint", _t('칸: 스틴트')), ("inc", _t('칸: 인시던트')), ("add", _t('칸: 피트에서 넣을 연료')), ("race", _t('칸: 체커까지 남은 랩')),
    ("save", _t('넓은 칸: 아낄 곳')),
]
FUEL_ON = {"fuel", "bar", "strat", "avg", "target", "pit", "stint", "inc", "save"}

# 스탠딩 (iOverlay 스탠딩과 같은 구성)
STANDINGS_ITEMS = [
    ("pos", _t('순위')), ("class_bar", _t('클래스 색')), ("num", _t('차 번호')), ("flag", _t('국가')), ("name", _t('드라이버 이름')),
    ("lic", _t('라이선스 (SR 색)')), ("ir", "iRating"), ("ir_delta", _t('iRating 예상 변화 (지금 순위로 끝나면)')),
    ("car", _t('차 브랜드')), ("interval", _t('앞차와 간격')), ("last", _t('지난 랩타임')), ("best", _t('가장 빠른 랩')),
    ("tire", _t('타이어 / 스틴트 랩')), ("team", _t('팀 이름')), ("gap", _t('선두와 차이')), ("lap_delta", _t('랩 차이')),
    ("pit", _t('피트 상태')), ("pit_lane", _t('피트레인에 있던 시간')), ("rel", _t('나와의 Relative 시간')),
    ("pit_box", _t('피트박스에 서 있던 시간')), ("gained", _t('순위 변화 (출발 대비)')), ("black", _t('블랙 플래그')),
    ("avg5", _t('5랩 평균')), ("avg10", _t('10랩 평균')), ("p2p", _t('푸시 투 패스 남은 횟수')),
]
STANDINGS_ON = {"pos", "class_bar", "num", "flag", "name", "lic", "ir", "car", "interval", "last", "best", "tire"}
CLASS_ITEMS = [("cls_name", _t('클래스 이름')), ("cls_count", _t('클래스 대수')), ("cls_sof", _t('클래스 SOF (평균 iRating)')),
               ("cls_fill", _t('채움 선')), ("cls_best", _t('클래스 베스트 랩'))]
CLASS_ON = {"cls_name", "cls_count", "cls_sof", "cls_fill"}
HEADER_ITEMS = [("title", _t('제목 (STANDINGS)')), ("s_name", _t('세션 이름')), ("s_type", _t('세션 종류 (레이스 · 퀄리 · 연습)')),
                ("time_left", _t('남은 시간')), ("laps_left", _t('남은 랩')), ("my_ir", _t('내 iRating (+ 예상 변화)')),
                ("inc", _t('내 인시던트'))]
HEADER_ON = {"title", "s_type", "time_left", "laps_left", "my_ir", "inc"}

ITEMS = {"relative": RELATIVE_ITEMS, "fuel": FUEL_ITEMS, "standings": STANDINGS_ITEMS,
         "standings:class": CLASS_ITEMS, "standings:header": HEADER_ITEMS}


def _content(items, on):
    return [{"id": k, "on": k in on, "race": True, "qual": True, "prac": True} for k, _ in items]


DEFAULTS = {
    "fuel": {"scale": 100, "opacity": 88,
             "show_driving": True, "show_garage": True, "show_spectating": True, "show_disconnected": True,
             "content": _content(FUEL_ITEMS, FUEL_ON), "header_title": True, "header_session": True},
    "relative": {"scale": 100, "opacity": 88,
                 "show_driving": True, "show_garage": False, "show_spectating": True, "show_disconnected": True,
                 "ahead": 3, "behind": 3, "row_height": "normal", "row_lines": False, "column_names": False,
                 "highlight_me": True,
                 "content": _content(RELATIVE_ITEMS, RELATIVE_ON), "header_title": True, "header_session": True},
    "radio": {"scale": 100, "opacity": 88,
              "show_driving": True, "show_garage": True, "show_spectating": True, "show_disconnected": True,
              "fade_s": 15, "header_title": True},
    "standings": {"scale": 100, "opacity": 88,
                  "show_driving": True, "show_garage": True, "show_spectating": True, "show_disconnected": True,
                  "row_height": "normal", "row_sep": "lines", "top_n": 10, "other_top": 1, "around": 0,
                  "show_changes": True, "highlight_me": True, "column_names": False,
                  "name_width": 150, "team_width": 150,
                  "content": _content(STANDINGS_ITEMS, STANDINGS_ON),
                  "class_header": _content(CLASS_ITEMS, CLASS_ON),
                  "header_items": _content(HEADER_ITEMS, HEADER_ON),
                  "header_title": True, "header_session": True},
    "spotter": {"scale": 100, "opacity": 75,
                "show_driving": True, "show_garage": False, "show_spectating": True, "show_disconnected": False,
                "style": "radar", "always_visible": True, "show_distance": True, "range_m": 10,
                "bar_length": 260},
}

NAMES = {"fuel": _t('엔지니어 (연료)'), "relative": "Relative", "standings": _t('스탠딩'), "radio": _t('AI 무전'),
         "spotter": _t('스포터')}
ORDER = ["fuel", "relative", "standings", "radio", "spotter"]


def get(cfg, oid):
    """기본값 + 저장된 값 (예전 설정 키도 반영)."""
    d = copy.deepcopy(DEFAULTS[oid])
    saved = (cfg.get("overlays") or {}).get(oid) or {}
    # 예전 버전 설정 옮겨 오기
    if oid == "relative" and "content" not in saved and cfg.get("relative_columns"):
        cols = set(cfg["relative_columns"]) | {"class_bar"}
        for it in d["content"]:
            it["on"] = it["id"] in cols
    if oid == "fuel" and "content" not in saved and cfg.get("fuel_rows"):
        for it in d["content"]:
            it["on"] = it["id"] in cfg["fuel_rows"]
    if "opacity" not in saved and cfg.get("overlay_alpha"):
        d["opacity"] = int(round(float(cfg["overlay_alpha"]) * 100))
    for k, v in saved.items():
        if k in ("content", "class_header", "header_items") and isinstance(v, list) and k in d:
            default_order = [it["id"] for it in d[k]]
            known = {it["id"]: it for it in d[k]}
            merged = []
            for it in v:
                if isinstance(it, dict) and it.get("id") in known:
                    base = known.pop(it["id"])
                    base.update({kk: bool(it[kk]) for kk in ("on",) + SESSIONS if kk in it})
                    merged.append(base)
            for nid, base in known.items():         # 새로 생긴 항목은 기본 순서에서 바로 앞 항목 뒤에
                i = default_order.index(nid)
                prev = next((default_order[j] for j in range(i - 1, -1, -1)
                             if any(m["id"] == default_order[j] for m in merged)), None)
                pos = next((n + 1 for n, m in enumerate(merged) if m["id"] == prev), 0)
                merged.insert(pos, base)
            d[k] = merged
        else:
            d[k] = v
    return d


def session_kind(session_type):
    t = (session_type or "").lower()
    if "race" in t:
        return "race"
    if "qual" in t:
        return "qual"
    return "prac"


def visible_items(oc, session_type):
    """지금 세션에서 보일 내용 항목 id (순서대로)."""
    kind = session_kind(session_type)
    return [it["id"] for it in oc.get("content", []) if it.get("on") and it.get(kind, True)]


def should_show(oc, view):
    """보이기 탭 조건. view = engine.view() 결과."""
    s = (view or {}).get("state") or {}
    if not (view or {}).get("connected"):
        return bool(oc.get("show_disconnected"))
    if s.get("garage"):
        return bool(oc.get("show_garage"))
    if view.get("source") == "local" and s.get("driving"):
        return bool(oc.get("show_driving"))
    return bool(oc.get("show_spectating"))


def clean(oid, values):
    """패널에서 온 값 검사 (모르는 키·이상한 값은 버림)."""
    base = DEFAULTS.get(oid)
    if base is None:
        return {}
    out = {}
    for k, v in (values or {}).items():
        if k in ("x", "y"):
            try:
                out[k] = int(v)
            except (TypeError, ValueError):
                pass
            continue
        if k not in base:
            continue
        b = base[k]
        try:
            if k in ("content", "class_header", "header_items"):
                sub = {"content": oid, "class_header": oid + ":class", "header_items": oid + ":header"}[k]
                ids = {i for i, _ in ITEMS.get(sub, [])}
                out[k] = [{"id": it["id"], "on": bool(it.get("on")), **{s: bool(it.get(s, True)) for s in SESSIONS}}
                          for it in v if isinstance(it, dict) and it.get("id") in ids]
            elif isinstance(b, bool):
                out[k] = bool(v)
            elif isinstance(b, int):
                lo, hi = {"scale": (50, 250), "opacity": (20, 100), "ahead": (0, 8), "behind": (0, 8),
                          "fade_s": (3, 120), "range_m": (6, 20), "bar_length": (120, 600),
                          "top_n": (0, 60), "other_top": (0, 20), "around": (0, 20), "name_width": (60, 400),
                          "team_width": (60, 400)}.get(k, (-99999, 99999))
                out[k] = max(lo, min(hi, int(v)))
            elif k == "style":
                out[k] = v if v in ("radar", "bar") else "radar"
            elif k == "row_sep":
                out[k] = v if v in ("none", "lines", "stripes") else "lines"
            elif k == "row_height":
                out[k] = v if v in ("compact", "normal", "wide") else "normal"
            else:
                out[k] = str(v)
        except (TypeError, ValueError):
            pass
    return out
