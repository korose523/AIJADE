#!/usr/bin/env python3
"""Rules script for Mbpp/585 (case-reading aid, batch 4, 2026-12-18).
Usage: python3 -B -I Mbpp-585.py <path to p2a.json>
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

TASK = "Mbpp/585"
QUESTION_IDS = ["Q1", "Q2", "Q3", "Q4"]

def same(x, y):
    return json.dumps(x, sort_keys=True) == json.dumps(y, sort_keys=True)

def classify(args, exp):
    items, n = args
    out = []
    # Q1: the statement never says how an item records its price (field "price" only in the
    # original example, which the model did not see). Affects every case with at least one item.
    if len(items) > 0:
        out.append("Q1")
    # Q2: the answer holds two or more items that are not all the same -> the order in which
    # they are listed is not fixed by the statement.
    if len(exp) >= 2 and not all(same(x, exp[0]) for x in exp):
        out.append("Q2")
    # Q3: tie at the cut-off: the n-th highest price is shared by an item that is left out, and
    # the tied items are not identical -> which of them to return is not fixed.
    if 0 < n < len(items):
        ranked = sorted(items, key=lambda x: -x["price"])
        cut = ranked[n - 1]["price"]
        tied = [x for x in items if x["price"] == cut]
        if ranked[n]["price"] == cut and not all(same(x, tied[0]) for x in tied):
            out.append("Q3")
    # Q4: n is larger than the number of items given (the list is not empty; an empty list
    # can only give an empty answer and stays with the rest).
    if len(items) > 0 and n > len(items):
        out.append("Q4")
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
