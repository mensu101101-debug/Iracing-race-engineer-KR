# -*- coding: utf-8 -*-
"""소리 장치(스피커·헤드셋·마이크) 목록과 찾기.
config.json에는 장치 '이름'을 저장함 (장치 번호는 USB를 꽂고 뺄 때마다 바뀌어서).
이름이 같은 장치가 여러 방식(MME, WASAPI 등)으로 보이면 Windows 기본 방식(MME)을 우선."""
from i18n import _t, _f  # noqa: E402  (언어: 한국어/English)

DEFAULT = _t('Windows 기본 장치')
_PREFER = ["MME", "Windows DirectSound", "Windows WASAPI", "Windows WDM-KS"]


def list_devices(kind):
    """kind = 'output' 또는 'input'. [이름, ...] (중복 이름은 하나만)."""
    try:
        import sounddevice as sd
        devs = sd.query_devices()
        apis = sd.query_hostapis()
    except Exception:
        return [DEFAULT]
    key = "max_output_channels" if kind == "output" else "max_input_channels"
    names = []
    for d in devs:
        if d[key] <= 0:
            continue
        api = apis[d["hostapi"]]["name"]
        if api == "Windows WDM-KS":          # 이 방식은 다른 프로그램과 같이 못 쓰는 경우가 많아서 뺌
            continue
        if d["name"] not in names:
            names.append(d["name"])
    return [DEFAULT] + names


def resolve(name, kind):
    """저장된 이름 → sounddevice 장치 번호 (없으면 None = Windows 기본)."""
    if not name or name == DEFAULT:
        return None
    try:
        import sounddevice as sd
        devs = sd.query_devices()
        apis = sd.query_hostapis()
    except Exception:
        return None
    key = "max_output_channels" if kind == "output" else "max_input_channels"
    found = [(i, apis[d["hostapi"]]["name"]) for i, d in enumerate(devs) if d["name"] == name and d[key] > 0]
    if not found:
        print(f"[소리] '{name}' 장치를 못 찾음 → Windows 기본 장치 사용")
        return None
    found.sort(key=lambda x: _PREFER.index(x[1]) if x[1] in _PREFER else 99)
    return found[0][0]
