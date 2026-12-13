"""Read the bounded examples in the pinned P2-A reports. Never evaluate an example."""
from hashlib import sha256
import json

from differential_coverage import PIN, ROOT, count, reproduce, require

MARKER = "/*bigint*/null"


def fields(line):
    """Read a JSON argument array. The two display values can contain non-JSON text."""
    require(isinstance(line, str) and line.startswith("args "), "example prefix")
    arguments, end = json.JSONDecoder().raw_decode(line, len("args "))
    suffix = ": reference "
    require(isinstance(arguments, list) and line[end:].startswith(suffix), "arguments")
    values = line[end+len(suffix):]
    require(values.count(", candidate ") == 1, "ambiguous display values")
    reference, candidate = values.split(", candidate ")
    return line[len("args "):end], reference, candidate


def inspect(rows):
    """The logger saves at most two first-failure displays per task, not a program trace."""
    texts, inputs, fallback, identical, seen = set(), set(), {}, {}, set()
    total = eligible = flagged = 0
    for row in rows:
        task = row["task"]
        require(isinstance(task, str) and task and task not in seen, "task identity")
        seen.add(task)
        hidden, n, d = count(row["hiddenCases"]), count(row["candidates"], 1), count(row["disagreeing"])
        require(d <= n and (hidden or not d), "pair count")
        if hidden:
            eligible += n
            flagged += d
        examples = row["examples"]
        require(isinstance(examples, list) and len(examples) <= min(d, 2), "display cap")
        for line in examples:
            raw, reference, candidate = fields(line)
            inputs.add((task, raw))
            texts.add((task, line))
            total += 1
            if MARKER in reference or MARKER in candidate:
                fallback[task] = fallback.get(task, 0) + 1
            if reference == candidate:
                identical[task] = identical.get(task, 0) + 1
    omitted = set(fallback)
    # Diagnostic only. Drop whole tasks from both counts, never individual examples.
    rest = [r for r in rows if r["task"] not in omitted and r["hiddenCases"]]
    return {
        "archivedFlagsAndEligiblePairs": [flagged, eligible],
        "displayRows": total,
        "distinctTaskAndText": len(texts),
        "distinctTaskAndArguments": len(inputs),
        "identicalDisplayRows": identical,
        "bigintMarkerRows": fallback,
        "withoutWholeTasksShowingMarker": [sum(r["disagreeing"] for r in rest),
                                           sum(r["candidates"] for r in rest)],
    }


def audit(base=ROOT.parent):
    coverage, _ = reproduce(base)
    results = {}
    for template in "AB":
        path = base / "department-20261202" / f"template{template}-differential.json"
        raw = path.read_bytes().replace(b"\r\n", b"\n")
        require(sha256(raw).hexdigest() == PIN[template], "report identity")
        result = inspect(json.loads(raw)["perTask"])
        counts = coverage["templates"][template]["counts"]
        require(result["archivedFlagsAndEligiblePairs"] ==
                [counts["disagreeingPairs"], counts["eligiblePairs"]], "eligible pairs")
        results[template] = result
    return results


if __name__ == "__main__":
    print(json.dumps(audit(), indent=2, sort_keys=True))
