# -*- coding: utf-8 -*-
"""레이스 단어집 — 음성인식이 무전 용어를 더 잘 알아듣게.

AI를 새로 학습시키는 대신, 같은 효과를 내는 세 가지를 함:
  1) 힌트: 음성인식에 "이런 말이 나올 거야"라고 레이스 용어가 들어간 예시 문장을 미리 줌
  2) 고쳐 듣기: 자주 틀리는 말을 바로잡음 (예: 오디오 체크 → 라디오 체크)
  3) 비슷한 말 맞추기: 단어집에 있는 말과 자음·모음이 거의 같으면 그 말로 바꿈
     (예: 세이프티 가 → 세이프티카, 언더 컷트 → 언더컷)
사용자가 설정 → 단어집에서 자기 말(팀원 이름, 별명, 코너 이름 등)과 고쳐 듣기를 추가할 수 있음."""

import re
import time

from paths import DATA_DIR

TRANSCRIPT_LOG = DATA_DIR / "transcripts.txt"

# 단어집에 넣어 둔 레이스 용어 (비슷하게 들리면 이걸로 맞춤 — 3글자 이상만)
BUILTIN_TERMS = [
    "라디오 체크", "박스 박스", "피트 인", "피트 레인", "피트 스톱", "피트 윈도우", "언더컷", "오버컷",
    "스틴트", "세이브", "풀푸시", "리프트앤코스트", "연료", "랩타임", "베스트 랩", "섹터", "델타",
    "앞차", "뒤차", "클래스", "전체", "선두", "백마커", "랩다운", "블루 플래그", "옐로 플래그",
    "풀코스 옐로", "세이프티카", "페이스카", "리스타트", "그린 플래그", "체커", "마지막 랩", "페널티",
    "드라이브스루", "스톱앤고", "인시던트", "타이어", "타이어 마모", "타이어 온도", "콜드 타이어",
    "언더스티어", "오버스티어", "브레이크 밸런스", "트랙션 컨트롤", "드래프트", "슬립스트림", "더티 에어",
    "포지션", "퀄리", "예선", "폴 포지션", "드라이버 교대", "스포터", "카 레프트", "카 라이트",
    "쓰리 와이드", "뉘르부르크링", "노르트슐라이페", "멀티 클래스", "브리핑", "페이스", "몇 랩 다운",
]

# 자주 틀리는 말 → 맞는 말 (그대로 바꿈)
BUILTIN_FIXES = {
    "오디오 체크": "라디오 체크", "레디오 체크": "라디오 체크", "라디오체크": "라디오 체크",
    "라디오 첵": "라디오 체크", "레이디오": "라디오",
    "박스박스": "박스 박스", "팍스 팍스": "박스 박스",
    "핏 인": "피트 인", "피드 인": "피트 인", "피트인": "피트 인", "핏인": "피트 인",
    "핏 스탑": "피트 스톱", "피트 스탑": "피트 스톱", "핏스탑": "피트 스톱",
    "풀 푸시": "풀푸시", "풀 푸쉬": "풀푸시", "풀푸쉬": "풀푸시",
    "리프트 앤 코스트": "리프트앤코스트", "리프트 앤드 코스트": "리프트앤코스트",
    "언더 컷": "언더컷", "오버 컷": "오버컷", "언더컷트": "언더컷", "오버컷트": "오버컷", "언더 컷트": "언더컷", "스텐트": "스틴트", "스틴드": "스틴트",
    "랩 타임": "랩타임", "렙타임": "랩타임", "렙 타임": "랩타임", "백 마커": "백마커", "빽마커": "백마커",
    "랩 다운": "랩다운", "렙다운": "랩다운", "렙 다운": "랩다운",
    "클라스": "클래스", "뒷차": "뒤차", "앞 차": "앞차", "뒤 차": "뒤차",
    "세이프티 카": "세이프티카", "세이프 티카": "세이프티카", "페이스 카": "페이스카",
    "드라이브 스루": "드라이브스루", "스탑 앤 고": "스톱앤고", "스톱 앤 고": "스톱앤고",
    "언더 스티어": "언더스티어", "오버 스티어": "오버스티어",
    "퀄리파잉": "퀄리", "퀄리 파잉": "퀄리", "슬립 스트림": "슬립스트림",
}

# AI(대화 모델)에게 주는 용어 뜻 (짧게)
LLM_GLOSSARY = ("용어: 박스=이번 랩 피트 들어와, 언더컷=상대보다 먼저 피트해서 앞서기, 오버컷=늦게 피트해서 앞서기, "
                "스틴트=피트와 피트 사이, 백마커=랩다운 차, 리프트앤코스트=브레이크 전에 가속 떼고 굴러가기, "
                "더티에어=앞차 뒤 난기류, 델타=베스트 대비 차이.")

# 음성인식 힌트용 예시 문장 (목록 말고 문장으로 줘야 쉼표 없이 문장으로 나옴)
HINT_SENTENCES = (
    "라디오 체크. 클래스 앞차랑 몇 초 차이야? 전체 클래스에서 뒤차 몇 초야? 트랙 위 앞차 페이스 어때? "
    "나 몇 랩 다운이야? 연료 몇 랩 남았어? 피트 언제 들어가? 박스 박스. 세이브할까 풀푸시할까? "
    "언더컷 되겠어? 백마커 블루 플래그 줘. 세이프티카 나왔어? 지난 레이스 1등 랩타임 알려줘."
)


# ---------------------------------------------------------------- 한글 자모 비교
_CHO = "ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ"
_JUNG = "ㅏㅐㅑㅒㅓㅔㅕㅖㅗㅘㅙㅚㅛㅜㅝㅞㅟㅠㅡㅢㅣ"
_JONG = " ㄱㄲㄳㄴㄵㄶㄷㄹㄺㄻㄼㄽㄾㄿㅀㅁㅂㅄㅅㅆㅇㅈㅊㅋㅌㅍㅎ"


def jamo(s):
    out = []
    for ch in s:
        c = ord(ch) - 0xAC00
        if 0 <= c < 11172:
            out += [_CHO[c // 588], _JUNG[(c % 588) // 28]]
            if c % 28:
                out.append(_JONG[c % 28])
        else:
            out.append(ch.lower())
    return out


def _dist(a, b, limit):
    """편집 거리 (limit 넘으면 바로 limit+1)."""
    if abs(len(a) - len(b)) > limit:
        return limit + 1
    prev = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        cur = [i] + [0] * len(b)
        best = cur[0]
        for j, y in enumerate(b, 1):
            cur[j] = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (x != y))
            best = min(best, cur[j])
        if best > limit:
            return limit + 1
        prev = cur
    return prev[-1]


def _syllables(s):
    return len(re.sub(r"\s", "", s))


PARTICLE = re.compile(r"^(은|는|이|가|을|를|에|에서|으로|로|랑|이랑|하고|도|만|야|이야|요|까지|부터|의)?$")


class Glossary:
    def __init__(self, cfg):
        self.cfg = cfg

    # -------------------------------------------------- 설정에서 읽기
    def terms(self):
        user = [t.strip() for t in (self.cfg.get("glossary_terms") or []) if t and t.strip()]
        return user + BUILTIN_TERMS

    def fixes(self):
        f = dict(BUILTIN_FIXES)
        f.update({k.strip(): v.strip() for k, v in (self.cfg.get("glossary_fixes") or {}).items()
                  if k and k.strip() and v is not None})
        return f

    # -------------------------------------------------- 1) 힌트
    def stt_prompt(self, names=None, limit=420):
        """음성인식 힌트. 사용자 단어 → 지금 세션 사람 이름 → 기본 문장 순 (너무 길면 잘림)."""
        parts = []
        user = [t for t in (self.cfg.get("glossary_terms") or []) if t and t.strip()]
        if user:
            parts.append(" ".join(user[:25]) + " 얘기야.")
        if names:
            parts.append(" ".join(names[:8]) + " 차.")
        parts.append(HINT_SENTENCES)
        text = " ".join(parts)
        return text[:limit]

    # -------------------------------------------------- 2) + 3) 고치기
    def correct(self, text):
        if not text:
            return text
        t = text
        for wrong, right in sorted(self.fixes().items(), key=lambda kv: -len(kv[0])):   # 긴 것부터
            if wrong and wrong in t:
                t = t.replace(wrong, right)
        if self.cfg.get("glossary_fuzzy", True):
            t = self._fuzzy(t)
        return re.sub(r"\s+", " ", t).strip()

    def _fuzzy(self, text):
        """단어집의 3글자 이상 말과 자모가 거의 같은 부분을 그 말로 바꿈 (뒤에 붙은 조사는 그대로)."""
        cands = []
        for term in self.terms():
            key = re.sub(r"\s", "", term)
            n = len(key)
            if n < 3 or not re.search(r"[가-힣]", key):
                continue
            cands.append((term, key, n, jamo(key)))
        tokens = text.split(" ")
        out, i = [], 0
        while i < len(tokens):
            done = False
            for span in (3, 2, 1):                      # 띄어쓰기가 틀려도 맞추려고 2~3단어도 붙여서 봄
                if i + span > len(tokens):
                    continue
                joined = "".join(tokens[i:i + span])
                for term, key, n, kj in cands:
                    if len(joined) < n:
                        continue
                    head, tail = joined[:n], joined[n:]
                    if head == key:
                        if span > 1 and PARTICLE.match(tail):   # 정확히 같은데 띄어쓰기만 다름 → 붙이기
                            out.append(term + tail)
                            i += span
                            done = True
                        break
                    if not PARTICLE.match(tail):
                        continue
                    limit = 1 if n <= 4 else 2              # 3~4글자는 자모 1개, 5글자 이상은 2개까지 틀려도
                    hj = jamo(head)
                    if _dist(hj, kj, limit) <= limit and hj[0] == kj[0]:   # 첫소리는 같아야 (엉뚱한 말 방지)
                        out.append(term + tail)
                        i += span
                        done = True
                        break
                if done:
                    break
            if not done:
                out.append(tokens[i])
                i += 1
        return " ".join(out)


def log_transcript(text, engine=""):
    """알아들은 질문을 기록 (설정 → 단어집에서 보고 고쳐 듣기에 추가할 수 있게)."""
    try:
        TRANSCRIPT_LOG.parent.mkdir(parents=True, exist_ok=True)
        lines = []
        if TRANSCRIPT_LOG.exists():
            lines = TRANSCRIPT_LOG.read_text(encoding="utf-8").splitlines()[-199:]
        lines.append(f"{time.strftime('%m-%d %H:%M')}\t{engine}\t{text}")
        TRANSCRIPT_LOG.write_text("\n".join(lines) + "\n", encoding="utf-8")
    except Exception:
        pass


def recent_transcripts(n=30):
    try:
        lines = TRANSCRIPT_LOG.read_text(encoding="utf-8").splitlines()
    except Exception:
        return []
    out = []
    for l in reversed(lines[-n:]):
        parts = l.split("\t")
        if len(parts) >= 3:
            out.append({"time": parts[0], "engine": parts[1], "text": parts[2]})
    return out
