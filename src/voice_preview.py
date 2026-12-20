# -*- coding: utf-8 -*-
"""한국어 음성 미리 듣기: 사용할 수 있는 목소리를 하나씩 들려줌."""
from i18n import _t, _f  # noqa: E402  (언어: 한국어/English)
import asyncio
import json
from pathlib import Path

import edge_tts

from voice import EdgeTTS, play, radio_filter

SAMPLE = _t('이번 랩 박스, 박스. 연료 사십오 리터 넣을 거야. 앞차랑 일 점 이 초.')


async def ko_voices():
    vs = await edge_tts.list_voices()
    return [v for v in vs if v["Locale"].startswith("ko-")]


def main():
    from paths import ensure_config
    cfg = json.loads(ensure_config().read_text(encoding="utf-8-sig"))
    voices = asyncio.run(ko_voices())
    print(f"한국어 목소리 {len(voices)}개\n")
    for v in voices:
        name = v["ShortName"]
        print(f"▶ {name}  ({'남자' if v['Gender'] == 'Male' else '여자'})")
        try:
            tts = EdgeTTS()
            audio, sr = tts.synth(SAMPLE, name, cfg.get("edge_rate", "+10%"), "+0%")
            play(audio, sr)
            print("   무전 효과 켠 버전")
            play(radio_filter(audio, sr), sr)
        except Exception as e:
            print(f"   재생 실패: {e}")
        input(_t('   다음 목소리 → 엔터'))
    print("\n마음에 드는 이름(예: ko-KR-InJoonNeural)을 config.json의 \"edge_voice\"에 적으세요.")
    print("무전 효과를 쓰려면 \"radio_effect\": true")
    input(_t('엔터를 누르면 닫힘'))


if __name__ == "__main__":
    main()
