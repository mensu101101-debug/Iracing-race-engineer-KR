# -*- coding: utf-8 -*-
"""국기 그림 (assets/flags, flag-icons · MIT). iRacing의 국가 표시(FlairName 등) → 국기 그림."""
import json

_INDEX = None
_CACHE = {}


def code_of(value):
    """'South Korea' · 'KOR' · 'KR' → 'kr' (모르면 None)"""
    global _INDEX
    if not value:
        return None
    if _INDEX is None:
        try:
            from paths import resource
            _INDEX = json.loads(resource("assets/flags/index.json").read_text(encoding="utf-8"))
        except Exception:
            _INDEX = {}
    return _INDEX.get(str(value).strip().lower())


def image(value, height):
    """국기 PhotoImage (크기별로 저장해 둠). 없으면 None."""
    code = code_of(value)
    if not code:
        return None
    h = max(6, int(round(height)))
    key = (code, h)
    if key not in _CACHE:
        try:
            from PIL import Image, ImageTk
            from paths import resource
            im = Image.open(resource(f"assets/flags/{code}.png")).convert("RGBA")
            im = im.resize((round(h * 4 / 3), h), Image.LANCZOS)
            _CACHE[key] = ImageTk.PhotoImage(im)
        except Exception:
            _CACHE[key] = None
    return _CACHE[key]
