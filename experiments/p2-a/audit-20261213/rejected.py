"""Verify the rejected December 2 starts. These inputs never enter the estimators."""
import argparse
import json
from pathlib import Path
from read_archive import file_hash, records, require

HERE = Path(__file__).resolve().parent
REJECTED = (
    ("templateA-aborted-145209", "warmup", 90, 25),
    ("templateA-interrupted-20261202-1554", "interrupted", 4448, 994)
)
FILES = ("candidates.jsonl", "trials.jsonl", "calls.jsonl")


def validate(items, *, warmup, steps, calls):
    candidates, trials, requests = (items[k] for k in FILES)
    require(len(trials) == len(candidates) == steps and len(requests) == calls,
            "rejected-run population changed")
    for i, (program, trial) in enumerate(zip(candidates, trials)):
        require(program["step"] == i and program["skillId"] == trial["skillId"]
                and program["execOk"] is trial["execOk"] and program["reused"] is trial["reused"],
                f"rejected start misaligned at {i}")
    for i, request in enumerate(requests):
        require(request["callIndexInLoad"] == i and request["warmUp"] is (warmup and i == 0)
                and 0 <= request["step"] < steps, f"rejected call misaligned at {i}")


def inventory(root):
    result = {"role": "REJECTED_NEVER_POOL", "date": "2026-12-02", "starts": {}}
    for folder, key, steps, calls in REJECTED:
        paths = sorted((root / folder).rglob("*.jsonl"))
        require(len(paths) == len(FILES) and {f.name for f in paths} == set(FILES)
                and len({p.parent for p in paths}) == 1, "missing or extra rejected files")
        data = {p.name: list(records(p)) for p in paths}
        validate(data, warmup=key == "warmup", steps=steps, calls=calls)
        result["starts"][key] = {"sha256": {p.name: file_hash(p) for p in paths},
                                 "steps": steps, "calls": calls, "analysisRows": 0}
    return result


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("archive", type=Path)
    cli.add_argument("--check", action="store_true")
    args = cli.parse_args()
    result = inventory(args.archive)
    if args.check:
        require(result == json.loads((HERE / "rejected.json").read_bytes()), "rejected run bytes differ")
        print("Both rejected starts are present and excluded.")
    else:
        print(json.dumps(result, indent=2))
