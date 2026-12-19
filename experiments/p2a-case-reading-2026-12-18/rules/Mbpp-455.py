# Mbpp/455 "check whether the given month number contains 31 days or not."
# 题面直接读法（本脚本采用）：月份 1-12，1、3、5、7、8、10、12 月有 31 天。
# Q1: 输入是 true/false（布尔值），不是月份数字。
import json, sys
TASK = "Mbpp/455"
data = json.load(open(sys.argv[1], encoding="utf-8"))
group = next(g for g in data["groups"] if g["task"] == TASK)

q = {"Q1": []}
rest = []
for it in group["items"]:
    m = json.loads(it["args"])[0]
    if isinstance(m, bool) or not (isinstance(m, int) and 1 <= m <= 12):
        q["Q1"].append(it["index"])
    else:
        rest.append(it["index"])
print(json.dumps({"questions": {k: sorted(v) for k, v in q.items()}, "rest": sorted(rest)}))
