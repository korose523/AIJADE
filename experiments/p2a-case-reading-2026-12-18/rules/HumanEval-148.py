# Rules script for HumanEval/148 (case-reading aid, 2026-12-18, batch 8).
# Reads only the data file given as argv[1]; prints {"questions": {...}, "rest": [...]}.
# Membership is decided by the readable predicates below, never by hand-picked index lists.
# No open point: the statement fixes the planet order, the 'between' range for either argument order, and the empty answer for wrong names.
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

TASK = "HumanEval/148"
def load():
    d = json.load(open(sys.argv[1], encoding="utf-8"))
    g = [g for g in d["groups"] if g["task"] == TASK][0]
    return [(it["index"], parse(it["args"]), parse(it["expected"])) for it in g["items"]]

cases = load()

# No question: every case is either two valid names (answer = planets strictly between them,
# nearest to the Sun first; same planet twice -> nothing between -> empty) or contains a name
# that is not one of the eight exact planet names (statement: return empty).
print(json.dumps({"questions": {}, "rest": sorted(i for i, a, e in cases)}))
