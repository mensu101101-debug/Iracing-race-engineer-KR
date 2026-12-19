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


def tire_icon(wet, size):
    """타이어 아이콘 (부드러운 원): 드라이 = 빨간 테두리 D, 웻 = 파란 테두리 W."""
    n = max(10, int(round(size)))
    key = ("tire", bool(wet), n)
    if key not in _CACHE:
        try:
            from PIL import Image, ImageDraw, ImageFont, ImageTk
            S = 4                                        # 4배로 그려서 줄이면 테두리가 부드러움
            big = n * S
            im = Image.new("RGBA", (big, big), (0, 0, 0, 0))
            d = ImageDraw.Draw(im)
            ring = (79, 163, 255, 255) if wet else (255, 77, 77, 255)
            w = max(2, round(big * 0.16))
            d.ellipse([1, 1, big - 2, big - 2], fill=(26, 26, 26, 255), outline=ring, width=w)
            d.ellipse([w + 2, w + 2, big - w - 3, big - w - 3], outline=(70, 70, 70, 255), width=max(1, S))
            txt = "W" if wet else "D"
            font = None
            for name in ("arialbd.ttf", "segoeuib.ttf", "DejaVuSans-Bold.ttf"):
                try:
                    font = ImageFont.truetype(name, int(big * 0.5))
                    break
                except Exception:
                    pass
            font = font or ImageFont.load_default()
            b = d.textbbox((0, 0), txt, font=font)
            d.text(((big - (b[2] - b[0])) / 2 - b[0], (big - (b[3] - b[1])) / 2 - b[1]), txt, font=font,
                   fill=(255, 255, 255, 255))
            _CACHE[key] = ImageTk.PhotoImage(im.resize((n, n), Image.LANCZOS))
        except Exception:
            _CACHE[key] = None
    return _CACHE[key]
