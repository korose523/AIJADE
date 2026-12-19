# Case-reading rules script (batch 1). Reads only the data file given as argv[1].
# Prints {"questions": {...}, "rest": [...]} with 0-based case indices.
import sys, json, re
class P:
    def __init__(s,t): s.t=t; s.i=0
    def ws(s):
        while s.i<len(s.t) and s.t[s.i] in ' \t\n\r': s.i+=1
    def val(s):
        s.ws(); c=s.t[s.i]
        if c=='(':
            m=re.compile(r'\((-?)(0x[0-9a-fA-F]+|\d+)n\)').match(s.t,s.i)
            s.i=m.end(); v=int(m.group(2),0); return -v if m.group(1) else v
        if c=='[':
            s.i+=1; out=[]; s.ws()
            if s.t[s.i]==']': s.i+=1; return out
            while True:
                out.append(s.val()); s.ws()
                if s.t[s.i]==',': s.i+=1; continue
                assert s.t[s.i]==']'; s.i+=1; return out
        if c=='{':
            s.i+=1; s.ws()
            if s.t.startswith('$entries',s.i):
                s.i+=len('$entries'); s.ws(); assert s.t[s.i]==':'; s.i+=1
                e=s.val(); s.ws(); assert s.t[s.i]=='}'; s.i+=1
                return {'$dict':e}
            out={}
            if s.t[s.i]=='}': s.i+=1; return out
            while True:
                s.ws(); assert s.t[s.i]=='['; s.i+=1; k=s.val(); s.ws(); assert s.t[s.i]==']'; s.i+=1; s.ws()
                assert s.t[s.i]==':'; s.i+=1; out[k]=s.val(); s.ws()
                if s.t[s.i]==',': s.i+=1; continue
                assert s.t[s.i]=='}'; s.i+=1; return out
        dec=json.JSONDecoder(); v,end=dec.raw_decode(s.t,s.i); s.i=end; return v
def parse(t):
    p=P(t); v=p.val(); p.ws(); assert p.i==len(t),(t[p.i:p.i+30]); return v

def load(task):
    d = json.load(open(sys.argv[1], encoding='utf-8'))
    g = [g for g in d['groups'] if g['task'] == task][0]
    return [(it['index'], parse(it['args']), parse(it['expected'])) for it in g['items']]

def emit(qs, allidx):
    used = set()
    for v in qs.values(): used |= set(v)
    out = {"questions": {k: sorted(v) for k, v in qs.items()}, "rest": sorted(set(allidx) - used)}
    print(json.dumps(out))

# Mbpp/594: difference of the first even and the first odd number of a list.
C = load('Mbpp/594')
def firsts(xs):
    ev = next((x for x in xs if x % 2 == 0), None)
    od = next((x for x in xs if x % 2 != 0), None)
    return ev, od
Q1 = []  # first even is smaller than first odd: even-minus-odd is negative, an absolute difference would be positive
Q2 = []  # no even or no odd number, negative numbers or non-integers in the list (none expected)
for i, a, e in C:
    xs = a[0]
    if any((not isinstance(x, int)) or isinstance(x, bool) or x < 0 for x in xs):
        Q2.append(i); continue
    ev, od = firsts(xs)
    if ev is None or od is None:
        Q2.append(i); continue
    if ev < od:
        Q1.append(i)
qs = {"Q1": Q1}
if Q2: qs["Q2"] = Q2
emit(qs, [i for i, _, _ in C])
