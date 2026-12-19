# Mbpp/784 列表里第一个偶数乘以第一个奇数。
# 列表全是整数、且至少有一个偶数和一个奇数时答案唯一（0 算偶数，-5 这类负奇数算奇数，这是数学常识）。
# Q1: 缺偶数或缺奇数、或含非整数的用例（本题实际没有这样的用例）。
import json, sys
TASK = "Mbpp/784"
data = json.load(open(sys.argv[1], encoding="utf-8"))
group = next(g for g in data["groups"] if g["task"] == TASK)
q = {}
odd_cases = []
rest = []
for it in group["items"]:
    (lst,) = json.loads(it["args"])
    ints = all(isinstance(x, int) and not isinstance(x, bool) for x in lst)
    ok = ints and any(x % 2 == 0 for x in lst) and any(x % 2 != 0 for x in lst)
    (rest if ok else odd_cases).append(it["index"])
if odd_cases:
    q["Q1"] = sorted(odd_cases)
print(json.dumps({"questions": q, "rest": sorted(rest)}))
