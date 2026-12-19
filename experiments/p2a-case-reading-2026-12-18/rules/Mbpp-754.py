# Mbpp/754 三个列表同一位置上都相同的元素。
# 题面直接读法：按位置从前往后，三个列表在该位置都有元素且三者相等，就把它放进结果；
# 位置超出最短列表就不算（那里不是"三个列表都有"）。
# Q1: 结果里同一个值出现不止一次的用例（题面没说重复的值要列几次）。
import json, sys
TASK = "Mbpp/754"
data = json.load(open(sys.argv[1], encoding="utf-8"))
group = next(g for g in data["groups"] if g["task"] == TASK)
def same(x, y):
    # 严格相等：真假值(true/false)不等同于数字 0/1，字符串不等同于数字
    if isinstance(x, bool) or isinstance(y, bool):
        return type(x) is type(y) and x == y
    if isinstance(x, (int, float)) and isinstance(y, (int, float)):
        return x == y
    return type(x) is type(y) and x == y
q = {"Q1": []}
rest = []
for it in group["items"]:
    l1, l2, l3 = json.loads(it["args"])
    n = min(len(l1), len(l2), len(l3))
    plain = [l1[i] for i in range(n) if same(l1[i], l2[i]) and same(l2[i], l3[i])]
    has_repeat = any(plain[j] in plain[:j] for j in range(len(plain)))
    if has_repeat:
        q["Q1"].append(it["index"])
    else:
        rest.append(it["index"])
print(json.dumps({"questions": {k: sorted(v) for k, v in q.items()}, "rest": sorted(rest)}))
