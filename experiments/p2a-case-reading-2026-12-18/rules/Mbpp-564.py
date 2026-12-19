# Mbpp/564 "takes a list of integers and counts the number of possible unordered pairs where both elements are unequal."
# 调用约定：参数 (arr, n)，题面完全没提 n。
# 题面直接读法（本脚本采用）：从整张列表里任取两个位置（不分先后），数一数两个数不相等的有几对。
# Q1: n 不等于列表长度，且"只看前 n 个"与"看整张列表"两种做法答案不同（题面没说 n 是什么）。
# Q2: 列表（前 n 个）里有重复的数，"按位置数对"与"按不同的数值数对"两种读法答案不同。
import json, sys
TASK = "Mbpp/564"
data = json.load(open(sys.argv[1], encoding="utf-8"))
group = next(g for g in data["groups"] if g["task"] == TASK)

def by_position(a):
    return sum(1 for i in range(len(a)) for j in range(i + 1, len(a)) if a[i] != a[j])

def by_value(a):
    s = len(set(a))
    return s * (s - 1) // 2

q = {"Q1": [], "Q2": []}
rest = []
for it in group["items"]:
    arr, n = json.loads(it["args"])
    hit = False
    if n != len(arr) and by_position(arr[:n]) != by_position(arr):
        q["Q1"].append(it["index"]); hit = True
    head = arr[:n]
    if by_position(head) != by_value(head) or by_position(arr) != by_value(arr):
        q["Q2"].append(it["index"]); hit = True
    if not hit:
        rest.append(it["index"])
print(json.dumps({"questions": {k: sorted(v) for k, v in q.items()}, "rest": sorted(rest)}))
