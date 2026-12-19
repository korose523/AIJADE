#!/usr/bin/env python3
"""Rules script for Mbpp/296 (case-reading aid, batch 4, 2026-12-18).
Usage: python3 -B -I Mbpp-296.py <path to p2a.json>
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

TASK = "Mbpp/296"
QUESTION_IDS = ["Q1"]

def count(l, strict):
    # number of pairs (earlier position, later position) where the earlier number is larger
    # (strict) or larger-or-equal (non-strict)
    return sum(1 for i in range(len(l)) for j in range(i + 1, len(l))
               if (l[i] > l[j] if strict else l[i] >= l[j]))

def classify(args, exp):
    (l,) = args
    out = []
    # Q1 (added by the independent verifier): the list holds equal numbers, so counting a pair
    # of equal numbers as an inversion or not changes the answer. The usual definition of an
    # inversion is strict (equal numbers are not out of order); listed so the author can confirm.
    if count(l, True) != count(l, False):
        out.append("Q1")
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
