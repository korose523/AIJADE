# HumanEval/57 "Return True is list elements are monotonically increasing or decreasing."
# 题面直接读法（本脚本采用）：相邻两项一路不降，或一路不升，就返回 true（允许相等，即"不严格"单调）。
# Q1: "允许相等"与"必须严格变大/变小"两种读法答案不同的用例（列表里有相邻两项相等）。
# Q2: 列表元素是 true/false（布尔值），题面没说这类元素怎样比大小。
# 空列表、只有一个元素：两种读法都给 true，按常理归入 rest。
import json, sys
TASK = "HumanEval/57"
data = json.load(open(sys.argv[1], encoding="utf-8"))
group = next(g for g in data["groups"] if g["task"] == TASK)

def mono(l, strict):
    pairs = list(zip(l, l[1:]))
    if strict:
        return all(x < y for x, y in pairs) or all(x > y for x, y in pairs)
    return all(x <= y for x, y in pairs) or all(x >= y for x, y in pairs)

q = {"Q1": [], "Q2": []}
rest = []
for it in group["items"]:
    l = json.loads(it["args"])[0]
    hit = False
    if mono(l, False) != mono(l, True):
        q["Q1"].append(it["index"]); hit = True
    if any(isinstance(x, bool) for x in l):
        q["Q2"].append(it["index"]); hit = True
    if not hit:
        rest.append(it["index"])
print(json.dumps({"questions": {k: sorted(v) for k, v in q.items()}, "rest": sorted(rest)}))
