# Rules script for Mbpp/16 (case-reading aid, 2026-12-18, batch 7).
# Reads only the data file given as argv[1]; prints {"questions": {...}, "rest": [...]}.
# Membership is decided by the readable predicates below, never by hand-picked index lists.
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


TASK = "Mbpp/16"
def load():
    d = json.load(open(sys.argv[1], encoding="utf-8"))
    g = [g for g in d["groups"] if g["task"] == TASK][0]
    return [(it["index"], parse(it["args"]), parse(it["expected"])) for it in g["items"]]

cases = load()
def whole(s):       # the whole string is lowercase runs joined by single underscores (underscore optional)
    return re.fullmatch(r"[a-z]+(_[a-z]+)*", s) is not None
def contains(s):    # somewhere inside the string there is lowercase_lowercase
    return re.search(r"[a-z]+_[a-z]+", s) is not None
def whole_need_us(s):  # the whole string, and at least one underscore is required
    return re.fullmatch(r"[a-z]+(_[a-z]+)+", s) is not None
# Q1: only lowercase letters, no underscore at all ("a", "abc"): is "joined with an underscore" satisfied?
Q1 = [i for i, (s,), e in cases if re.fullmatch(r"[a-z]+", s) is not None]
# Q2: the string contains a lowercase_lowercase piece but also has other things (capitals, extra
#     underscores at the start/end, double underscores): "contains" and "whole string" readings disagree.
Q2 = [i for i, (s,), e in cases if i not in Q1 and whole(s) != contains(s)]
def whole_one_us(s):  # the whole string is exactly two lowercase runs joined by ONE underscore ("an underscore")
    return re.fullmatch(r"[a-z]+_[a-z]+", s) is not None
# Q3 (added by independent verifier): the whole string is lowercase runs joined by two or more
#     underscores ("a_b_c"). Reading "joined with an underscore" as "exactly one underscore" gives
#     false, the other readings give true.
Q3 = [i for i, (s,), e in cases if whole(s) and s.count("_") >= 2]
qs = {"Q1": sorted(Q1), "Q2": sorted(Q2), "Q3": sorted(Q3)}
inq = set(Q1) | set(Q2) | set(Q3)
rest = sorted(i for i, a, e in cases if i not in inq)
# sanity: every case left in rest gets the same answer under all four readings
assert all(whole(s) == contains(s) == whole_need_us(s) == whole_one_us(s) for i, (s,), e in cases if i in rest)
print(json.dumps({"questions": qs, "rest": rest}))
