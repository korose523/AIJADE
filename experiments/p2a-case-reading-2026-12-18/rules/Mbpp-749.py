# Mbpp/749 把一串"写成文字的数字"按数值大小排序。
# Q1: 期望结果是数字(如 4)而不是原来的文字(如 "4")的用例。题面没说要把文字换成数字交回，
#     只有原题示例(模型看不到)显示要换成数字。凡结果非空的用例都属于这一类。
# Q2: 输入里有带空格(如 "7 ")或前面多写 0(如 "010")的文字，期望值把它当作 7、10。
import json, sys
TASK = "Mbpp/749"
data = json.load(open(sys.argv[1], encoding="utf-8"))
group = next(g for g in data["groups"] if g["task"] == TASK)
q = {"Q1": [], "Q2": []}
rest = []
for it in group["items"]:
    (strs,) = json.loads(it["args"])
    expected = json.loads(it["expected"])
    hit = False
    if any(not isinstance(v, str) for v in expected):
        q["Q1"].append(it["index"]); hit = True
    def unusual(s):
        body = s.lstrip("-")
        return s != s.strip() or (len(body) > 1 and body.startswith("0"))
    if any(unusual(s) for s in strs):
        q["Q2"].append(it["index"]); hit = True
    if not hit:
        rest.append(it["index"])
print(json.dumps({"questions": {k: sorted(v) for k, v in q.items()}, "rest": sorted(rest)}))
