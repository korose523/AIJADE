import json, sys

def parse(s):
    """读数据文件里的字面量：JSON，加上 (12n) 大整数、{$entries:[...]} 字典和 {["key"]:value} 对象。"""
    p = [0]
    def ws():
        while p[0] < len(s) and s[p[0]] in " \t\r\n":
            p[0] += 1
    def val():
        ws(); c = s[p[0]]
        if c == "(":
            j = s.index(")", p[0]); t = s[p[0]+1:j].strip(); p[0] = j + 1
            assert t.endswith("n")
            return -int(t[1:-1], 0) if t.startswith("-") else int(t[:-1], 0)
        if c == "[":
            p[0] += 1; out = []; ws()
            if s[p[0]] == "]":
                p[0] += 1; return out
            while True:
                out.append(val()); ws()
                if s[p[0]] == ",":
                    p[0] += 1; continue
                assert s[p[0]] == "]"; p[0] += 1; return out
        if c == "{":
            p[0] += 1; ws()
            if s.startswith("$entries", p[0]):
                p[0] += len("$entries"); ws(); assert s[p[0]] == ":"; p[0] += 1
                ents = val(); ws(); assert s[p[0]] == "}"; p[0] += 1
                return {"$entries": ents}
            obj = {}
            if s[p[0]] == "}":
                p[0] += 1; return obj
            while True:
                ws(); assert s[p[0]] == "["; p[0] += 1; k = val(); ws(); assert s[p[0]] == "]"; p[0] += 1
                ws(); assert s[p[0]] == ":"; p[0] += 1
                obj[k] = val(); ws()
                if s[p[0]] == ",":
                    p[0] += 1; continue
                assert s[p[0]] == "}"; p[0] += 1; return obj
        v, end = json.JSONDecoder().raw_decode(s, p[0]); p[0] = end; return v
    v = val(); ws(); assert p[0] == len(s), (s, p[0]); return v

def load(task):
    data = json.load(open(sys.argv[1], encoding="utf-8"))
    g = next(g for g in data["groups"] if g["task"] == task)
    return [(it["index"], parse(it["args"]), parse(it["expected"])) for it in g["items"]]

def emit(qs, all_idx):
    used = set()
    for v in qs.values():
        used |= set(v)
    rest = sorted(i for i in all_idx if i not in used)
    print(json.dumps({"questions": {k: sorted(v) for k, v in qs.items()}, "rest": rest}, ensure_ascii=False))

# Mbpp/563：取出双引号之间的内容。期望值是把双引号从左到右两两配对（第1和第2个一对，第3和第4个一对……）。
# Q1 = 双引号个数是单数，最后一个引号没有搭档。
# Q2 = 引号紧贴着字母或数字（像 a"complex" 或 "red"e），看起来是引号套引号或多出来的引号，人读起来可能另有配对。
#      复核时改：只有一对引号（全文恰好 2 个双引号）时只有一种配法，不算问题，所以要求至少 3 个双引号。
# Q3 = 期望值里有空内容 ""（两个引号挨在一起），题面没说空的算不算一个值。
cases = load("Mbpp/563")
def pairs(s):
    pos = [k for k, ch in enumerate(s) if ch == '"']
    return list(zip(pos[0::2], pos[1::2]))
def touching(s):
    return any((a > 0 and s[a-1].isalnum()) or (b + 1 < len(s) and s[b+1].isalnum()) for a, b in pairs(s))
qs = {"Q1": [i for i, a, e in cases if a[0].count('"') % 2 == 1],
      "Q2": [i for i, a, e in cases if a[0].count('"') >= 3 and touching(a[0])],
      "Q3": [i for i, a, e in cases if isinstance(e, list) and any(x == "" for x in e)]}
emit(qs, [i for i, a, e in cases])
