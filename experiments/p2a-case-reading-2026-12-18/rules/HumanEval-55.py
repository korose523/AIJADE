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

# HumanEval/55：第 n 个斐波那契数，题面写明 F(0)=0、F(1)=1、n 是非负整数。
# 全部用例 n 都在 0 到 86 之间，按题面算出的值与期望值一致，没有题意问题。
cases = load("HumanEval/55")
qs = {}
emit(qs, [i for i, a, e in cases])
