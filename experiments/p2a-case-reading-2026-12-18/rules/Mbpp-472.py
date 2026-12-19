#!/usr/bin/env python3
"""Rules script for Mbpp/472 (case-reading aid, batch 4, 2026-12-18).
Usage: python3 -B -I Mbpp-472.py <path to p2a.json>
Reads only the data file; prints {"questions": {...}, "rest": [...]}.
Membership is decided by the predicates below over each case's args/expected.
Does not read or run any reference solution or candidate program.
"""
import json, sys
# --- literal parser (JSON + {["k"]:v} objects + {$entries:[[k,v],...]} records + (12n) BigInt) ---
import json as _json
class Obj(dict):
    """A JavaScript object literal {["k"]: v}."""
class Rec(list):
    """A Python dict written {$entries:[[k,v],...]}; kept as list of pairs."""
def parse_lit(s):
    i = 0
    n = len(s)
    def ws():
        nonlocal i
        while i < n and s[i] in ' \t\r\n':
            i += 1
    def val():
        nonlocal i
        ws()
        c = s[i]
        if c == '[':
            i += 1; out = []; ws()
            if s[i] == ']':
                i += 1; return out
            while True:
                out.append(val()); ws()
                if s[i] == ',':
                    i += 1; continue
                assert s[i] == ']', s[i:i+20]; i += 1; return out
        if c == '{':
            i += 1; ws()
            if s.startswith('$entries', i):
                i += len('$entries'); ws(); assert s[i] == ':'; i += 1
                pairs = val(); ws(); assert s[i] == '}'; i += 1
                return Rec([tuple(p) for p in pairs])
            out = Obj(); ws()
            if s[i] == '}':
                i += 1; return out
            while True:
                ws(); assert s[i] == '[', s[i:i+20]; i += 1
                k = val(); ws(); assert s[i] == ']'; i += 1; ws(); assert s[i] == ':'; i += 1
                out[k] = val(); ws()
                if s[i] == ',':
                    i += 1; continue
                assert s[i] == '}'; i += 1; return out
        if c == '(':
            j = s.index(')', i); tok = s[i+1:j].strip(); i = j + 1
            assert tok.endswith('n'); return int(tok[:-1], 0) if not tok.startswith('-') else -int(tok[1:-1], 0)
        if c == '"':
            dec = _json.JSONDecoder(); v, e = dec.raw_decode(s, i); i = e; return v
        for kw, v in (('true', True), ('false', False), ('null', None)):
            if s.startswith(kw, i):
                i += len(kw); return v
        dec = _json.JSONDecoder(); v, e = dec.raw_decode(s, i); i = e; return v
    v = val(); ws(); assert i == n, s[i:i+20]
    return v

TASK = "Mbpp/472"
QUESTION_IDS = ["Q1", "Q2"]

def whole_list(l):
    # Reading 1: all the numbers together form a run with no gaps and no repeats.
    return len(set(l)) == len(l) and max(l) - min(l) == len(l) - 1

def has_adjacent_pair(l):
    # Reading 2a: somewhere two neighbours differ by exactly 1.
    return any(abs(l[i + 1] - l[i]) == 1 for i in range(len(l) - 1))

def has_any_pair(l):
    # Reading 2b: the list holds some two numbers that differ by exactly 1 (anywhere).
    s = set(l)
    return any(x + 1 in s for x in l)

def classify(args, exp):
    (l,) = args
    out = []
    # Q1: a "contains some consecutive numbers" reading gives a different answer from expected.
    if len(l) >= 2 and (has_adjacent_pair(l) != exp or has_any_pair(l) != exp):
        out.append("Q1")
    # Q2: a list with only one number.
    if len(l) == 1:
        out.append("Q2")
    return out

def main():
    data = json.load(open(sys.argv[1], encoding="utf-8"))
    g = next(x for x in data["groups"] if x["task"] == TASK)
    qs = {k: [] for k in QUESTION_IDS}
    rest = []
    for it in g["items"]:
        args = parse_lit(it["args"]); exp = parse_lit(it["expected"])
        hit = classify(args, exp)
        for q in hit:
            qs[q].append(it["index"])
        if not hit:
            rest.append(it["index"])
    print(json.dumps({"questions": {k: sorted(v) for k, v in qs.items()}, "rest": sorted(rest)}))

if __name__ == "__main__":
    main()
