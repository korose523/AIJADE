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

# Mbpp/753: minimum K records from a list of (name, value) records.
C = load('Mbpp/753')
def tie_ambiguous(lst, k):
    # stable sort by the 2nd field, take k; ambiguous if some value group that
    # reaches the result holds different-looking records and is either cut at
    # position k or contributes 2+ records (their order is then unspecified)
    order = sorted(range(len(lst)), key=lambda j: lst[j][1])
    taken = set(order[:k])
    groups = {}
    for j in range(len(lst)): groups.setdefault(lst[j][1], []).append(j)
    for v, js in groups.items():
        t = sum(1 for j in js if j in taken)
        distinct = len({json.dumps(lst[j]) for j in js})
        if t >= 1 and distinct >= 2 and (t < len(js) or t >= 2):
            return True
    return False
def lex_key(r):
    return [(0, x) if isinstance(x, (int, float)) else (1, str(x)) for x in r]
Q1, Q2, Q3, Q4, Q5 = [], [], [], [], []
for i, a, e in C:
    lst, k = a
    if k < 0:
        Q1.append(i); continue           # negative K: outside the meaning of "k records"
    if k == 0:
        continue                          # zero records requested: the answer is empty in every reading
    if tie_ambiguous(lst, k):
        Q2.append(i)                      # equal values: which record / which order not stated
    if sorted(lst, key=lex_key)[:k] != e:
        Q3.append(i)                      # comparing whole records (name first) gives another answer
    if any(len(r) != 2 for r in lst):
        Q4.append(i)                      # records with extra fields beyond (name, value)
    # Q5 (added by independent verifier): output order. Take the K records chosen by
    # value (stable), list them in the order they stand in the input list; if that
    # differs from the expected list, the expected answer also fixes the output order
    # (ascending), which the model-seen statement does not state.
    chosen = sorted(sorted(range(len(lst)), key=lambda j: lst[j][1])[:k])
    if [lst[j] for j in chosen] != e:
        Q5.append(i)
emit({"Q1": Q1, "Q2": Q2, "Q3": Q3, "Q4": Q4, "Q5": Q5}, [i for i, _, _ in C])
