# -*- coding: utf-8 -*-
"""Quick answers in English (same job as quick.py, which matches Korean questions).

  radio check / gap ahead·behind (class·overall·track) / laps down / fuel laps / when to pit / position
Everything else (strategy discussion, past sessions, ...) goes to the AI."""

import re


def _n(q):
    """lower case, punctuation removed, single spaces (speech recognition is messy)."""
    q = re.sub(r"[?!.,~']", " ", (q or "").lower())
    return re.sub(r"\s+", " ", q).strip()


def _car(c):
    num = f"number {c.get('car_number')} " if c.get("car_number") else ""
    return f"{num}{c.get('name') or ''}".strip()


def _sec(v):
    return f"{v:.1f} seconds" if v is not None else "unknown"


def lap_say(t):
    """501.4 → '8 minutes 21.4', 58.31 → '58.3'."""
    if not t:
        return "no time"
    m, sec = divmod(float(t), 60)
    return f"{int(m)} minute{'s' if int(m) > 1 else ''} {sec:04.1f}" if m >= 1 else f"{sec:.1f}"


def _diff_say(other, mine, what):
    if not other or not mine:
        return ""
    d = other - mine
    if abs(d) < 0.05:
        return f" {what} about the same as you."
    return f" {what} {abs(d):.1f} {'faster' if d < 0 else 'slower'} than you."


def _pace_answer(q, ctx, live):
    if not re.search(r"pace|lap ?time|best|average|faster|slower|quick|how fast", q):
        return None
    if re.search(r"everyone|field|class average|overall average|my rank|rank by", q):
        return None                                   # field average questions → AI
    me = ctx.get("my_pace") or {}
    car, who = None, None
    num = re.search(r"(?:car|number|#)\s*(\d{1,3})\b", q)
    if num:
        n = num.group(1)
        hits = [c for c in (ctx.get("_field_pace") or []) if c.get("num") == n]
        if not hits:
            return f"No lap times for number {n} yet."
        c = hits[0]
        car = {"name": c["name"], "car_number": c["num"], "last_lap_s": c["last_s"], "best_lap_s": c["best_s"],
               "avg5_s": c["avg5_s"]}
        who = ""
    elif re.search(r"leader|p1\b|first place", q):
        L = live.get("overall_leader" if "overall" in q else "class_leader")
        if L and L.get("is_me"):
            return "You're the leader. Your last lap " + lap_say(me.get("last_s")) + "."
        car, who = L, ("overall" if "overall" in q else "class") + " leader"
    elif re.search(r"ahead|in front|behind", q):
        ahead = bool(re.search(r"ahead|in front", q))
        if "overall" in q:
            car = live.get("overall_ahead" if ahead else "overall_behind")
            who = "overall car " + ("ahead" if ahead else "behind")
        elif re.search(r"track|right|physical", q):
            lst = live.get("on_track_ahead" if ahead else "on_track_behind") or []
            car = lst[0] if lst else None
            who = "car " + ("ahead" if ahead else "behind") + " on track"
        else:
            car = live.get("ahead_in_class" if ahead else "behind_in_class")
            who = "class car " + ("ahead" if ahead else "behind")
    elif re.search(r"\bmy\b|\bme\b|how am i", q):
        if not me.get("last_s"):
            return None
        t = f"Your last lap {lap_say(me.get('last_s'))}"
        if me.get("avg5_s"):
            t += f", last 5 average {lap_say(me['avg5_s'])}"
        if me.get("best_s"):
            t += f", best {lap_say(me['best_s'])}"
        return t + "."
    else:
        return None
    if not car:
        return f"No {who}."
    name = _car(car)
    last, avg5, best = car.get("last_lap_s"), car.get("avg5_s"), car.get("best_lap_s")
    if not (last or avg5 or best):
        return f"{who} {name} has no lap times yet.".strip().capitalize()
    t = f"{who} {name}".strip() + f", last lap {lap_say(last)}"
    if avg5:
        t += f", last 5 average {lap_say(avg5)}"
    if best:
        t += f", best {lap_say(best)}"
    t = t[:1].upper() + t[1:] + "."
    if avg5 and me.get("avg5_s"):
        t += _diff_say(avg5, me["avg5_s"], "On average")
    elif last and me.get("last_s"):
        t += _diff_say(last, me["last_s"], "Last lap")
    return t


def _strategy_label(o):
    stops = o.get("stops") or 0
    kind = "save" if (o.get("saving_per_lap") or 0) > 0.005 else "full push"
    return kind, ("no stop to the end" if stops == 0 else f"{stops} stop{'s' if stops > 1 else ''}")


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
        pit = f"Pit in {nxt['laps_after_this_lap']} laps, end of lap {nxt['at_end_of_lap']}."
        pit = (f"{n} stops, " if n > 1 else "") + pit
    elif n == 0 and (cur.get("saving_per_lap") or 0) > 0.005:
        pit = f"No stop to the end, save {cur['saving_per_lap']:.2f} liters a lap."
    else:
        pit = f"{stops[:1].upper() + stops[1:]}."
    if rec and rec is not cur:
        rkind, rstops = _strategy_label(rec)
        return f"Right now {kind}. {pit} Recommended is {rkind}, {rstops}."
    return f"{kind[:1].upper() + kind[1:]}. {pit}"


def answer(question, ctx):
    """A sentence if it can be answered right away, else None (→ AI)."""
    q = _n(question)
    if not q or not ctx or not ctx.get("connected", True):
        return None

    if re.search(r"\bbored\b|boring|fun fact|trivia|tell me (a|something) (fun|interesting|cool)|tell me a story|\btmi\b|random fact", q):
        import tmi
        return tmi.pick()

    if re.search(r"radio check|comms check|do you (hear|copy|read) me|can you hear|how do you (hear|read|copy)", q):
        return "Radio check, loud and clear."

    live = ctx.get("live_gaps") or {}
    pace_words = r"pace|faster|slower|lap ?time|catching|closing|pulling"

    if re.search(r"damage|broken|repair|car ok|car okay|how(s| is) the car", q):
        d = ctx.get("damage")
        if d is None:
            return None
        from hazard import damage_say
        return damage_say(d, d.get("pace_note"))

    if re.search(r"incident|how many x|inc count", q):
        inc = ctx.get("incidents") or {}
        n = inc.get("team") if inc.get("team") is not None else inc.get("mine")
        if n is None:
            return None
        who = "Team " if inc.get("team") is not None else ""
        t = f"{who}incidents: {n}x." if who else f"You're on {n}x."
        if inc.get("limit"):
            left = inc["limit"] - n
            t += f" Limit {inc['limit']}, {max(left, 0)} left." if left > 0 else f" Over the limit of {inc['limit']}."
        return t

    if re.search(r"strategy|plan|should i (push|save)|save or push|push or save|do i need to save", q) \
            and not re.search(r"why|reason|explain|change|switch|go with|compare|difference", q):
        sa = _strategy_answer(ctx)
        if sa:
            return sa

    pa = _pace_answer(q, ctx, live)
    if pa:
        return pa

    if re.search(r"laps? down|lap down|how many laps (behind|down)|gap to (the )?leader|behind the leader|to p1", q) \
            and not re.search(pace_words, q):
        overall = "overall" in q
        L = live.get("overall_leader" if overall else "class_leader")
        if not L:
            return None
        scope = "overall" if overall else "class"
        if L.get("is_me"):
            return f"You're the {scope} leader."
        if L.get("laps_down", 0) >= 1:
            return f"{L['laps_down']} lap{'s' if L['laps_down'] > 1 else ''} down to the {scope} leader, {_car(L)}."
        return f"Same lap as the {scope} leader, {_car(L)}, {_sec(L.get('gap_s'))} ahead."

    m = re.search(r"(ahead|in front|behind)", q)
    if m and re.search(r"gap|how far|how much|seconds|distance|how close", q) and not re.search(pace_words, q):
        ahead = m.group(1) != "behind"
        if "overall" in q or "any class" in q:
            scope, key = "overall", "overall_ahead" if ahead else "overall_behind"
            car = live.get(key)
        elif re.search(r"track|right ahead|right behind|physical", q):
            scope, key = "on track", "on_track_ahead" if ahead else "on_track_behind"
            lst = live.get(key) or []
            car = lst[0] if lst else None
        else:
            scope, key = "class", "ahead_in_class" if ahead else "behind_in_class"
            car = live.get(key)
        word = "ahead" if ahead else "behind"
        if not car:
            if scope != "class":
                return f"No car {word} {scope}."
            return "You're leading the class. Nobody ahead." if ahead else "You're last in class. Nobody behind."
        label = {"overall": "Overall car", "on track": "Car on track", "class": "Class car"}[scope]
        text = f"{label} {word}, {_car(car)}, {_sec(car.get('gap_s'))}."
        if car.get("in_pit"):
            text += " They're in the pits."
        elif scope == "on track" and car.get("laps", 0) > 0:
            text += " That car is a lap up, not racing you for position."
        elif scope == "on track" and car.get("laps", 0) < 0:
            text += " That's a lapped car, not racing you for position."
        trend = ctx.get("gap_trend") if scope == "class" else None
        ch = (trend or {}).get("ahead_change_s" if ahead else "behind_change_s")
        if ch is not None and abs(ch) >= 0.2 and (trend or {}).get("over_seconds", 0) >= 10:
            text += f" {'Closed' if ch < 0 else 'Opened'} by {abs(ch):.1f} over the last {trend['over_seconds']:.0f} seconds."
        return text

    if re.search(r"when (do|should|will) (i|we) (pit|box)|when.*(pit|box)|pit window|box when|which lap.*(pit|box)", q):
        p = ctx.get("next_pit", "none")
        if p == "none":
            return None
        if p is None:
            return "Enough fuel to the end. No stop needed."
        after = p["laps_after_this_lap"]
        when = "Box at the end of this lap." if after <= 0 else f"Pit in {after} laps, end of lap {p['at_end_of_lap']}."
        add = p.get("fuel_to_add_l")
        return when + (f" Adding {add:.0f} liters." if add else "")

    if "fuel" in q and re.search(r"how many|how much|left|enough|remaining|laps", q) and "save" not in q:
        fuel = ctx.get("fuel_l")
        fpl = (ctx.get("fuel_per_lap") or {}).get("avg")
        if fuel is None:
            return None
        text = f"Fuel {fuel:.1f} liters"
        text += f", {fuel / fpl:.1f} laps at this pace." if fpl else ". Still working out the usage."
        p = ctx.get("next_pit", "none")
        if isinstance(p, dict):
            after = p["laps_after_this_lap"]
            text += " Pit at the end of this lap." if after <= 0 else f" Pit in {after} laps."
        elif p is None:
            text += " Enough to the end."
        return text

    if re.search(r"position|what place|where am i|p what|what p\b", q) and not re.search(r"ahead|behind|last|quali", q):
        cp, op = ctx.get("class_position"), live.get("overall_pos") or ctx.get("position")
        if not cp:
            return None
        return f"P{cp} in class" + (f", P{op} overall." if op else ".")
    return None
