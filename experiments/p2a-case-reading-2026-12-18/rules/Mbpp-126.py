# Mbpp/126 两个数的公约数之和（= 最大公约数的所有约数之和）。
# 两个输入都是正整数时答案唯一；否则（0、负数、小数、非数字）归入 Q1（本题实际没有这样的用例）。
import json, sys
TASK = "Mbpp/126"
data = json.load(open(sys.argv[1], encoding="utf-8"))
group = next(g for g in data["groups"] if g["task"] == TASK)
def pos_int(x):
    return isinstance(x, int) and not isinstance(x, bool) and x > 0
q = {}
odd = []
rest = []
for it in group["items"]:
    a, b = json.loads(it["args"])
    (rest if pos_int(a) and pos_int(b) else odd).append(it["index"])
if odd:
    q["Q1"] = sorted(odd)
print(json.dumps({"questions": q, "rest": sorted(rest)}))
