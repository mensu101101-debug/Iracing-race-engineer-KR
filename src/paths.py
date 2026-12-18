# -*- coding: utf-8 -*-
"""파일 위치: 파이썬으로 실행할 때와 EXE로 실행할 때 모두 같은 규칙.
- APP_DIR: 사용자가 고치는 파일(config.json, corners.json)과 기록(data 폴더)이 있는 곳
           → EXE면 iRacing_Race_Engineer.exe가 있는 폴더, 파이썬이면 이 소스 폴더
- RES_DIR: 프로그램에 같이 묶여 있는 기본 파일(config.example.json 등)"""

import shutil
import sys
from pathlib import Path

FROZEN = getattr(sys, "frozen", False)
APP_DIR = Path(sys.executable).resolve().parent if FROZEN else Path(__file__).resolve().parent
RES_DIR = Path(getattr(sys, "_MEIPASS", APP_DIR))
DATA_DIR = APP_DIR / "data"


def resource(name):
    """APP_DIR에 있으면 그걸, 없으면 묶여 있는 기본 파일을."""
    p = APP_DIR / name
    if p.exists():
        return p
    for base in (RES_DIR, APP_DIR.parent):
        q = base / name
        if q.exists():
            return q
    return p


def ensure_config():
    """config.json이 없으면 config.example.json을 복사해서 만들어 줌 (처음 실행)."""
    cfg = APP_DIR / "config.json"
    if not cfg.exists():
        example = resource("config.example.json")
        if example.exists():
            shutil.copy(example, cfg)
            print(f"[설정] config.json을 새로 만들었어: {cfg}")
            print("[설정] AI 질문을 쓰려면 config.json에 Groq 또는 Gemini 무료 키를 넣어줘 (README 참고).")
    return cfg


def update_config(values):
    """config.json에서 주어진 값만 바꿔 저장 (다른 값은 그대로)."""
    import json
    p = ensure_config()
    try:
        data = json.loads(p.read_text(encoding="utf-8-sig"))
    except Exception:
        data = {}
    data.update(values)
    p.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return data
