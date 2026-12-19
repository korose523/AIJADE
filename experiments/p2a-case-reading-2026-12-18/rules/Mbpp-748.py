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

# Mbpp/748：在以大写字母开头的单词之间加空格。
# 两种直白读法：
#   读法甲：每个大写字母前都加空格（开头和前面已是空格的除外）；
#   读法乙：只在“小写字母后面紧跟大写字母”的地方加空格。
# 读法丙（复核时加入）：把连在一起的大写字母当成缩写，只在“小写字母或数字后面跟大写字母”处，
#   以及“大写字母后面跟一个大写字母、再后面是小写字母”处加空格（例如 AIAe -> AI Ae，ATest -> A Test）。
# Q1 = 期望值三种读法都对不上（与直白读法矛盾，例如 "ILOVEPYTHON" -> "I LO VE PY TH ON"）。
# Q2 = 三种读法结果不全相同，期望值只认其中一种（连在一起的大写字母、数字后面跟大写字母）。
# 其余 = 三种读法结果相同且等于期望值。
cases = load("Mbpp/748")
def A(s):
    return "".join((" " if ("A" <= ch <= "Z" and i > 0 and s[i-1] != " ") else "") + ch for i, ch in enumerate(s))
def B(s):
    return "".join((" " if ("A" <= ch <= "Z" and i > 0 and "a" <= s[i-1] <= "z") else "") + ch for i, ch in enumerate(s))
def C(s):
    def cut(i):
        if not ("A" <= s[i] <= "Z") or i == 0:
            return False
        prev = s[i-1]
        if "a" <= prev <= "z" or "0" <= prev <= "9":
            return True
        return "A" <= prev <= "Z" and i + 1 < len(s) and "a" <= s[i+1] <= "z"
    return "".join((" " if cut(i) else "") + ch for i, ch in enumerate(s))
def readings(s): return {A(s), B(s), C(s)}
qs = {"Q1": [i for i, a, e in cases if e not in readings(a[0])],
      "Q2": [i for i, a, e in cases if len(readings(a[0])) > 1 and e in readings(a[0])]}
emit(qs, [i for i, a, e in cases])
