"""Reconstruct the denominators of the archived supplementary tests. No program is run."""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path

from read_archive import BANK, RUN, SELECTION

ROOT = Path(__file__).resolve().parent
PIN = {"A": "420020dd110c48398c52aafd2f11e788bbbfe75626315826cc2feb645b7a88a6",
       "B": "b1050abc20981b6e588e1bc7fd6793c74f11122bb13246b1e56b858c75f47170"}


def require(ok, label):
    if not ok:
        raise ValueError(label)


def count(x, minimum=0):
    require(type(x) is int and x >= minimum, "invalid count")
    return x


def summarize(doc, allowed):
    """Keep empty suites, complete disagreement, mixed and full agreement separate."""
    rows = doc["perTask"]
    bank = doc["publicBank"]
    require(doc["run"] == RUN and bank["manifestSha256"] == BANK, "run / bank identity")
    require(bank["tasksNotInBank"] == [] and count(bank["tasksInRun"]) == count(bank["tasksRead"])
            == count(doc["tasks"]) == len(rows), "incomplete bank read")
    seen, mixed, omitted = set(), [], []
    out = dict.fromkeys(("passingPairs", "noSuitePairs", "eligiblePairs", "disagreeingPairs",
                         "uniformDisagreementTasks", "uniformDisagreementPairs", "mixedPairs",
                         "disagreementsOnMixedTasks", "agreementOnlyTasks", "agreementOnlyPairs",
                         "tasksWithSuite", "tasksWithDisagreement", "hiddenCases"), 0)
    for r in rows:
        task = r["task"]
        require(task in allowed and task not in seen, "unknown or repeated task")
        seen.add(task)
        n, d, h = count(r["candidates"], 1), count(r["disagreeing"]), count(r["hiddenCases"])
        require(d <= n and (h > 0 or d == 0), "impossible disagreement")
        out["passingPairs"] += n
        if h == 0:
            omitted.append({"task": task, "pairs": n})
            out["noSuitePairs"] += n
            continue
        out["tasksWithSuite"] += 1
        out["hiddenCases"] += h
        out["eligiblePairs"] += n
        out["disagreeingPairs"] += d
        out["tasksWithDisagreement"] += int(d > 0)
        if d == n:
            out["uniformDisagreementTasks"] += 1
            out["uniformDisagreementPairs"] += n
        elif d:
            mixed.append({"task": task, "pairs": n, "disagreements": d})
            out["mixedPairs"] += n
            out["disagreementsOnMixedTasks"] += d
        else:
            out["agreementOnlyTasks"] += 1
            out["agreementOnlyPairs"] += n
    for field, key in (("tasksWithHiddenSuite", "tasksWithSuite"), ("hiddenCases", "hiddenCases"),
                       ("candidates", "eligiblePairs"), ("disagreeing", "disagreeingPairs"),
                       ("tasksWithDisagreement", "tasksWithDisagreement")):
        require(count(doc[field]) == out[key], "header disagrees with task counts: " + field)
    out.update(tasksWithPasses=len(seen), noSuiteTasks=len(omitted), mixedTasks=len(mixed),
               tasksWithoutPasses=len(allowed)-len(seen))
    return {"counts": out, "noSuite": omitted, "mixed": mixed}


def archived_pairs(archive, pins, doc, allowed):
    """Optional private check against all execution steps. Do not publish generated code."""
    data = {}
    for name in ("trials.jsonl", "candidates.jsonl"):
        raw = (archive/name).read_bytes()
        require(sha256(raw).hexdigest() == pins[name], "changed raw " + name)
        data[name] = [json.loads(r) for r in raw.splitlines() if r.strip()]
    require(len(data["trials.jsonl"]) == len(data["candidates.jsonl"]) == 11760, "execution count")
    pairs = defaultdict(list)
    outcomes = {}
    for i, (trial, cand) in enumerate(zip(data["trials.jsonl"], data["candidates.jsonl"])):
        task = trial["taskId"]
        require(task in allowed and count(cand["step"]) == i and cand["skillId"] == trial["skillId"]
                and trial["execOk"] is cand["execOk"] and type(cand["execOk"]) is bool, "step mismatch")
        require(cand["publicBankManifestSha256"] == trial["publicBankManifestSha256"] == BANK,
                "step bank")
        code = cand["code"]
        require(isinstance(code, str) and code, "missing candidate source")
        key = (task, sha256(code.encode("utf-8")).hexdigest())
        require(outcomes.setdefault(key, trial["execOk"]) == trial["execOk"], "inconsistent original labels")
        pairs[key].append(i)
    expected = {row["task"]: row["candidates"] for row in doc["perTask"]}
    actual = Counter(t for (t, h), passed in outcomes.items() if passed)
    require(dict(actual) == expected, "candidate population per task")
    return [{"task": key[0], "sourceSha256": key[1], "originalTestsPassed": outcomes[key],
             "steps": ids} for key, ids in sorted(pairs.items())]


def reproduce(base, raw=None):
    selection = (base/"selection/selected-tasks.txt").read_bytes().replace(b"\r\n", b"\n")
    require(sha256(selection.replace(b"\n", b"\r\n")).hexdigest() == SELECTION, "task selection")
    allowed = set(selection.decode().splitlines())
    require(len(allowed) == 73, "73 tasks")
    source = json.loads((ROOT/"clusters.json").read_bytes())
    report = {"unit": "distinct task and exact source, separately per template",
              "scope": "Descriptive disagreement on perturbed inputs. Empty suites are outside the denominator. "
                       "No individual flags are imputed on mixed tasks. No semantic decisions or re-execution.",
              "sha256": PIN, "templates": {}}
    private = {}
    for t in "AB":
        content = (base/"department-20261202"/("template"+t+"-differential.json")).read_bytes()
        run = source["runs"][t]
        require(sha256(content.replace(b"\r\n", b"\n")).hexdigest() == PIN[t]
                == run["sha256"]["differential.json"], "differential digest")
        doc = json.loads(content)
        group = summarize(doc, allowed)
        require({k:doc[k] for k in run["differential"]} == run["differential"], "archive totals")
        report["templates"][t] = group
        if raw:
            folder = raw/"main-run"/("template"+t)/RUN
            rows = archived_pairs(folder, run["sha256"], doc, allowed)
            failed = [x for x in rows if not x["originalTestsPassed"]]
            require(len(failed) == run["distinctFailed"]["taskCodePairs"]
                    and len({x["sourceSha256"] for x in failed}) == run["distinctFailed"]["uniqueSourceTexts"],
                    "reverse-check population")
            private[t] = rows
    return report, private


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--p2a", type=Path, default=ROOT.parent)
    p.add_argument("--archives", type=Path, help="Optional original directory containing main-run")
    p.add_argument("--private-index", type=Path, help="New private JSON file with source digests and original step IDs")
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    if args.private_index and not args.archives:
        p.error("--private-index requires --archives")
    report, private = reproduce(args.p2a, args.archives)
    text = json.dumps(report, indent=2, sort_keys=True, allow_nan=False) + "\n"
    if args.check:
        require(text == (ROOT/"differential-coverage.json").read_text(encoding="utf-8"), "public coverage mismatch")
        print("Both differential reports reproduced by task.")
    else:
        print(text, end="")
    if args.private_index:
        with args.private_index.open("x", encoding="utf-8") as f:
            json.dump(private, f, sort_keys=True)
            f.write("\n")


if __name__ == "__main__":
    main()
