# Mbpp/138 "check whether the given number can be represented as sum of non-zero powers of 2 or not."
# 题面直接读法（本脚本采用）："非零次幂"指 2 的 1 次方、2 次方……（2、4、8、…），不含 2 的 0 次方 1；
# 这样能凑出来的恰好是正偶数；负数和 0 凑不出（本数据里没有 0）。
# Q1: 输入是 true/false（布尔值），题面说的是"数"。
# Q2: 正奇数。若把 "non-zero powers" 读成"不为零的 2 的幂"（那就包括 1），答案会变成 true。
import json, sys
TASK = "Mbpp/138"
data = json.load(open(sys.argv[1], encoding="utf-8"))
group = next(g for g in data["groups"] if g["task"] == TASK)

q = {"Q1": [], "Q2": []}
rest = []
for it in group["items"]:
    n = json.loads(it["args"])[0]
    if isinstance(n, bool):
        q["Q1"].append(it["index"])
    elif n > 0 and n % 2 == 1:
        q["Q2"].append(it["index"])
    else:
        rest.append(it["index"])
print(json.dumps({"questions": {k: sorted(v) for k, v in q.items()}, "rest": sorted(rest)}))
