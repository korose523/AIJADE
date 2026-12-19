# Rules for HumanEval/44 (write number x in base b, b < 10).
# Q1: x is 0 (statement does not say whether 0 is allowed; "0" is the only common-sense answer).
# ---- literal parser (JSON + BigInt (12n) + {$entries:[...]} + {["k"]:v}) ----
import json, sys, re
class Rec(dict):
    pass
class Big(int):
    pass
def parse_lit(s):
    p = [0]
    def ws():
        while p[0] < len(s) and s[p[0]] in ' \t\r\n': p[0] += 1
    def val():
        ws(); c = s[p[0]]
        if c == '[':
            p[0] += 1; out = []; ws()
            if s[p[0]] == ']': p[0] += 1; return out
            while True:
                out.append(val()); ws()
                if s[p[0]] == ',': p[0] += 1; continue
                assert s[p[0]] == ']', s[p[0]:p[0]+20]; p[0] += 1; return out
        if c == '(':
            m = re.compile(r'\((-?(?:0x[0-9a-fA-F]+|\d+))n\)').match(s, p[0])
            assert m, s[p[0]:p[0]+20]
            p[0] = m.end(); t = m.group(1)
            neg = t.startswith('-'); t = t.lstrip('-')
            v = int(t, 16) if t.startswith('0x') else int(t)
            return Big(-v if neg else v)
        if c == '{':
            p[0] += 1; ws()
            if s.startswith('$entries', p[0]):
                p[0] += len('$entries'); ws(); assert s[p[0]] == ':'; p[0] += 1
                ents = val(); ws(); assert s[p[0]] == '}'; p[0] += 1
                r = Rec(); r.entries = [tuple(e) for e in ents]; r.kind = 'dict'
                return r
            r = Rec(); r.kind = 'obj'; r.entries = []
            if s[p[0]] == '}': p[0] += 1; return r
            while True:
                ws(); assert s[p[0]] == '['; p[0] += 1
                k = val(); ws(); assert s[p[0]] == ']'; p[0] += 1; ws()
                assert s[p[0]] == ':'; p[0] += 1
                v = val(); r.entries.append((k, v)); ws()
                if s[p[0]] == ',': p[0] += 1; continue
                assert s[p[0]] == '}'; p[0] += 1; return r
        dec = json.JSONDecoder()
        v, e = dec.raw_decode(s, p[0]); p[0] = e; return v
    v = val(); ws(); assert p[0] == len(s), s[p[0]:]
    return v
def load_group(path, task):
    d = json.load(open(path, encoding='utf-8'))
    for g in d['groups']:
        if g['task'] == task:
            return g
    raise SystemExit('task not found')
# ---- end parser ----
g = load_group(sys.argv[1], 'HumanEval/44')
q1 = []; rest = []
for it in g['items']:
    x, b = parse_lit(it['args'])
    if x == 0:
        q1.append(it['index'])
    else:
        rest.append(it['index'])
print(json.dumps({'questions': {'Q1': sorted(q1)}, 'rest': sorted(rest)}))
