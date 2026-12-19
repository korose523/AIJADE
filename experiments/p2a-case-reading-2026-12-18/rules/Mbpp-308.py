# Rules script for Mbpp/308 (case-reading aid, 2026-12-18, batch 8).
# Reads only the data file given as argv[1]; prints {"questions": {...}, "rest": [...]}.
# Membership is decided by the readable predicates below, never by hand-picked index lists.
# Q1 N is boolean; Q2 booleans in the lists change the answer (as 1/0 vs left out); Q3 answer has >=2 different values so order matters;
# Q4 N is a number, booleans in the lists, but the answer is the same either way (N = 0, or the largest product does not involve them).
# (Revised by the independent verifier, 2026-12-18.)
import sys, json
import json, re
class BigInt(int):
    pass
class Rec:
    def __init__(self, entries): self.entries = entries
    def __repr__(self): return "Rec(%r)" % (self.entries,)
    def __eq__(self, o): return isinstance(o, Rec) and self.entries == o.entries
class Obj(dict):
    pass
def parse(s):
    p = _P(s); v = p.value(); p.ws()
    if p.i != len(s): raise ValueError("trailing at %d" % p.i)
    return v
class _P:
    def __init__(self, s): self.s = s; self.i = 0
    def ws(self):
        while self.i < len(self.s) and self.s[self.i] in " \t\r\n": self.i += 1
    def value(self):
        self.ws(); s = self.s; c = s[self.i]
        if c == '[':
            self.i += 1; out = []; self.ws()
            if s[self.i] == ']': self.i += 1; return out
            while True:
                out.append(self.value()); self.ws()
                if s[self.i] == ',': self.i += 1; continue
                if s[self.i] == ']': self.i += 1; return out
                raise ValueError("bad list at %d" % self.i)
        if c == '{':
            self.i += 1; self.ws()
            if s.startswith('$entries:', self.i):
                self.i += len('$entries:'); ents = self.value(); self.ws()
                assert s[self.i] == '}'; self.i += 1
                return Rec([tuple(e) for e in ents])
            out = Obj(); 
            if s[self.i] == '}': self.i += 1; return out
            while True:
                self.ws(); assert s[self.i] == '['; self.i += 1
                k = self.value(); self.ws(); assert s[self.i] == ']'; self.i += 1; self.ws()
                assert s[self.i] == ':'; self.i += 1
                out[k] = self.value(); self.ws()
                if s[self.i] == ',': self.i += 1; continue
                if s[self.i] == '}': self.i += 1; return out
                raise ValueError("bad obj")
        if c == '(':
            j = s.index(')', self.i); tok = s[self.i+1:j]; self.i = j + 1
            assert tok.endswith('n'); t = tok[:-1]
            neg = t.startswith('-'); t = t.lstrip('-')
            v = int(t, 16) if t.lower().startswith('0x') else int(t)
            return BigInt(-v if neg else v)
        if c == '"':
            dec = json.JSONDecoder(); v, j = dec.raw_decode(s, self.i); self.i = j; return v
        m = re.compile(r'-?(?:\d+\.?\d*(?:[eE][+-]?\d+)?|Infinity|NaN)|true|false|null').match(s, self.i)
        if not m: raise ValueError("bad token at %d: %r" % (self.i, s[self.i:self.i+20]))
        self.i = m.end(); t = m.group(0)
        if t == 'true': return True
        if t == 'false': return False
        if t == 'null': return None
        if re.fullmatch(r'-?\d+', t): return int(t)
        return float(t)

TASK = "Mbpp/308"
def load():
    d = json.load(open(sys.argv[1], encoding="utf-8"))
    g = [g for g in d["groups"] if g["task"] == TASK][0]
    return [(it["index"], parse(it["args"]), parse(it["expected"])) for it in g["items"]]

cases = load()

def has_bool(xs): return any(isinstance(x, bool) for x in xs)
def top(a, b, n):
    # plain reading: all products of one factor from each list, largest first, first n
    return sorted([x * y for x in a for y in b], reverse=True)[:n]
def no_bool(xs): return [x for x in xs if not isinstance(x, bool)]
q1 = []; q2 = []; q3 = []; q4 = []; rest = []
for i, (a, b, N), e in cases:
    inq = False
    lists_bool = has_bool(a) or has_bool(b)
    n = int(N)
    # second reasonable reading for true/false inside the lists: leave them out instead of counting true as 1, false as 0
    same_either_way = top(a, b, n) == top(no_bool(a), no_bool(b), n)
    # Q1: the count N itself is true/false instead of a number
    if isinstance(N, bool): q1.append(i); inq = True
    # Q2: true/false values inside the lists, and the answer depends on how they are treated
    if lists_bool and not same_either_way: q2.append(i); inq = True
    # Q3: answer lists two or more different values, so only one listing order is accepted
    if len(set(e)) >= 2: q3.append(i); inq = True
    # Q4: N is an ordinary number, the lists contain true/false, but counting them as 1/0 or leaving them out gives the same answer
    if lists_bool and not isinstance(N, bool) and same_either_way: q4.append(i); inq = True
    if not inq: rest.append(i)
print(json.dumps({"questions": {"Q1": sorted(q1), "Q2": sorted(q2), "Q3": sorted(q3), "Q4": sorted(q4)}, "rest": sorted(rest)}))
