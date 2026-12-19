# Rules for Mbpp/750 (list first, then tuple when read as joining the two sequences).
# Q1 (added by independent verifier): the word in the statement ("append"/"add") can also be read
#     as putting the second sequence in as ONE nested element (Python list.append style).
#     A case is in Q1 when its expected value equals the joined reading AND differs from the
#     nested reading. Only the original example (not shown to the model) settles this.
# rest: cases where both readings give the same expected value (none expected in practice).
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
def canon(x):
    if isinstance(x, Rec):
        return (x.kind, tuple((canon(k), canon(v)) for k, v in x.entries))
    if isinstance(x, list):
        return ('list', tuple(canon(e) for e in x))
    return (type(x).__name__, x)
g = load_group(sys.argv[1], 'Mbpp/750')
q1 = []; rest = []
for it in g['items']:
    lst, tup = parse_lit(it['args'])
    exp = canon(parse_lit(it['expected']))
    joined = canon(lst + tup)
    nested = canon(lst + [tup])
    if exp == joined and joined != nested:
        q1.append(it['index'])
    else:
        rest.append(it['index'])
print(json.dumps({'questions': {'Q1': sorted(q1)}, 'rest': sorted(rest)}))
