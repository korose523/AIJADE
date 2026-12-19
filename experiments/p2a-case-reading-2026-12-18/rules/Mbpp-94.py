# Rules for Mbpp/94 (first value of the tuple whose second value is smallest).
# Q1: several tuples share the smallest second value and their first values differ (tie: statement does not say which one).
# Q2: some second value is a boolean true/false (statement does not say how booleans compare with numbers).
# A case may be in both Q1 and Q2.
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
g = load_group(sys.argv[1], 'Mbpp/94')
q1 = []; q2 = []; rest = []
for it in g['items']:
    (lst,) = parse_lit(it['args'])
    has_bool = any(isinstance(t[1], bool) for t in lst)
    m = min(t[1] for t in lst)   # booleans count as 0/1 here only to locate ties
    firsts_at_min = {json.dumps(t[0]) for t in lst if t[1] == m}
    tie = len(firsts_at_min) > 1
    if tie: q1.append(it['index'])
    if has_bool: q2.append(it['index'])
    if not tie and not has_bool: rest.append(it['index'])
print(json.dumps({'questions': {'Q1': sorted(q1), 'Q2': sorted(q2)}, 'rest': sorted(rest)}))
