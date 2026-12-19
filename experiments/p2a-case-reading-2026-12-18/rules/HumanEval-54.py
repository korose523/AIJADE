# HumanEval/54 "Check if two words have the same characters."
# 题面直接读法（本脚本采用）：两个字符串出现过的字符种类完全相同（不计次数，区分大小写，数字和标点也算字符）。
# Q1: 只比较"有哪些字符"与"连次数也一样"两种读法答案不同的用例（只有原题示例能定出：不计次数）。
# Q2: 区分大小写与不区分大小写两种读法答案不同的用例。
# Q3: 把数字、标点、空格也算字符与只看字母两种读法答案不同的用例。
import json, sys
from collections import Counter
TASK = "HumanEval/54"
data = json.load(open(sys.argv[1], encoding="utf-8"))
group = next(g for g in data["groups"] if g["task"] == TASK)
q = {"Q1": [], "Q2": [], "Q3": []}
rest = []
for it in group["items"]:
    a, b = json.loads(it["args"])
    plain = set(a) == set(b)
    count_reading = Counter(a) == Counter(b)
    nocase_reading = set(a.lower()) == set(b.lower())
    letters_reading = {c for c in a if c.isalpha()} == {c for c in b if c.isalpha()}
    hit = False
    if plain != count_reading:
        q["Q1"].append(it["index"]); hit = True
    if plain != nocase_reading:
        q["Q2"].append(it["index"]); hit = True
    if plain != letters_reading:
        q["Q3"].append(it["index"]); hit = True
    if not hit:
        rest.append(it["index"])
print(json.dumps({"questions": {k: sorted(v) for k, v in q.items()}, "rest": sorted(rest)}))
