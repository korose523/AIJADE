# Mbpp/261 "takes in two tuples and performs mathematical division operation element-wise"
# 题面直接读法（本脚本采用）：对应位置的两个数做普通除法（可以有小数），按误差范围比较。
# Q1: 至少有一个位置除不尽，"普通除法（带小数）"与"整除（只取整数部分）"两种读法答案不同。
# 检查过：所有用例两组长度相同、除数没有 0、没有负数。
import json, sys
TASK = "Mbpp/261"
data = json.load(open(sys.argv[1], encoding="utf-8"))
group = next(g for g in data["groups"] if g["task"] == TASK)

q = {"Q1": []}
rest = []
for it in group["items"]:
    x, y = json.loads(it["args"])
    assert len(x) == len(y) and all(b != 0 for b in y)
    if any(a % b != 0 for a, b in zip(x, y)):
        q["Q1"].append(it["index"])
    else:
        rest.append(it["index"])
print(json.dumps({"questions": {k: sorted(v) for k, v in q.items()}, "rest": sorted(rest)}))
