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


_CFG_LOCK = __import__("threading").Lock()


def update_config(values):
    """config.json에서 주어진 값만 바꿔 저장 (다른 값은 그대로).
    여러 곳에서 동시에 저장해도 파일이 깨지거나 다른 설정이 지워지지 않게: 잠금 + 임시 파일에 쓰고 바꿔치기.
    읽기에 실패하면(깨진 파일 등) 덮어쓰지 않음 → 키 · 설정을 잃지 않음."""
    import json
    import os
    import time as _time
    p = ensure_config()
    with _CFG_LOCK:
        data = None
        for _ in range(5):
            try:
                data = json.loads(p.read_text(encoding="utf-8-sig"))
                break
            except FileNotFoundError:
                data = {}
                break
            except Exception:
                _time.sleep(0.1)
        if not isinstance(data, dict):
            print("[설정] config.json을 읽지 못해서 이번 저장은 건너뜀 (기존 설정 보호)")
            return dict(values)
        data.update(values)
        tmp = p.with_name(p.name + ".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        for i in range(10):
            try:
                os.replace(tmp, p)
                break
            except OSError:
                if i == 9:
                    p.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
                    try:
                        tmp.unlink()
                    except OSError:
                        pass
                _time.sleep(0.05)
        return data
