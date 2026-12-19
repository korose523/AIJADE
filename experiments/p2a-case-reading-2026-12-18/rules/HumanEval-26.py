# HumanEval/26 "From a list of integers, remove all elements that occur more than once.
#               Keep order of elements left the same as in the input."
# 题面直接读法（本脚本采用）：凡是在列表里出现不止一次的数，所有出现都删掉；剩下的按原顺序。
# Q1: 列表里有重复的数。另一种读法"重复的只留一个（去重）"会给出不同答案。
# 没有重复的列表（含空列表）两种读法答案相同，归入 rest。
import json, sys
from collections import Counter
TASK = "HumanEval/26"
data = json.load(open(sys.argv[1], encoding="utf-8"))
group = next(g for g in data["groups"] if g["task"] == TASK)

def remove_all(l):
    c = Counter(l)
    return [x for x in l if c[x] == 1]

def keep_first(l):
    out = []
    for x in l:
        if x not in out:
            out.append(x)
    return out

q = {"Q1": []}
rest = []
for it in group["items"]:
    l = json.loads(it["args"])[0]
    if remove_all(l) != keep_first(l):
        q["Q1"].append(it["index"])
    else:
        rest.append(it["index"])
print(json.dumps({"questions": {k: sorted(v) for k, v in q.items()}, "rest": sorted(rest)}))
