# iRacing Race Engineer KR

iRacing용 **한국어 AI 레이스 엔지니어 + 연료 계산기 + Relative** 오버레이.

> 제작: **서민수** (TRL Racing / TorqueLINE Racing)
> Discord **@chiyokokutsuki** · iRacing **Minsoo Seo**
> 문의·버그 제보는 Discord로. **무단 재배포 금지** — [LICENSE.txt](LICENSE.txt) 참고

## 주요 기능

- **연료 창**: 남은 연료(L·랩), 평균 / 지난 5랩 / 퀄리 소모량, 현재 전략, 목표 소모량(초록·빨강), 다음 피트 랩과 주유량, 스틴트 배분, 연료를 아낄 브레이킹 구간
- **Relative 창**: 트랙 위 앞 3대 · 나 · 뒤 3대, 실시간 간격, 랩 앞(빨강) · 랩다운(파랑) · 피트(회색) 구분, iRating · 라이선스
- **전략 계산**: 풀푸시 / 세이브(피트 1회 줄이기)를 예상 손실 시간과 연료 위험도로 비교해서 *가장 안정적이면서 이득 보는* 쪽을 추천
- **음성 알림**: 피트 2랩 전 · 피트 랩 · 마지막 구간, 세이브 목표 확인, 연료 위험 경고 (Microsoft 신경망 한국어 음성)
- **AI 레이스 엔지니어**: Stream Deck 버튼을 누르고 말하면 대답
  - "전략 뭐 할까?", "어디서 아껴?", "트랙 앞차 페이스 어때?", "클래스 뒤차 붙고 있어?"
  - 음성인식은 내 PC에서 처리 (무료), AI는 Groq · Gemini 무료 API (한도 초과 시 자동으로 다음 AI)

## 받기

오른쪽 **Releases**에서 최신 `iRacing_Race_Engineer_KR_v*.zip`을 받아 압축을 풀면 끝. 파이썬 설치는 필요 없어요.

## 처음 설정

1. `iRacing_Race_Engineer.exe`(또는 `1_실행_iRacing.bat`)를 처음 실행하면 **설정 창**이 떠요.
2. "키 발급 사이트 열기" → 무료 키 복사 → 붙여넣기 → "연결 테스트" → "저장하고 시작"
   - Groq (기본): <https://console.groq.com/keys>
   - Gemini (예비): <https://aistudio.google.com/apikey>
   - 나중에 다시 바꾸려면 `0_설정.bat` 또는 연료 창 오른쪽 클릭 → 설정
3. iRacing 화면 모드를 **테두리 없는 창(Borderless Windowed)** 으로
4. Stream Deck: 시스템 → 단축키 → ▼ 에서 F13(질문) · F14(브리핑) · F15(풀푸시) · F16(세이브) · F17(음소거)
   - 키는 설정 창 **단축키** 탭에서 바꿀 수 있어요

## 설정 창 (`0_설정.bat` 또는 연료 창 오른쪽 클릭 → 설정)

| 탭 | 설정 |
| --- | --- |
| AI 키 | 키 발급 사이트 열기, 붙여넣기, 연결 테스트 |
| 단축키 | 질문 · 브리핑 · 풀푸시 · 세이브 · 음소거 키 (목록에서 고르거나 버튼을 직접 눌러 지정) |
| 소리 | 목소리가 나올 장치(헤드셋/스피커), 목소리 종류, 말 속도, 볼륨, 무전 효과, 미리 듣기 |
| 마이크 | 질문할 때 쓸 마이크, 마이크 테스트, 음성인식 정확도 |

저장하면 실행 중에도 바로 적용돼요.

## 업데이트

켤 때 새 버전이 있는지 GitHub에서 확인해요. 새 버전이 있으면 알림 창에서 **지금 업데이트**를 누르면
받아서 바꾸고 다시 켜 줘요. `config.json`(키·설정)과 `data` 폴더(주행 기록)는 그대로 남아요.
연료 창 오른쪽 클릭 → **업데이트 확인**으로 직접 확인할 수도 있어요.

자세한 내용은 zip 안의 `사용법.txt`.

> ⚠️ API 키는 비밀번호와 같아요. `config.json`을 공유하거나 이 저장소에 올리지 마세요.

## 직접 실행 (개발용)

파이썬 3.12가 필요해요: <https://www.python.org/downloads/windows/> (설치할 때 "Add python.exe to PATH" 체크)

```
py -3.12 -m pip install -r requirements.txt
py -3.12 src/main.py --sim --type
```

main에 push하면 GitHub Actions가 Windows EXE를 만들어 Releases에 올립니다 (버전은 `src/credits.py`의 `VERSION`).

## 로드맵

지금까지 만든 것과 앞으로 만들 것은 [ROADMAP.md](ROADMAP.md)에 정리돼 있어요.

## 알려진 한계

- 연료 계산은 **내가 운전할 때만**. 팀원 데이터 공유는 다음 버전 예정
- "몇 m 일찍 리프트 · 몇 초 손해"는 추정치
- 피트 손실 시간(`pit_loss_s`)과 주유 속도(`refuel_rate_lps`)는 트랙마다 직접 측정해서 넣어야 정확함
