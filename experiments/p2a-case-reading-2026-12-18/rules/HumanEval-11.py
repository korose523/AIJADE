# HumanEval/11 两个只含 0 和 1 的字符串逐位异或。
# 题面直接读法：同一位置两个字符不同得 1、相同得 0，结果位数与输入相同（开头的 0 保留）。
# Q1（复核者新增）：期望值开头是 0 且不止一位的用例。若有人把两串当作二进制数整体异或、
#     再把结果数写回字符串，开头的 0 会被去掉（例如 "0101" 和 "0000" 得 "101"），答案不同。
# Q2：输入含 0/1 以外的字符或两串不等长的用例（本题实际没有这样的用例，故不输出）。
import json, sys
TASK = "HumanEval/11"
data = json.load(open(sys.argv[1], encoding="utf-8"))
group = next(g for g in data["groups"] if g["task"] == TASK)
q = {"Q1": []}
odd = []
rest = []
for it in group["items"]:
    a, b = json.loads(it["args"])
    expected = json.loads(it["expected"])
    hit = False
    if not (set(a + b) <= set("01") and len(a) == len(b)):
        odd.append(it["index"]); hit = True
    if len(expected) > 1 and expected[0] == "0":
        q["Q1"].append(it["index"]); hit = True
    if not hit:
        rest.append(it["index"])
if odd:
    q["Q2"] = sorted(odd)
print(json.dumps({"questions": {k: sorted(v) for k, v in q.items()}, "rest": sorted(rest)}))
