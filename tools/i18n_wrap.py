# -*- coding: utf-8 -*-
"""개발용: src의 한국어 문자열을 _t("...") / _f("... {0} ...", 값) 으로 감싸고, 번역할 문장 목록을 뽑음.
  python tools/i18n_wrap.py --check      : 바뀔 곳만 세기
  python tools/i18n_wrap.py --apply      : 파일 고치기
  python tools/i18n_wrap.py --keys out.json : 감싼 문장(번역 키) 목록
로그(print, "[태그] ..."), 독스트링은 건드리지 않음."""
import ast
import io
import json
import re
import sys
import tokenize
from pathlib import Path

SRC = Path(__file__).resolve().parent.parent / "src"
SKIP_FILES = {"i18n.py", "panel_page.py", "glossary.py", "setup_wizard.py", "credits.py", "make_version.py", "quick.py", "quick_en.py"}
HANGUL = re.compile(r"[\uac00-\ud7a3]")


def parse_fstring(src):
    """f-문자열 소스 → (템플릿 소스(접두사 없는 일반 문자열), [식 소스]) / 못 하면 None"""
    m = re.match(r"([rRfFbBuU]*)('''|\"\"\"|'|\")", src)
    prefix, q = m.group(1), m.group(2)
    if "b" in prefix.lower():
        return None
    body = src[len(prefix) + len(q):-len(q)]
    raw = "r" in prefix.lower()
    out, exprs, i, n = [], [], 0, len(body)
    while i < n:
        c = body[i]
        if c == "{":
            if i + 1 < n and body[i + 1] == "{":
                out.append("{{")
                i += 2
                continue
            depth, j, quote = 0, i + 1, None
            expr_end = conv = spec_start = None
            while j < n:
                ch = body[j]
                if quote:
                    if ch == quote:
                        quote = None
                elif ch in "'\"":
                    quote = ch
                elif ch in "([{":
                    depth += 1
                elif ch in ")]}":
                    if depth == 0 and ch == "}":
                        break
                    depth -= 1
                elif depth == 0 and ch == "!" and j + 1 < n and body[j + 1] != "=" and expr_end is None:
                    expr_end, conv = j, body[j + 1]
                    j += 1
                elif depth == 0 and ch == ":" and spec_start is None:
                    if expr_end is None:
                        expr_end = j
                    spec_start = j + 1
                    # 서식 안에 { } 가 있으면 포기
                    k = body.find("}", j)
                    if "{" in body[j:k]:
                        return None
                    j = k
                    break
                j += 1
            if j >= n:
                return None
            end = j
            if expr_end is None:
                expr_end = end
            expr = body[i + 1:expr_end].strip()
            if expr.endswith("="):
                return None
            spec = body[spec_start:end] if spec_start is not None else ""
            ph = "{" + str(len(exprs)) + ("!" + conv if conv else "") + (":" + spec if spec else "") + "}"
            exprs.append(expr)
            out.append(ph)
            i = end + 1
            continue
        if c == "}":
            if i + 1 < n and body[i + 1] == "}":
                out.append("}}")
                i += 2
                continue
            return None
        if c == "\\" and not raw and i + 1 < n:
            out.append(body[i:i + 2])
            i += 2
            continue
        out.append(c)
        i += 1
    tmpl_src = ("r" if raw else "") + q + "".join(out) + q
    return ast.literal_eval(tmpl_src), exprs


def lit_value(src):
    return ast.literal_eval(src)


def groups_in(text):
    toks = list(tokenize.generate_tokens(io.StringIO(text).readline))
    lines = text.splitlines(keepends=True)
    offs = [0]
    for ln in lines:
        offs.append(offs[-1] + len(ln))

    def pos(rc):
        return offs[rc[0] - 1] + rc[1]

    items = []                         # (start_idx, end_idx, start_off, end_off, kind)
    i = 0
    while i < len(toks):
        t = toks[i]
        if t.type == tokenize.STRING:
            items.append((i, i, pos(t.start), pos(t.end), "s"))
        elif t.type == tokenize.FSTRING_START:
            depth, j = 0, i
            while j < len(toks):
                if toks[j].type == tokenize.FSTRING_START:
                    depth += 1
                elif toks[j].type == tokenize.FSTRING_END:
                    depth -= 1
                    if depth == 0:
                        break
                j += 1
            items.append((i, j, pos(t.start), pos(toks[j].end), "f"))
            i = j
        i += 1
    # 붙어 있는 문자열(암시적 이어 붙이기) 묶기
    groups = []
    for it in items:
        if groups:
            prev = groups[-1][-1]
            between = toks[prev[1] + 1:it[0]]
            if all(b.type in (tokenize.NL, tokenize.COMMENT) for b in between):
                groups[-1].append(it)
                continue
        groups.append([it])
    out = []
    for g in groups:
        s0, s1 = g[0][2], g[-1][3]
        src = text[s0:s1]
        if not HANGUL.search(src):
            continue
        first_tok = g[0][0]
        last_tok = g[-1][1]
        prev = next((toks[k] for k in range(first_tok - 1, -1, -1)
                     if toks[k].type not in (tokenize.NL, tokenize.COMMENT)), None)
        nxt = next((toks[k] for k in range(last_tok + 1, len(toks))
                    if toks[k].type not in (tokenize.NL, tokenize.COMMENT)), None)
        # 독스트링 / 문장으로만 있는 문자열
        if (prev is None or prev.type in (tokenize.NEWLINE, tokenize.INDENT, tokenize.DEDENT)) and \
                (nxt is None or nxt.type in (tokenize.NEWLINE, tokenize.ENDMARKER)):
            continue
        # print( 바로 안
        k = first_tok - 1
        if prev and prev.type == tokenize.OP and prev.string == "(":
            pk = next((toks[x] for x in range(k - 1, -1, -1) if toks[x].type not in (tokenize.NL, tokenize.COMMENT)),
                      None)
            if pk and pk.type == tokenize.NAME and pk.string in ("print", "_t", "_f", "log"):
                continue
        out.append((s0, s1, src, g))
    return out


def convert(src, g, text):
    parts, exprs, has_f = [], [], False
    for it in g:
        s = text[it[2]:it[3]]
        if it[4] == "f":
            r = parse_fstring(s)
            if r is None:
                return None
            tmpl, ex = r
            # 자리 번호 다시 매기기
            base = len(exprs)
            tmpl = re.sub(r"\{(\d+)(?=[!:}])", lambda m: "{" + str(int(m.group(1)) + base), tmpl)
            parts.append(tmpl)
            exprs += ex
            has_f = True
        else:
            parts.append(("s", lit_value(s)))
    if has_f:
        tmpl = "".join(p if isinstance(p, str) else p[1].replace("{", "{{").replace("}", "}}") for p in parts)
        if tmpl.lstrip().startswith("["):
            return None
        args = "".join(", " + (e if "\n" not in e else "(" + e + ")") for e in exprs)
        return f"_f({tmpl!r}{args})", tmpl
    val = "".join(p[1] if not isinstance(p, str) else p for p in parts)
    if val.lstrip().startswith("["):
        return None
    if isinstance(val, bytes):
        return None
    return f"_t({val!r})", val


def process(path, apply=False):
    text = path.read_text(encoding="utf-8")
    try:
        gs = groups_in(text)
    except (tokenize.TokenError, SyntaxError) as e:
        print("skip", path.name, e)
        return [], 0
    keys, edits = [], []
    for s0, s1, src, g in gs:
        r = convert(src, g, text)
        if r is None:
            continue
        code, key = r
        edits.append((s0, s1, code))
        keys.append(key)
    if apply and edits:
        new = text
        for s0, s1, code in sorted(edits, reverse=True):
            new = new[:s0] + code + new[s1:]
        if "from i18n import _t, _f" not in new:
            tree = ast.parse(text)
            ins = 0
            if tree.body and isinstance(tree.body[0], ast.Expr) and isinstance(getattr(tree.body[0], "value", None),
                                                                                  ast.Constant):
                ins = tree.body[0].end_lineno
            nl = new.splitlines(keepends=True)
            # 독스트링 위치는 위에서 바꾼 뒤에도 같은 줄 (독스트링은 안 바꿈)
            nl.insert(ins, "from i18n import _t, _f  # noqa: E402  (언어: 한국어/English)\n")
            new = "".join(nl)
        compile(new, str(path), "exec")
        path.write_text(new, encoding="utf-8")
    return keys, len(edits)


def main():
    apply = "--apply" in sys.argv
    allkeys = []
    total = 0
    for p in sorted(SRC.glob("*.py")):
        if p.name in SKIP_FILES:
            continue
        keys, n = process(p, apply)
        if n:
            print(f"{n:4d} {p.name}")
        total += n
        allkeys += keys
    print("total", total, "unique", len(set(allkeys)))
    if "--keys" in sys.argv:
        out = sys.argv[sys.argv.index("--keys") + 1]
        seen, uniq = set(), []
        for k in allkeys:
            if k not in seen:
                seen.add(k)
                uniq.append(k)
        Path(out).write_text(json.dumps(uniq, ensure_ascii=False, indent=0), encoding="utf-8")


if __name__ == "__main__":
    main()
