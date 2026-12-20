# -*- coding: utf-8 -*-
"""엔지니어(연료) 창 그리기 — '대시보드 카드' 디자인.
블록(설정 패널 '내용' 탭에서 켜고 끄고 순서 바꿈):
  fuel   : 큰 숫자 (남은 연료 L + 남은 랩)          — 한 줄 전체
  bar    : 연료 막대 (탱크 비율 + 체커까지 필요한 양) — 한 줄 전체
  strat  : 전략 띠 (주황 강조)                      — 한 줄 전체
  save   : 아낄 곳                                  — 한 줄 전체 칸
  나머지 : 작은 칸 (2개씩 나란히)
캔버스에 그려서 둥근 모서리 · 칸 배경을 냄 (바깥은 투명 색 → 둥근 카드만 보임)."""
from i18n import _t, _f  # noqa: E402  (언어: 한국어/English)

KEY = "#010203"            # 투명하게 처리되는 색 (spotter_window와 같음)
WIDE = {"fuel", "bar", "strat", "save"}


def rounded(cv, x1, y1, x2, y2, r, **kw):
    r = max(0, min(r, (x2 - x1) / 2, (y2 - y1) / 2))
    pts = [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y2 - r, x2, y2, x2 - r, y2, x1 + r, y2, x1, y2,
           x1, y2 - r, x1, y1 + r, x1, y1]
    return cv.create_polygon(pts, smooth=True, **kw)


def mix(a, b, t):
    try:
        a, b = a.lstrip("#"), b.lstrip("#")
        ca = [int(a[i:i + 2], 16) for i in (0, 2, 4)]
        cb = [int(b[i:i + 2], 16) for i in (0, 2, 4)]
        return "#%02x%02x%02x" % tuple(round(x + (y - x) * t) for x, y in zip(ca, cb))
    except Exception:
        return "#333333"


def draw(cv, F, T, d, items, move=False, keyed=True):
    """d: 표시할 값 (overlay.py에서 만듦), items: 보일 블록 id 순서. 캔버스 크기도 맞춤."""
    s = F.scale
    c = T.c
    bg = c("bg")
    card = mix(bg, "#000000", 0.0)
    cell_bg = mix(bg, "#ffffff", 0.06)
    line = mix(bg, "#ffffff", 0.14)
    acc, text, label = c("accent"), c("text"), c("label")
    W = int(318 * s)
    P = 12 * s                       # 바깥 여백
    G = 6 * s                        # 칸 사이
    cv.delete("all")

    # ---- 먼저 높이 계산하면서 그릴 목록 만들기
    ops = []
    y = P
    if d.get("show_title") or d.get("show_session"):
        ops.append(("head", y))
        y += 26 * s
    half = []

    def flush_half():
        nonlocal y
        if half:
            ops.append(("cells", y, list(half)))
            y += 50 * s + G
            half.clear()

    for it in items:
        if it in WIDE:
            flush_half()
            if it == "fuel":
                ops.append(("fuel", y))
                y += 52 * s
            elif it == "bar":
                ops.append(("bar", y))
                y += 38 * s
            elif it == "strat":
                ops.append(("strat", y))
                y += 42 * s + G
            elif it == "save":
                ops.append(("cells", y, ["save"]))
                y += 50 * s + G
        else:
            half.append(it)
            if len(half) == 2:
                flush_half()
    flush_half()
    y += 12 * s                      # 아래 여백 + 만든 사람 표시
    H = int(max(y, 60 * s))
    if int(cv.cget("width")) != W or int(cv.cget("height")) != H:
        cv.configure(width=W, height=H)
    cv.configure(bg=KEY if keyed else bg)

    # ---- 카드 바탕
    rounded(cv, 1, 1, W - 1, H - 1, 14 * s, fill=card, outline=acc if move else line,
            width=max(1, int((2 if move else 1) * s)))

    for op in ops:
        kind, oy = op[0], op[1]
        if kind == "head":
            x = P
            if d.get("show_title"):
                cv.create_oval(x, oy + 7 * s, x + 8 * s, oy + 15 * s, fill=acc, outline="")
                cv.create_text(x + 14 * s, oy + 11 * s, text=d.get("title", _t('엔지니어')), anchor="w",
                               fill=text, font=F(10, "bold"))
            if d.get("show_session") and d.get("session"):
                t = d["session"]
                col = d.get("session_color") or c("good")
                tid = cv.create_text(0, 0, text=t, font=F(8, "bold"))
                bx1, _, bx2, _ = cv.bbox(tid)
                cv.delete(tid)
                tw = bx2 - bx1
                x2 = W - P
                rounded(cv, x2 - tw - 16 * s, oy + 1 * s, x2, oy + 21 * s, 10 * s, fill=mix(bg, col, 0.22),
                        outline="")
                cv.create_text(x2 - 8 * s, oy + 11 * s, text=t, anchor="e", fill=col, font=F(8, "bold"))
        elif kind == "fuel":
            fu, lp = d.get("fuel_txt", "—"), d.get("laps_txt", "—")
            tid = cv.create_text(P, oy + 26 * s, text=fu, anchor="w", fill="#ffffff", font=F(26, "bold"))
            x2 = cv.bbox(tid)[2]
            cv.create_text(x2 + 4 * s, oy + 33 * s, text="L", anchor="w", fill=label, font=F(12, "bold"))
            cv.create_text(W - P, oy + 9 * s, text=_t('남은 랩'), anchor="e", fill=label, font=F(9))
            cv.create_text(W - P, oy + 32 * s, text=lp, anchor="e", fill=d.get("laps_color") or c("accent"),
                           font=F(20, "bold"))
        elif kind == "bar":
            bx1, bx2, by = P, W - P, oy + 4 * s
            bh = 10 * s
            rounded(cv, bx1, by, bx2, by + bh, bh / 2, fill=cell_bg, outline="")
            frac = d.get("fuel_frac")
            if frac is not None:
                fx = bx1 + (bx2 - bx1) * max(0.0, min(1.0, frac))
                if fx - bx1 > bh:
                    rounded(cv, bx1, by, fx, by + bh, bh / 2, fill=d.get("bar_color") or acc, outline="")
            need = d.get("need_frac")
            if need is not None and 0 < need <= 1:
                nx = bx1 + (bx2 - bx1) * need
                cv.create_rectangle(nx - 1 * s, by - 4 * s, nx + 1 * s, by + bh + 4 * s, fill="#ffffff", outline="")
                anchor = "e" if need > 0.75 else ("w" if need < 0.25 else "center")
                cv.create_text(nx, by + bh + 6 * s, text=_t('체커까지'), anchor={"e": "ne", "w": "nw"}.get(anchor, "n"),
                               fill="#c9d1db", font=F(8))
        elif kind == "strat":
            hot = d.get("strat_hot")
            col = acc if hot else c("text")
            rounded(cv, P, oy, W - P, oy + 42 * s, 10 * s, fill=mix(bg, acc, 0.16 if hot else 0.08), outline="")
            cv.create_rectangle(P, oy + 6 * s, P + 4 * s, oy + 36 * s, fill=acc, outline="")
            cv.create_text(P + 14 * s, oy + 12 * s, text=_t('전략'), anchor="w", fill=acc, font=F(8, "bold"))
            cv.create_text(P + 14 * s, oy + 29 * s, text=d.get("strat_txt", _t('계산 중')), anchor="w",
                           fill="#ffffff" if hot else col, font=F(12, "bold"))
            if d.get("strat_mode"):
                cv.create_text(W - P - 10 * s, oy + 21 * s, text=d["strat_mode"], anchor="e", fill=acc,
                               font=F(9, "bold"))
        elif kind == "cells":
            ids = op[2]
            n = 1 if ids == ["save"] else 2
            cw = (W - 2 * P - (G if n == 2 else 0)) / n
            for i, cid in enumerate(ids):
                lab, val, col = (d.get("cells") or {}).get(cid, (cid, "—", None))
                x1 = P + i * (cw + G)
                rounded(cv, x1, oy, x1 + cw, oy + 50 * s, 9 * s, fill=cell_bg, outline="")
                cv.create_text(x1 + 10 * s, oy + 14 * s, text=lab, anchor="w", fill=label, font=F(8))
                room = cw - 20 * s
                size = 14 if n == 2 else 13
                while size > 9 and F(size, "bold").measure(val) > room:      # 길면 글자를 줄여서 한 줄에
                    size -= 1
                font = F(size, "bold")
                while len(val) > 1 and font.measure(val) > room:
                    val = val[:-2] + "…"
                cv.create_text(x1 + 10 * s, oy + 34 * s, text=val, anchor="w", fill=col or text, font=font)
    cv.create_text(W - P, H - 6 * s, text=d.get("credit", ""), anchor="e", fill=mix(bg, "#ffffff", 0.25),
                   font=F(6))
    return W, H
