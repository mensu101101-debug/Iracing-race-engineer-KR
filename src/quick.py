# -*- coding: utf-8 -*-
"""빠른 대답 — 자주 묻는 질문은 AI를 안 거치고 바로 대답 (0.01초, 틀릴 일 없음).

  라디오 체크 / 앞차·뒤차 몇 초 (클래스·전체·트랙) / 몇 랩 다운 / 연료 몇 랩 / 피트 언제 / 몇 등
그 밖의 질문(페이스 비교, 전략 고민, 지난 세션 기록 등)은 AI에게 넘김.
설정: config.json "quick_answers": false 로 끌 수 있음."""

import re


def _n(q):
    """띄어쓰기·물음표 빼고 비교 (음성인식 띄어쓰기가 들쭉날쭉해서)."""
    return re.sub(r"[\s?!.,~]", "", q or "")


def _car(c):
    num = f"{c.get('car_number')}번 " if c.get("car_number") else ""
    return f"{num}{c.get('name') or ''}".strip()


def _sec(v):
    return f"{v:.1f}초" if v is not None else "?"


def lap_say(t):
    """랩타임을 말로: 501.4 → '8분 21초 4', 58.31 → '58초 3'."""
    if not t:
        return "기록 없음"
    m, sec = divmod(float(t), 60)
    whole = int(sec)
    tenth = int(round((sec - whole) * 10))
    if tenth == 10:
        whole, tenth = whole + 1, 0
    body = f"{whole}초 {tenth}" if tenth else f"{whole}초"
    return f"{int(m)}분 {body}" if m >= 1 else body


def _diff_say(other, mine, what):
    if not other or not mine:
        return ""
    d = other - mine
    if abs(d) < 0.05:
        return f" {what} 너랑 거의 같아."
    return f" {what} 너보다 {abs(d):.1f}초 {'빨라' if d < 0 else '느려'}."


def _pace_answer(q, ctx, live):
    if not re.search(r"페이스|랩타임|몇초대|베스트|평균|몇분대|빨라|느려|빠르|느리", q):
        return None
    if re.search(r"사람들|다들|전체평균|클래스평균|평균몇등|내평균|평균순위", q):
        return None                                   # 전체 평균 질문 → AI (평균 랩타임 데이터)
    me = ctx.get("my_pace") or {}
    car, who = None, None
    num = re.search(r"(\d{1,3})번", q)
    if num:
        n = num.group(1)
        hits = [c for c in (ctx.get("_field_pace") or []) if c.get("num") == n]
        if not hits:
            return f"{n}번 차 랩 기록이 아직 없어."
        c = hits[0]
        car = {"name": c["name"], "car_number": c["num"], "last_lap_s": c["last_s"], "best_lap_s": c["best_s"],
               "avg5_s": c["avg5_s"]}
        who = ""
    elif re.search(r"선두|1등|리더", q):
        L = live.get("overall_leader" if "전체" in q else "class_leader")
        if L and L.get("is_me"):
            return "선두가 너야. 네 지난 랩 " + lap_say(me.get("last_s")) + "."
        car, who = L, ("전체" if "전체" in q else "클래스") + " 선두"
    elif re.search(r"앞차|앞에|뒤차|뒷차|뒤에", q):
        ahead = bool(re.search(r"앞", q))
        if "전체" in q:
            car = live.get("overall_ahead" if ahead else "overall_behind")
            who = "전체 순위 " + ("앞차" if ahead else "뒤차")
        elif re.search(r"트랙|바로|보이는", q):
            lst = live.get("on_track_ahead" if ahead else "on_track_behind") or []
            car = lst[0] if lst else None
            who = "트랙 위 " + ("앞차" if ahead else "뒤차")
        else:
            car = live.get("ahead_in_class" if ahead else "behind_in_class")
            who = "클래스 " + ("앞차" if ahead else "뒤차")
    elif re.search(r"^(내|나)|내페이스|나어때|내랩타임", q):
        if not me.get("last_s"):
            return None
        t = f"네 지난 랩 {lap_say(me.get('last_s'))}"
        if me.get("avg5_s"):
            t += f", 최근 5랩 평균 {lap_say(me['avg5_s'])}"
        if me.get("best_s"):
            t += f", 베스트 {lap_say(me['best_s'])}"
        return t + "."
    else:
        return None
    if not car:
        return f"{who}는 없어."
    name = f"{car.get('car_number')}번 {car.get('name') or ''}".strip() if car.get("car_number") else (car.get("name") or "")
    last, avg5, best = car.get("last_lap_s"), car.get("avg5_s"), car.get("best_lap_s")
    if not (last or avg5 or best):
        return f"{who} {name}는 아직 랩 기록이 없어."
    t = f"{who} {name}".strip() + f", 지난 랩 {lap_say(last)}"
    if avg5:
        t += f", 최근 5랩 평균 {lap_say(avg5)}"
    if best:
        t += f", 베스트 {lap_say(best)}"
    t += "."
    if avg5 and me.get("avg5_s"):
        t += _diff_say(avg5, me["avg5_s"], "평균")
    elif last and me.get("last_s"):
        t += _diff_say(last, me["last_s"], "지난 랩")
    return t


def _strategy_label(o):
    stops = o.get("stops") or 0
    kind = "세이브" if (o.get("saving_per_lap") or 0) > 0.005 else "풀푸시"
    return kind, ("피트 없이 끝까지" if stops == 0 else f"피트 {stops}번")


def _strategy_answer(ctx):
    st = ctx.get("strategy") or {}
    opts = {o.get("key"): o for o in st.get("options") or []}
    cur = opts.get(st.get("current")) or opts.get(st.get("recommended"))
    if not cur:
        return None
    kind, stops = _strategy_label(cur)
    rec = opts.get(st.get("recommended"))
    nxt = ctx.get("next_pit") or {}
    n = cur.get("stops") or 0
    if n and nxt.get("at_end_of_lap") is not None:
        pit = f"다음 피트는 {nxt['laps_after_this_lap']}랩 뒤, {nxt['at_end_of_lap']}랩 끝."
        pit = (f"피트 {n}번, " if n > 1 else "") + pit
    elif n == 0 and (cur.get("saving_per_lap") or 0) > 0.005:
        pit = f"피트 없이 끝까지, 랩당 {cur['saving_per_lap']:.2f}리터 아껴."
    else:
        pit = f"{stops}."
    if rec and rec is not cur:
        rkind, rstops = _strategy_label(rec)
        return f"지금은 {kind}. {pit} 추천은 {rkind}, {rstops}."
    return f"{kind} 추천. {pit}"


def answer(question, ctx):
    """바로 대답할 수 있으면 문장을, 아니면 None (→ AI)."""
    from i18n import is_en
    if is_en():
        import quick_en
        return quick_en.answer(question, ctx)
    q = _n(question)
    if not q or not ctx or not ctx.get("connected", True):
        return None

    # ---- 심심해 / 재밌는 얘기 → 모터스포츠 TMI
    if re.search(r"심심|지루|재밌는(얘기|이야기|거)|재미있는(얘기|이야기|거)|tmi|티엠아이|잡학|썰풀|썰좀|아무얘기|아무이야기", q.lower()):
        import tmi
        return tmi.pick()

    # ---- 라디오 체크
    if re.search(r"(라디오|무전|오디오|레디오)(체크|테스트)|잘들려|들려$|들리나|들리냐|들리니", q):
        return "라디오 체크, 잘 들려."

    live = ctx.get("live_gaps") or {}
    pace_words = r"페이스|빨라|느려|빠르|느리|랩타임|따라잡|좁혀|벌어"

    # ---- 데미지
    if re.search(r"데미지|대미지|파손|부서|망가|수리|차상태|차괜찮|고장", q):
        d = ctx.get("damage")
        if d is None:
            return None
        from hazard import damage_say
        return damage_say(d, d.get("pace_note"))

    # ---- 인시던트
    if re.search(r"인시던트|인시|사고점수|사고몇|몇엑스|몇x", q):
        inc = ctx.get("incidents") or {}
        n = inc.get("team") if inc.get("team") is not None else inc.get("mine")
        if n is None:
            return None
        who = "팀 " if inc.get("team") is not None else ""
        t = f"{who}인시던트 {n}개야."
        if inc.get("limit"):
            left = inc["limit"] - n
            t += f" 한도 {inc['limit']}개, {max(left, 0)}개 남았어." if left > 0 else f" 한도 {inc['limit']}개 넘었어."
        return t

    # ---- 전략 추천 (짧고 명확하게: "풀푸시 추천. 피트는 13랩 뒤, 21랩 끝.")
    if re.search(r"전략|작전|어떻게달려|어떻게할까|푸시할까|아껴야|세이브해야", q) \
            and not re.search(r"왜|이유|설명|바꿔|바꾸|로해|으로해|로가|으로가|비교|차이", q):
        sa = _strategy_answer(ctx)
        if sa:
            return sa

    # ---- 다른 차 페이스 (앞차·뒤차·선두·"21번")
    pa = _pace_answer(q, ctx, live)
    if pa:
        return pa

    # ---- 몇 랩 다운 / 선두와 차이
    if re.search(r"(몇랩|랩)(다운|뒤처|뒤쳐|뒤져|차이)|랩다운|선두(랑|와|하고)?(몇|차이)|1등(이랑|과|하고)?(몇|차이)", q) \
            and not re.search(pace_words, q):
        overall = "전체" in q
        L = live.get("overall_leader" if overall else "class_leader")
        if not L:
            return None
        scope = "전체" if overall else "클래스"
        if L.get("is_me"):
            return f"네가 {scope} 선두야."
        if L.get("laps_down", 0) >= 1:
            return f"{scope} 선두 기준 {L['laps_down']}랩 다운이야. 선두는 {_car(L)}."
        return f"{scope} 선두랑 같은 랩이야. 선두 {_car(L)}, {_sec(L.get('gap_s'))} 앞."

    # ---- 앞차 / 뒤차 간격
    m = re.search(r"(앞차|앞에차|앞에있는차|앞|뒤차|뒷차|뒤에차|뒤에있는차|뒤)", q)
    if m and re.search(r"몇초|차이|간격|거리|갭|떨어져", q) and not re.search(pace_words, q):
        ahead = m.group(1).startswith("앞")
        if "전체" in q or "모든클래스" in q or "클래스상관없이" in q:
            scope, key = "전체 순위", "overall_ahead" if ahead else "overall_behind"
            car = live.get(key)
        elif re.search(r"트랙|바로|보이는|물리적", q):
            scope, key = "트랙 위", "on_track_ahead" if ahead else "on_track_behind"
            lst = live.get(key) or []
            car = lst[0] if lst else None
        else:
            scope, key = "클래스", "ahead_in_class" if ahead else "behind_in_class"
            car = live.get(key)
        word = "앞" if ahead else "뒤"
        if not car:
            return f"{scope} {word}차는 없어." if scope != "클래스" else (
                "클래스 선두야. 앞차 없어." if ahead else "클래스 꼴찌야. 뒤차 없어.")
        text = f"{scope} {word}차 {_car(car)}, {_sec(car.get('gap_s'))} {word}."
        if car.get("in_pit"):
            text += " 지금 피트에 있어."
        elif scope == "트랙 위" and car.get("laps", 0) > 0:      # 랩 앞섬/랩다운은 트랙 위 차에만 의미 있음
            text += " 한 랩 앞선 차라서 순위 경쟁 상대는 아니야."
        elif scope == "트랙 위" and car.get("laps", 0) < 0:
            text += " 랩다운 차라서 순위 경쟁 상대는 아니야."
        trend = ctx.get("gap_trend") if scope == "클래스" else (ctx.get("track_trend") if scope == "트랙 위" else None)
        ch = (trend or {}).get("ahead_change_s" if ahead else "behind_change_s")
        if ch is not None and abs(ch) >= 0.2 and (trend or {}).get("over_seconds", 0) >= 10 and scope == "클래스":
            text += f" 최근 {trend['over_seconds']:.0f}초 동안 {abs(ch):.1f}초 {'좁혀졌어' if ch < 0 else '벌어졌어'}."
        return text

    # ---- 피트 언제
    if re.search(r"(피트|박스)(언제|몇랩|들어가|인)", q) or re.search(r"언제(피트|박스)", q):
        p = ctx.get("next_pit", "없음")
        if p == "없음":
            return None
        if p is None:
            return "남은 연료로 끝까지 가. 피트 안 들어가도 돼."
        after = p["laps_after_this_lap"]
        when = "이번 랩 끝에 피트야." if after <= 0 else f"{after}랩 뒤, {p['at_end_of_lap']}랩 끝에 피트야."
        add = p.get("fuel_to_add_l")
        return when + (f" 주유 {add:.0f}리터." if add else "")

    # ---- 연료 몇 랩
    if "연료" in q and re.search(r"몇랩|얼마|남았|남아|몇리터|충분|모자", q) and "아껴" not in q and "세이브" not in q:
        fuel = ctx.get("fuel_l")
        fpl = (ctx.get("fuel_per_lap") or {}).get("avg")
        if fuel is None:
            return None
        text = f"연료 {fuel:.1f}리터"
        if fpl:
            text += f", 지금 페이스로 {fuel / fpl:.1f}랩 분량 남았어."
        else:
            text += " 남았어. 소모량은 아직 계산 중이야."
        p = ctx.get("next_pit", "없음")
        if isinstance(p, dict):
            after = p["laps_after_this_lap"]
            text += " 피트는 이번 랩 끝." if after <= 0 else f" 피트는 {after}랩 뒤야."
        elif p is None:
            text += " 끝까지 충분해."
        return text

    # ---- 순위
    if re.search(r"몇등|몇위|순위|포지션", q) and not re.search(r"앞차|뒤차|지난|저번|퀄리|예선", q):
        cp, op = ctx.get("class_position"), live.get("overall_pos") or ctx.get("position")
        if not cp:
            return None
        return f"클래스 {cp}위" + (f", 전체 {op}위야." if op else "야.")
    return None
