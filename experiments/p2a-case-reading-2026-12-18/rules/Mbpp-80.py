# Mbpp/80 第 n 个四面体数 n(n+1)(n+2)/6。题面说明 n 是非负整数。
# 不是非负整数（负数、小数、真假值）的用例归入 Q1（本题实际没有这样的用例）。
import json, sys
TASK = "Mbpp/80"
data = json.load(open(sys.argv[1], encoding="utf-8"))
group = next(g for g in data["groups"] if g["task"] == TASK)
q = {}
odd = []
rest = []
for it in group["items"]:
    (n,) = json.loads(it["args"])
    ok = isinstance(n, int) and not isinstance(n, bool) and n >= 0
    (rest if ok else odd).append(it["index"])
if odd:
    q["Q1"] = sorted(odd)
print(json.dumps({"questions": q, "rest": sorted(rest)}))
