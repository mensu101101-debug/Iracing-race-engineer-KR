# -*- coding: utf-8 -*-
"""언어 (한국어 / English).
- 코드 안의 한국어 문장은 _t("...") / _f("... {0} ...", 값) 로 감싸 있음
- 영어면 i18n_en.json(한국어 → 영어 사전)에서 찾아서 바꿈. 사전에 없으면 한국어 그대로
- 언어는 프로그램이 시작할 때 config.json의 "language"로 정해짐 → 바꾸면 다시 시작"""
import json
import os
import sys
from pathlib import Path

LANG = "ko"
EN = {}


def _app_dir():
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


def _res(name):
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    p = base / name
    if not p.exists():
        p = Path(__file__).resolve().parent / name
    return p


def _load():
    global LANG, EN
    lang = os.environ.get("RE_LANG")
    if not lang:
        try:
            cfg = json.loads((_app_dir() / "config.json").read_text(encoding="utf-8-sig"))
            lang = cfg.get("language")
        except Exception:
            lang = None
    LANG = "en" if str(lang or "").lower().startswith("en") else "ko"
    if LANG == "en":
        try:
            EN = json.loads(_res("i18n_en.json").read_text(encoding="utf-8"))
        except Exception as e:
            print(f"[language] i18n_en.json: {e}")
            EN = {}


def is_en():
    return LANG == "en"


def _t(s):
    """한국어 문장 → 지금 언어"""
    if LANG != "en" or not isinstance(s, str):
        return s
    return EN.get(s, s)


def _f(tmpl, *args):
    """자리표시({0} {1:.1f} ...)가 있는 문장 → 지금 언어로 바꾸고 값 채우기"""
    t = _t(tmpl)
    try:
        return t.format(*args)
    except Exception:
        try:
            return tmpl.format(*args)
        except Exception:
            return tmpl


_load()
