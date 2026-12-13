"""Compile anonymous P2-A request counts from the pinned private archives.

No model calls, code execution, label corrections or source strings in output.
Occurrence is defined by SHA-256 of the request within a load across both cells.
"""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path

from read_archive import CELLS, RUN, SELECTION, digest, file_hash, require, records, verdict
from report import load_counts

HERE = Path(__file__).resolve().parent
PILOT = "4737367531dd7da3d69d68da3534ea4a6ddda80aa154f1cd08fac04ab9d250ca"


def pilot_inputs(public):
    task_bytes = (public/"selection/selected-tasks.txt").read_bytes().replace(b"\r\n", b"\n")
    require(digest(task_bytes.replace(b"\n", b"\r\n")) == SELECTION, "task order")
    tasks = task_bytes.decode("utf-8-sig").splitlines()
    path = public/"difficulty-pilot/pilot.jsonl"
    require(digest(path.read_bytes().replace(b"\r\n", b"\n")) == PILOT, "pilot changed")
    rows = {row["taskId"]: row for row in records(path)}
    require(len(rows) == 422 and len(set(tasks)) == len(tasks) == 73, "pilot population")
    for task in tasks:
        r = rows[task]
        first = r["candidates"][0]
        require(r["temperatures"] == [0, 0.4, 0.8] and first["temperature"] == 0
                and set(r["usable"]) == {True, False}, "pilot selection")
        require(first["codeSha256"] == digest(first["code"].encode()), "pilot source")
    return tasks, rows


def components(first, pilot):
    """Per task, compare to temperature zero without conflating prompt and source."""
    counts = Counter()
    for task, (request, code, ok) in first.items():
        p = pilot[task]
        prompt_diff = p["promptSha256"] != request
        code_diff = p["candidates"][0]["codeSha256"] != code
        label_diff = p["usable"][0] != ok
        counts["differentPrompt"] += int(prompt_diff)
        counts["differentSource"] += int(code_diff)
        counts["differentUsability"] += int(label_diff)
        counts["differentSourceSamePrompt"] += int(code_diff and not prompt_diff)
        counts["differentUsabilitySameSource"] += int(label_diff and not code_diff)
        counts["pilotUsableToUnusable"] += int(label_diff and not ok)
        counts["pilotUnusableToUsable"] += int(label_diff and ok)
    return {"tasks": len(first), **counts}


def position_row(ordered):
    """[first cell, first PASS, later PASS/FAIL by cell]. Ordered at request level."""
    c, decision = ordered[0]
    tail = Counter(ordered[1:])
    return [c, int(decision), *[tail[cell, d] for cell in (0, 1) for d in (True, False)]]


def compile_one(folder, tasks, pilot, bound):
    for name in ("trials.jsonl", "candidates.jsonl", "calls.jsonl"):
        require(file_hash(folder/name) == bound["sha256"][name], name + " not bound")
    traces = list(records(folder/"trials.jsonl"))
    candidates = list(records(folder/"candidates.jsonl"))
    require(len(traces) == len(candidates) == 11760, "step population")
    last = {r["skillId"]: r["execOk"] for r in traces}
    require(len(last) == bound["skills"], "skill population")
    firsts = {cell: {} for cell in CELLS}
    all_firsts = {}
    requests, ids = {}, {}
    decisions = defaultdict(list)
    sequence = Counter()
    observed = set()
    for i, call in enumerate(records(folder/"calls.jsonl")):
        step = call["step"]
        trial, cand = traces[step], candidates[step]
        skill = trial["skillId"]
        task, cell = trial["taskId"], trial["condition"]
        code = digest(cand["code"].encode())
        prompt = digest(call["prompt"].encode())
        sequence[prompt] += 1
        require(call["callIndexInLoad"] == i and call["load"] == 1 and
                call["occurrenceInLoad"] == sequence[prompt] and prompt == call["promptSha256"]
                and not trial["reused"] and call["taskId"] == task and cand["step"] == step
                and skill == cand["skillId"] and call["warmUp"] is False, "trajectory")
        if call["stage"] == "generation":
            if trial["round"] == 0:
                value = (prompt, code, trial["execOk"])
                firsts[cell].setdefault(task, value)
                all_firsts.setdefault(task, value)
            continue
        require(call["stage"] == "verification" and cell in CELLS[2:] and skill not in observed, "verification")
        d = "fail" if call["doneReason"] == "length" else verdict(call["reply"])[0]
        require(trial["selfVerdict"] == d and type(last[skill]) is bool, "decision")
        observed.add(skill)
        key = (task, code)
        require(requests.setdefault(key, prompt) == prompt and ids.setdefault(prompt, key) == key,
                "request not one-to-one with program")
        key = (tasks.index(task), prompt, int(last[skill]))
        decisions[key].append((CELLS[2:].index(cell), d == "pass"))
    require(len(observed) == bound["calls"]["verification"] and len(requests) == len(decisions),
            "outcome or request conflict")
    require(all(len(x) == 73 for x in firsts.values()), "missing pilot comparisons")
    return {"pilot": {"firstInRun": components(all_firsts, pilot),
                      **{k: components(v, pilot) for k, v in firsts.items()}},
            "programs": [[task, ok, *position_row(rows)] for (task, _, ok), rows in decisions.items()]}


def assemble(root, public):
    data = load_counts(HERE/"clusters.json")
    tasks, pilot = pilot_inputs(public)
    return {"pilotLfSha256": PILOT, "format": "p2a-positions-1",
            "row": ["taskIndex", "usable", "firstCellEF", "firstPass",
                    "laterPassEF0", "laterFailEF0", "laterPassEF1", "laterFailEF1"],
            "templates": {t: compile_one(root/"main-run"/("template"+t)/RUN, tasks, pilot, data["runs"][t])
                          for t in "AB"}}


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("archive", type=Path)
    cli.add_argument("--p2a", type=Path, default=HERE.parent)
    cli.add_argument("--check", action="store_true")
    args = cli.parse_args()
    counts = assemble(args.archive, args.p2a)
    if args.check:
        require(json.loads((HERE/"positions.json").read_bytes()) == counts, "occurrence counts")
        print("Both request ledgers match the pilot comparisons and public program counts.")
    else:
        print(json.dumps(counts, separators=(",", ":"), allow_nan=False))
