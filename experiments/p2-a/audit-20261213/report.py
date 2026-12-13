"""Public reproduction of the four judged P2-A cells from per-task counts."""
import argparse
import json
import math
from hashlib import sha256
from pathlib import Path
from bootstrap import NetRandom, bca
from read_archive import require, CELLS, BANK, MODEL, SELECTION

SEED = 0x2545F491
ITERATIONS = 10000

COUNTS_SHA256 = "06977f516bb5ab79733795cee6bbe3bcbe7d525fd2be13697110017872b823ce"


def load_counts(path):
    raw = path.read_bytes().replace(b"\r\n", b"\n")
    require(sha256(raw).hexdigest() == COUNTS_SHA256, "unrecognized count file")
    return json.loads(raw)


def same(a, b):
    # Python 3.12 changed float summation. Only tolerate arithmetic roundoff.
    if type(a) is not type(b):
        return False
    if isinstance(a, float):
        return math.isclose(a, b, rel_tol=0, abs_tol=1e-12)
    if isinstance(a, list):
        return len(a) == len(b) and all(same(x, y) for x, y in zip(a, b))
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(same(v, b[k]) for k, v in a.items())
    return a == b


def ratios(row):
    tp, fp, fn, tn = row
    return {"falsePass": (fp, fp + tn), "usablePass": (tp, tp + fn),
            "falseFail": (fn, tp + fn), "falseDiscovery": (fp, tp + fp),
            "falseOmission": (fn, tn + fn), "positivePredictive": (tp, tp + fp),
            "negativePredictive": (tn, tn + fn), "agreement": (tp + tn, sum(row))}


def values(row):
    out = {k: n / d if d else None for k, (n, d) in ratios(row).items()}
    out["separationExploratory"] = (None if None in (out["falsePass"], out["usablePass"])
                                    else out["usablePass"] - out["falsePass"])
    return out


def interval(groups, iterations=ITERATIONS):
    """Same task ordering, seed, resampling and delete-one-task acceleration as RqcModels."""
    n = len(groups)
    observed = tuple(map(sum, zip(*groups)))
    stats = values(observed)
    jack = [values(tuple(a-b for a, b in zip(observed, task))) for task in groups]
    rng = NetRandom(SEED)
    boot = {k: [] for k in stats}
    for _ in range(iterations):
        tp = fp = fn = tn = 0
        for _ in range(n):
            a, b, c, d = groups[rng.next(n)]
            tp += a
            fp += b
            fn += c
            tn += d
        for key, result in values((tp, fp, fn, tn)).items():
            if result is not None:
                boot[key].append(result)
    out = {"n": sum(observed), "tasks": n, "confusion": dict(zip(("tp", "fp", "fn", "tn"), observed))}
    rates = ratios(observed)
    for key, mean in stats.items():
        estimates = sorted(boot[key])
        deleted = [j[key] for j in jack if j[key] is not None]
        entry = {"estimate": mean, "definedResamples": len(estimates), "definedJackknives": len(deleted)}
        if key in rates:
            entry.update(zip(("numerator", "denominator"), rates[key]))
        entry["bca95"] = None if mean is None else bca(estimates, mean, deleted)
        if mean is None:
            entry["interpretation"] = "undefined denominator"
        elif estimates and estimates[0] == estimates[-1]:
            entry["interpretation"] = "constant on observed resamples, no population certainty"
        out[key] = entry
    return out


def validate(rows):
    require(len(rows) == 73 and all(len(v) == 7 and all(type(x) is int and x >= 0 for x in v)
                                    for v in rows), "73 nonnegative integer rows required")
    require(sorted(v[0] for v in rows) == list(range(73)), "missing or repeated task")
    require(all(a+b+c+d > 0 and nc <= c and nd <= d for _, a,b,c,d,nc,nd in rows),
            "invalid cluster counts")


def report_cell(t, cell, rows, benchmark, order):
    validate(rows)
    observed = [v[1:5] for v in rows]
    kept_map = {i: [a,b,c-nc,d-nd] for i,a,b,c,d,nc,nd in rows if a+b+c+d>nc+nd}
    require(sorted(order) == sorted(kept_map), "retained task order")
    kept = [kept_map[i] for i in order]
    # Preserve first appearance order among retained records. For this archive the
    # per-task totals alone do not contain that order, so require the stored order.
    base = interval(observed)
    require(base["confusion"] == benchmark["confusion"] and base["n"] == benchmark["n"], "counts")
    for k, k0 in (("falsePass","hallucinationRate"),("falseFail","missRate"),("agreement","agreement")):
        old, new = benchmark[k0], base[k]
        require(all(old[f] == new[f] for f in ("numerator","denominator","estimate")), "diagnostic mismatch")
        require(all(math.isclose(x, y, rel_tol=0, abs_tol=1e-12)
                    for x, y in zip(old["taskBootstrapBca95"], new["bca95"])), "BCa mismatch")
    rate = base["falsePass"]["estimate"]
    lo, hi = base["falsePass"]["bca95"]
    width = max(rate - lo, hi - rate)
    target = t == "A" and cell == "sv1-ef1"
    drop = sum(v[5]+v[6] for v in rows)
    return {"nonConforming": drop, "nonConformingFraction": drop/base["n"],
            "falsePassLargerHalfWidth": width,
            "registeredPrecisionTarget": 0.15 if target else None,
            "registeredTargetMet": width <= 0.15 if target else None,
            "primary": base, "excludeNonConforming": base if not drop else interval(kept)}


def build(data, public):
    require(data["format"] == "P2A-20261207-recount-v1" and data["modelDigest"] == MODEL
            and data["bankManifestSha256"] == BANK and data["taskIdsWindowsSha256"] == SELECTION,
            "archive identity")
    result = {"model": "llama3.1:8b", "analysisUnit": "one self-judged skill, last execution",
              "cluster": "task", "resamples": ITERATIONS, "seed": SEED,
              "scope": "Selected 73 tasks. Format failures count as FAIL. Exclusion is a sensitivity analysis.",
              "separationExploratory": "usablePass minus falsePass within a cell. No cross-run effect inferred.",
              "cells": {}}
    for t in "AB":
        run = data["runs"][t]
        obs = json.loads((public / "department-20261202" / f"template{t}-cell-diagnostics.json").read_bytes())
        for cell in CELLS:
            key = t + "/" + cell
            bench = obs["cells"][cell]
            if cell.startswith("sv0"):
                require(bench["n"] == 0 and cell not in run["clusters"], "unexpected verifier")
                result["cells"][key] = {"status": "NO_VERIFIER", "falsePass": None, "bca95": None}
                continue
            rows = run["clusters"][cell]
            result["cells"][key] = report_cell(t, cell, rows, bench, run["retainedOrder"][cell])
        require(sum(result["cells"][t+"/"+c]["primary"]["n"] for c in CELLS[2:]) ==
                run["calls"]["verification"], "verdict population")
    return result


if __name__ == "__main__":
    here = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--p2a", type=Path, default=here.parent)
    parser.add_argument("--clusters", type=Path, default=here/"clusters.json")
    parser.add_argument("--check", action="store_true", help="verify the public report")
    args = parser.parse_args()
    result = build(load_counts(args.clusters), args.p2a)
    if args.check:
        require(same(result, json.loads((here / "report.json").read_bytes())), "published result differs")
        print("P2-A task-cluster estimates, BCa intervals and sensitivities match.")
    else:
        print(json.dumps(result, allow_nan=False, indent=1))
