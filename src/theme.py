# -*- coding: utf-8 -*-
"""오버레이 색 (연료 창 · Relative 창). 설정 창 '오버레이 색' 탭에서 바꿈.

config.json:
  "colors":       {"accent": "#FF7500", ...}   역할별 색 (없는 건 기본값)
  "class_colors": {"GT3": "#FF7500", ...}      클래스 이름별 색 (없으면 iRacing이 정한 클래스 색)
  "other_class_text": true                     다른 클래스 차 이름을 클래스 색으로"""
from i18n import _t, _f  # noqa: E402  (언어: 한국어/English)

DEFAULT_COLORS = {
    "accent": "#FF7500",     # 테두리 · 제목 · 내 차
    "bg": "#111111",         # 창 배경
    "text": "#F2F2F2",       # 기본 글자 (Relative: 같은 랩 · 같은 클래스)
    "label": "#9A9A9A",      # 항목 이름 · 흐린 글자
    "good": "#35C46A",       # 좋음 (목표 안쪽 등)
    "bad": "#FF4D4D",        # 나쁨 (목표 초과 등)
    "team": "#4FC3F7",       # 팀원 데이터 표시
    "me_bg": "#3A2412",      # Relative 내 줄 배경
    "lap_ahead": "#FF6B6B",  # Relative: 나보다 한 랩 이상 앞선 차
    "lapped": "#5FA8FF",     # Relative: 나보다 한 랩 이상 뒤진 차 (백마커)
    "pit": "#7A7A7A",        # Relative: 피트에 있는 차
}

# 설정 창에 보일 이름과 설명 (순서대로)
COLOR_ROLES = [
    ("accent", _t('강조색'), _t('테두리 · 제목 · 내 차')),
    ("bg", _t('배경'), _t('연료 창 · Relative 배경')),
    ("text", _t('기본 글자'), _t('숫자 · Relative 같은 랩 같은 클래스')),
    ("label", _t('흐린 글자'), _t('항목 이름 · iRating')),
    ("lap_ahead", _t('랩 앞선 차'), _t('Relative: 나보다 한 랩 이상 빠른 차')),
    ("lapped", _t('백마커'), _t('Relative: 나보다 한 랩 이상 뒤진 차')),
    ("pit", _t('피트'), _t('Relative: 피트에 있는 차')),
    ("me_bg", _t('내 줄 배경'), _t('Relative에서 내 차 줄')),
    ("good", _t('좋음'), _t('연료 목표 안쪽')),
    ("bad", _t('나쁨'), _t('연료 목표 초과')),
    ("team", _t('팀'), _t('팀원 데이터 표시')),
]


def color(cfg, role):
    c = (cfg.get("colors") or {}).get(role)
    return c if _valid(c) else DEFAULT_COLORS[role]


def _valid(c):
    if not isinstance(c, str) or not c.startswith("#") or len(c) != 7:
        return False
    try:
        int(c[1:], 16)
        return True
    except ValueError:
        return False


def iracing_color(v):
    """iRacing 클래스 색 '0xff7500' / 숫자 → '#ff7500'."""
    try:
        n = int(str(v), 16) if isinstance(v, str) else int(v)
        return f"#{n & 0xFFFFFF:06x}"
    except Exception:
        return "#555555"


def class_color(cfg, class_short, iracing_value):
    """클래스 색: 내가 정한 색이 있으면 그것, 없으면 iRacing 클래스 색."""
    custom = (cfg.get("class_colors") or {}).get(class_short or "")
    if _valid(custom):
        return custom
    return iracing_color(iracing_value)


def readable(c, bg="#111111"):
    """글자로 쓸 때 너무 어두운 클래스 색은 밝게 (검정 배경에서 안 보이는 것 방지)."""
    try:
        r, g, b = int(c[1:3], 16), int(c[3:5], 16), int(c[5:7], 16)
    except Exception:
        return c
    lum = 0.2126 * r + 0.7152 * g + 0.0722 * b
    if lum >= 90:
        return c
    k = 0.55                                   # 흰색 쪽으로 섞기
    return "#%02x%02x%02x" % tuple(int(x + (255 - x) * k) for x in (r, g, b))


class Themed:
    """창 안의 위젯마다 '어느 색 역할인지' 기억해 두고, 색을 바꾸면 한 번에 다시 칠함."""

    def __init__(self, cfg):
        self.cfg = cfg
        self.items = []

    def c(self, role):
        return color(self.cfg, role)

    def reg(self, widget, **roles):
        """reg(label, fg="label", bg="bg") → 지금 색으로 칠하고 기억."""
        self.items.append((widget, roles))
        self._paint(widget, roles)
        return widget

    def _paint(self, widget, roles):
        kw = {}
        for opt, role in roles.items():
            kw[opt] = role if role.startswith("#") else self.c(role)
        try:
            widget.configure(**kw)
        except Exception:
            pass

    def repaint(self):
        for w, roles in self.items:
            self._paint(w, roles)
