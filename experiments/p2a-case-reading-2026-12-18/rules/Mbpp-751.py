# Mbpp/751 "check if the given array represents min heap or not."
# 题面直接读法（本脚本采用）：按通行的数组存堆方式（第 i 个位置的两个孩子在 2i+1、2i+2），
# 每个父亲都不大于它的孩子就是最小堆。空数组按常理算最小堆。
# 检查过：没有一条用例出现"父亲等于孩子"而让"不大于"和"必须小于"两种读法答案不同，
# 所以不设问题，全部归入 rest。
import json, sys
TASK = "Mbpp/751"
data = json.load(open(sys.argv[1], encoding="utf-8"))
group = next(g for g in data["groups"] if g["task"] == TASK)

def heap(a, strict):
    n = len(a)
    for i in range(n):
        for c in (2 * i + 1, 2 * i + 2):
            if c < n and (a[i] >= a[c] if strict else a[i] > a[c]):
                return False
    return True

q = {"Q1": []}
rest = []
for it in group["items"]:
    a = json.loads(it["args"])[0]
    if heap(a, False) != heap(a, True):
        q["Q1"].append(it["index"])
    else:
        rest.append(it["index"])
# Q1 预期为空；保留这段判断是为了让复核者能看到"相等"这一情形已经检查过。
out_q = {k: sorted(v) for k, v in q.items() if v}
print(json.dumps({"questions": out_q, "rest": sorted(rest)}))
