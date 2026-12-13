"""Late completion of prespecified diagnostics, with separately identified analyst choices.

Every input is bound to a population of tasks. No code generation or oracle execution.
"""
import argparse
from collections import Counter, defaultdict
import json
import math
from pathlib import Path

from bootstrap import NetRandom, bca
from position_counts import HERE, PILOT, pilot_inputs
from read_archive import MODEL, digest, require, records
from report import ITERATIONS, SEED, load_counts, ratios, same
from task_overlap import LEGACY, extract

POSITION_SHA = "5526ea7da42a8dc5231a8c7a1acc6e8310f59c56687454b2634377a5dbbb7552"
SECOND_SEED = 0x2AB3523D
RATES = ("falsePass", "falseFail", "falseDiscovery", "falseOmission")
ERROR_GAP = "falseFailMinusFalsePass"
CELLS = ("sv1-ef0", "sv1-ef1", "pooled-verification-cells")


def load_positions(public):
    pilot_inputs(public)
    raw = (HERE/"positions.json").read_bytes().replace(b"\r\n", b"\n")
    require(digest(raw) == POSITION_SHA, "unexpected position counts")
    data = json.loads(raw)
    require(data["format"] == "p2a-positions-1" and data["pilotLfSha256"] == PILOT, "wrong population")
    return data["templates"]


def wilson(n, d):
    if not d:
        return None
    z = 1.959963984540054
    p = n/d
    center = (p+z*z/(2*d))/(1+z*z/d)
    half = z*math.sqrt((p*(1-p)+z*z/(4*d))/d)/(1+z*z/d)
    return [0.0 if not n else center-half, 1.0 if n == d else center+half]


def percentile(sorted_values):
    if len(sorted_values) < 100:
        return None

    def q(p):
        i = (len(sorted_values)-1)*p
        a = int(i)
        return sorted_values[a]+(i-a)*(sorted_values[math.ceil(i)]-sorted_values[a])
    return [q(.025), q(.975)]


def rates(row):
    out = {k: n/d if d else None for k, (n, d) in ratios(row).items() if k in RATES}
    out[ERROR_GAP] = (None if None in (out["falseFail"], out["falsePass"])
                      else out["falseFail"]-out["falsePass"])
    return out


def describe(rows):
    counts = tuple(map(sum, zip(*rows))) if rows else (0, 0, 0, 0)
    return {"tpFpFnTn": list(counts), "n": sum(counts), "tasksWithObservations": sum(any(v) for v in rows),
            "rates": rates(counts)}


def tally(rows, seed, iterations=ITERATIONS):
    # Keep the same resampled task indices across all four rates and both error terms.
    result = describe(rows)
    n = len(rows)
    result["clustersSampled"] = n
    full = result["tpFpFnTn"]
    rng = NetRandom(seed)
    jack = [rates(tuple(a-b for a, b in zip(full, r))) for r in rows]
    draws = {key: [] for key in result["rates"]}
    for _ in range(iterations):
        tp = fp = fn = tn = 0
        for _ in range(n):
            a, b, c, d = rows[rng.next(n)]
            tp += a
            fp += b
            fn += c
            tn += d
        for key, value in rates((tp, fp, fn, tn)).items():
            draws[key].append(value)
    for key, estimate in result["rates"].items():
        boot = sorted(x for x in draws[key] if x is not None)
        j = [r[key] for r in jack if r[key] is not None]
        out = {"estimate": estimate, "definedDraws": len(boot), "definedDeletions": len(j),
               "percentile95": percentile(boot), "bca95": None if estimate is None or len(j) < n
               else bca(boot, estimate, j), "constantOnDefinedDraws": bool(boot and boot[0] == boot[-1])}
        if key != ERROR_GAP:
            num, den = ratios(full)[key]
            out.update({"num": num, "den": den, "descriptiveWilson95": wilson(num, den)})
        result["rates"][key] = out
    return result, draws


def compare(left, right):
    """Subtract at the same draw index with independently seeded task samples.

    Some rare outcomes have undefined draws. Never pair compressed valid samples.
    """
    output = {}
    for key in left[1]:
        a, b = left[0]["rates"][key]["estimate"], right[0]["rates"][key]["estimate"]
        require(len(left[1][key]) == len(right[1][key]), "unmatched draw counts")
        diff = sorted(x-y for x, y in zip(left[1][key], right[1][key]) if x is not None and y is not None)
        output[key] = {"current": a, "archive": b, "difference": None if None in (a,b) else a-b,
                       "definedDraws": len(diff), "independentPercentile95": percentile(diff)}
    return output


def interpret_program(r, which):
    """Return the row's contribution in EF0, EF1 or the union. EF1 is not a new load."""
    require(len(r) == 8 and all(type(x) is int and x >= 0 for x in r), "program counts")
    task, ok, first_cell, first_pass, p0, f0, p1, f1 = r
    require(task < 73 and max(ok, first_cell, first_pass) <= 1 and which in (0, 1, 2), "row key")
    require(not (p0+p1 and f0+f1), "later decisions disagree, need explicit rule")
    later_pass = int(p0+p1 > 0) if p0+p1+f0+f1 else first_pass
    take_first = int(which in (first_cell, 2))
    take_pass, take_fail = [(p0,f0),(p1,f1),(p0+p1,f0+f1)][which]
    n = take_first+take_pass+take_fail

    def counts(p, f):
        return [ok*p, (1-ok)*p, ok*f, (1-ok)*f]
    static_pass = first_pass*take_first + (1-take_first)*later_pass
    return {"observed": counts(first_pass*take_first+take_pass, (1-first_pass)*take_first+take_fail),
            "first": counts(first_pass*take_first, (1-first_pass)*take_first),
            "later": counts(take_pass,take_fail),
            "allFirst": counts(n*first_pass, n*(1-first_pass)),
            "allLaterKeepSingleton": counts(n*later_pass, n*(1-later_pass)),
            "distinct": counts(int(n>0)*static_pass, int(n>0)*(1-static_pass))}


def collect(public_rows, which, order):
    require(len(order) == 73 and set(order) == set(range(73)), "task identities")
    cells = defaultdict(lambda: [[0]*4 for _ in range(73)])
    for r in public_rows:
        for name, values in interpret_program(r, which).items():
            dst = cells[name][r[0]]
            for j, x in enumerate(values):
                dst[j] += x
    return {key: [rows[i] for i in order] for key, rows in cells.items()}


def identify(model, summary):
    engine = "llama3.1:8b" if model == "8B" else "qwen2.5-coder:7b-instruct"
    template = "B" if model == "7B-control-B" else "A"
    cfg, sampling = summary["config"], summary["sampling"]
    require(cfg["model"] == sampling["model"] == engine and
            cfg.get("verifyTemplate", "A") == template, "archive model or template")
    digest_id = sampling.get("modelDigest")
    if model == "8B":
        require(digest_id == MODEL, "different Llama digest")
    if model.startswith("7B-control"):
        require(digest_id == "dae161e27b0e90dd1856c8bb3209201fd6736d8eb66298e75ed87571486f4364", "Qwen control")
    return {"engine": engine, "template": template, "modelDigest": digest_id}


def legacy_rows(path, pinned):
    grouped, meta = extract(path, 7200, 44)
    require(meta["trialsLfSha256"] == pinned["trialsLfSha256"], "archived trials")
    cand = path/"candidates.jsonl"
    cp = digest(cand.read_bytes().replace(b"\r\n", b"\n"))
    tr = list(records(path/"trials.jsonl"))
    cs = list(records(cand))
    require(len(cs) == len(tr) == 7200, "archived candidates")
    last = {r["skillId"]: r["execOk"] for r in tr}
    distinct, conflicts = {}, Counter()
    for i, (r, c) in enumerate(zip(tr, cs)):
        require((c["step"], c["skillId"], c["execOk"], c["reused"]) ==
                (i, r["skillId"], r["execOk"], r["reused"]), "archive binding")
        if r["selfVerdict"] is None or r["reused"]:
            continue
        key = (r["taskId"], c["code"])
        value = (r["selfVerdict"], last[r["skillId"]])
        for cell in (r["condition"], CELLS[-1]):
            pos = cell, key
            prior = distinct.setdefault(pos, value)
            require(prior[1] == value[1], "conflicting recorded outcome")
            if prior[0] != value[0]:
                conflicts[pos] += 1
    result = {}
    for cell in CELLS:
        by_task = grouped[cell]
        dep = {task: [0]*4 for task in by_task}
        for (group, (task, _)), (d, ok) in distinct.items():
            if group == cell:
                dep[task][2*int(d == "fail")+int(not ok)] += 1
        result[cell] = (list(by_task.values()), list(dep.values()),
                        sum(group == cell for group, _ in conflicts))
    return cp, result

def build(public):
    bounds = load_counts(HERE/"clusters.json")
    previous = json.loads((HERE/"overlap.json").read_bytes())["legacy44"]
    original = json.loads((HERE/"report.json").read_bytes())["cells"]
    results = {"scope": "Late reconstruction from stored data. Timing and departures retained.",
               "unit": "Judged skill or distinct (task, source) at its first observed judgment in the stratum.",
               "position": "First occurrence of the request within its load, indexed across both feedback cells.",
               "static": "Change the verdict on the recorded trajectory. Keep the only observed verdict for singletons.",
               "uncertainty": "Task BCa and percentile 95%. Wilson is descriptive. Cross-run differences "
               "are independent-task percentile 95% with no causal or multiplicity claim.",
               "draws": ITERATIONS, "seedsCurrentArchive": [SEED, SECOND_SEED],
               "archive": {}, "public73": {}}
    archived = {}
    for model, rel in LEGACY.items():
        cp, cells = legacy_rows(public.parent/"rq-c"/rel, previous[model])
        raw_summary = (public.parent/"rq-c"/rel/"summary.json").read_bytes().replace(b"\r\n", b"\n")
        rec = results["archive"][model] = {**identify(model, json.loads(raw_summary)),
                                          "summaryLfSha256": digest(raw_summary),
                                          "candidatesLfSha256": cp, "cells": {}}
        for cell, (observations, distinct, conflicts) in cells.items():
            use = archived[model, cell] = {}
            entry = rec["cells"][cell] = {"programsWithMultipleVerdicts": conflicts}
            for unit, series in (("observed", observations), ("distinct", distinct)):
                use[unit] = tally(series, SECOND_SEED)
                entry[unit] = use[unit][0]
    for t, counts in load_positions(public).items():
        progs = counts["programs"]
        rec = results["public73"][t] = {"pilot": counts["pilot"], "uniqueRequests": len(progs),
                                        "singletons": sum(1 for p in progs if not sum(p[4:])),
                                        "changedVerdict": sum(1 for p in progs if p[4+p[3]]+p[6+p[3]]),
                                        "cells": {}}
        base = bounds["runs"][t]["clusters"]
        for idx, cell in enumerate(CELLS):
            rows = base.get(cell, base[CELLS[0]])
            grouped = collect(progs, idx, [r[0] for r in rows])
            if idx < 2:
                expected = [v[1:5] for v in rows]
            else:
                rows2 = {r[0]: r[1:5] for r in base[CELLS[1]]}
                expected = [[x+y for x,y in zip(r[1:5], rows2[r[0]])] for r in rows]
            require(grouped["observed"] == expected, "position counts do not add up")
            result = rec["cells"][cell] = {}
            for mode, series in grouped.items():
                if mode not in ("observed", "distinct"):
                    result[mode] = describe(series)
                    continue
                current = tally(series, SEED)
                if mode == "observed" and idx < 2:
                    for key in RATES:
                        expected_ci = original[t+"/"+cell]["primary"][key]["bca95"]
                        require(same(expected_ci, current[0]["rates"][key]["bca95"]), "cell CI mismatch")
                result[mode] = current[0]
                references = ("7B", "8B", "7B-control-A") if t == "A" else ("7B-control-B",)
                result[mode]["minusArchive"] = {name: compare(current, archived[name,cell][mode])
                                                 for name in references}
    return results


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--p2a", type=Path, default=HERE.parent)
    cli.add_argument("--check", action="store_true")
    args = cli.parse_args()
    report = build(args.p2a)
    if args.check:
        require(same(report, json.loads((HERE/"supplement.json").read_bytes())), "reconstruction changed")
        print("Pilot, first/later, distinct-program and independent task comparisons match.")
    else:
        print(json.dumps(report, allow_nan=False, indent=1))
