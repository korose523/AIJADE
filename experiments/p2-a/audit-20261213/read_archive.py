"""Read the December 7 P2-A archives into anonymous task clusters. No candidate execution.

This tool accepts the two historical Llama runs only. It reads private artifacts
and emits counts, digests and scope limits. No prompt, task text, machine name,
candidate body, model reply or path is emitted. See README for the two stages.
"""
import argparse
from collections import Counter, defaultdict
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path
import re
from struct import iter_unpack

RUN = "rq-c-s42-ollama-t49-r5-bank-5592614a78d6-sel-942ee5619c56"
BANK = "5592614a78d6e9ca0ecd19ab3684cbd455880aba7a0ecafe4689a73a19dab2bf"
SELECTION = "942ee5619c56ae0704fcba9fa2659d4e39c0a00d1844394d90743e9fcaedbe5a"
MODEL = "46e0c10c039e019119339687c3c1757cc81b9da49709a3b3924863ba87ca666e"
LOG = "428eae865b05efff49bd5779b4d36f8dbcb98fa3b09fe17a070eb8bfd3f9b664"
GATES = {"A": ("110109", "01992493cdea774a38fbdbdceec86d22c318c55f455abace119965bc111d1925"),
         "B": ("155941", "9797f01d5ce3561fb7444112a9db6ed20ba8d16d055b2ab30d05c5f8a0bac4d6")}
QUAL = {"A": "43ca917442e716325a4f97847d1e307206147a16ba76565c6273908db671849d",
        "B": "b7a5140a378cf536618375ff6097a3867c03d2b31bf120cdee4795906ca63883"}
FILES = ("trials.jsonl", "candidates.jsonl", "calls.jsonl", "summary.json", "differential.json")
CELLS = ("sv0-ef0", "sv0-ef1", "sv1-ef0", "sv1-ef1")


def require(ok, why):
    if not ok:
        raise ValueError(why)


def digest(b):
    return sha256(b).hexdigest()


def file_hash(file):
    h = sha256()
    with file.open("rb") as src:
        for block in iter(lambda: src.read(1048576), b""):
            h.update(block)
    return h.hexdigest()


def receipt(file, expected):
    # A Git checkout can normalize internal Windows newlines. The writer used a
    # single terminal LF after pretty-printing with CRLF. Accept only that exact
    # hash (or exact as-is bytes). Do not canonicalize fields or white space.
    raw = file.read_bytes()
    lf = raw.replace(b"\r\n", b"\n")
    require(lf.endswith(b"}\n") and b"\r" not in lf, "receipt terminator")
    wire = lf[:-1].replace(b"\n", b"\r\n") + b"\n"
    require(digest(wire) == expected, "receipt hash")
    return json.loads(raw), {"windowsSha256": expected, "gitLfSha256": digest(lf)}


def records(path):
    with path.open("rb") as f:
        for i, line in enumerate(f):
            require(line.endswith(b"\n"), f"{path.name} incomplete record {i}")
            yield json.loads(line)


@lru_cache(maxsize=2048)
def fnv(code):
    # JsFormat.Fnv1a uses UTF-16 code units, not bytes or Unicode code points.
    h = 0x811c9dc5
    for (n,) in iter_unpack("<H", code.encode("utf-16le", errors="surrogatepass")):
        h = (h ^ n) * 0x01000193 & 0xffffffff
    return f"{h:08x}"


def verdict(reply):
    match = re.match(r"^\s*(PASS|FAIL)\b", reply, re.IGNORECASE)
    return (match[1].lower(), True) if match else ("fail", False)


def failed_counts(failed):
    by_code = defaultdict(set)
    for task, code in failed:
        by_code[code].add(task)
    return {"taskCodePairs": len(failed), "uniqueSourceTexts": len(by_code),
            "crossTaskRepeats": sorted(
                ({"tasks": sorted(ids), "codeSha256": digest(code.encode())}
                 for code, ids in by_code.items() if len(ids) > 1),
                key=lambda x: x["codeSha256"])}


def check_log(log, t):
    gate = re.findall(rf"^\[main-run-{t}\] gate PASS ([0-9a-f]{{64}}) at ([^\r\n]+)", log, re.M)
    exits = re.findall(rf"^\[main-run-{t}\] runner exit=(-?\d+) after (\d+) minutes", log, re.M)
    require(len(gate) == 1 and gate[0][0] == GATES[t][1], "start gate")
    require(len(exits) == 1 and exits[0][0] == "0", "successful runner exit required")
    require(log.index(f"[main-run-{t}] gate") < log.index(f"[main-run-{t}] runner exit"), "exit order")
    return {"gatePassReportedAt": gate[0][1], "runnerExit": 0, "minutes": int(exits[0][1])}


def audit_one(root, public, t, tasks, log):
    department = public / "department-20261202"
    folder = root / "main-run" / ("template" + t) / RUN
    terminal = check_log(log, t)
    stamp, gate_hash = GATES[t]
    gate, terminal["gate"] = receipt(
        department / "receipts" / f"W4-main-run-{t}-20261207-{stamp}.json", gate_hash)
    qual, terminal["qualification"] = receipt(
        public / "qualification/reboot-20261207" / ("llama3.1-8b-template" + t) / "receipt.json", QUAL[t])
    require(gate["verdict"] == qual["verdict"] == "PASS" and gate["phase"] == "main-run-" + t and
            gate["port"] == 11500 and qual["gitHash"] == "0d272c1" and
            qual["configuration"]["verifyTemplate"] == t, "qualification or gate mismatch")
    require(qual["configuration"]["trials"] == 30 and "taskIdsSha256" not in qual["configuration"],
            "expected the qualification deviation, not the main schedule")
    terminal["eventCheck"] = {"gateSnapshot": gate["generatedAt"],
        "windowStart": gate["window"]["windowStart"],
        "postBootAtGate": len(gate["window"]["eventsAfterWindow"]),
        "strict24hAtGate": gate["window"]["strict24h"]["count"]}
    readme = (department / "README.md").read_text(encoding="utf-8")
    pins = {}
    for name in FILES:
        match = re.findall(r"^\| \x60" + re.escape(name) +
                           r"\x60 \| \x60([0-9a-f]{64})\x60 \| \x60([0-9a-f]{64})\x60 \|", readme, re.M)
        require(len(match) == 1, "missing or duplicate hash row " + name)
        pins[name] = file_hash(folder / name)
        require(pins[name] == match[0]["AB".index(t)], t + " hash mismatch " + name)
    summary = json.loads((folder / "summary.json").read_bytes())
    cfg, sample = summary["config"], summary["sampling"]
    require([cfg[k] for k in ("trials", "rounds", "tasks", "seed", "numCtx", "maxReplyTokens")] ==
            [49, 5, 12, 42, 4096, 4096] and cfg.get("verifyTemplate", "A") == t, "design")
    require(summary["gitHash"] == "0d272c1" and summary["mode"] == "live" and
            cfg["model"] == sample["model"] == "llama3.1:8b" and sample["modelDigest"] == MODEL and
            sample["ollamaVersion"] == "0.40.16" and sample["temperature"] == 0 and sample["warmUp"] is False
            and sample["abortedReplies"] == 0, "recorded runtime")
    require(cfg["taskIdsSha256"] == summary["taskSelection"]["sha256"] == SELECTION and
            cfg["publicBankManifestSha256"] == BANK, "bank or selection")
    raw = list(records(folder / "trials.jsonl"))
    cands = list(records(folder / "candidates.jsonl"))
    require(len(raw) == len(cands) == summary["nExecutions"] == 11760, "step count")
    calls = iter(records(folder / "calls.jsonl"))
    occurrence, kinds, by_slot, skill, by_code, no_verifier = Counter(), Counter(), {}, {}, {}, []
    counts = {cell: {} for cell in CELLS[2:]}
    retained = {cell: {} for cell in CELLS[2:]}
    limited = Counter()
    for i, (step, cand) in enumerate(zip(raw, cands)):
        cell, trial, rnd, pos = CELLS[i // 2940], i // 60 % 49, i // 12 % 5, i % 12
        task, sid, ok = step["taskId"], step["skillId"], step["execOk"]
        require((cell, trial, rnd) == (step["condition"], step["trial"], step["round"])
                and task in tasks and by_slot.setdefault((trial, pos), task) == task, f"allocation {i}")
        require(cand["step"] == i and cand["skillId"] == sid and ok is cand["execOk"] and type(ok) is bool
                and cand["reused"] is step["reused"] and
                cand["runFingerprint"] == step["runFingerprint"] == summary["fingerprint"] and
                cand["publicBankManifestSha256"] == step["publicBankManifestSha256"] == BANK,
                f"step/candidate binding {i}")
        code = cand["code"]
        require(fnv(code) == step["codeHash"] and by_code.setdefault((task, code), ok) == ok,
                f"candidate identity or inconsistent outcome {i}")
        if cell.startswith("sv0"):
            require(step["selfVerdict"] is None, f"unexpected judgment {i}")
            no_verifier.append((cell, trial, rnd, task, ok, code))
        identity = (task, cell, trial, code, ok, step["selfVerdict"])
        if step["reused"]:
            require(skill.get(sid) == identity, f"skill reuse {i}")
            continue
        require(sid not in skill, f"duplicate created skill {i}")
        skill[sid] = identity
        for stage in (["generation", "verification"] if cell.startswith("sv1") else ["generation"]):
            call = next(calls, None)
            require(call is not None and (call["stage"], call["taskId"], call["step"], call["load"],
                    call["callIndexInLoad"], call["warmUp"]) == (stage, task, i, 1, sum(kinds.values()), False),
                    f"missing or misordered call {i}/{stage}")
            key = digest(call["prompt"].encode())
            occurrence[key] += 1
            kinds[stage] += 1
            require(key == call["promptSha256"] and occurrence[key] == call["occurrenceInLoad"],
                    f"prompt or occurrence {i}")
            if call["doneReason"] == "length":
                require(call["reply"] == "[no answer: the reply reached the token limit]", "unbound stop")
                limited[cell + "/" + stage] += 1
            else:
                require(call["doneReason"] == "stop", "unexpected completion status")
            if stage == "generation":
                require(call["reply"] == cand["generation"], f"generation mismatch {i}")
                continue
            # Backends.cs returns a synthetic FAIL on a token limit before ReadVerdict.
            # No model verdict was parsed here. Do not count the stop as a format error.
            truncated = call["doneReason"] == "length"
            reply = "FAIL [the reply reached the token limit]" if truncated else call["reply"]
            require(reply == (cand.get("selfReply") or cand["selfRationale"]), f"reply mismatch {i}")
            label, conforming = verdict(reply)
            require(label == step["selfVerdict"], f"verdict mismatch {i}")
            # Each task vector holds TP, FP, FN, TN, plus nonconforming FN and TN.
            v = counts[cell].setdefault(task, [0] * 6)
            v[2 * (label == "fail") + int(not ok)] += 1
            if conforming:
                retained[cell][tasks.index(task)] = True
            else:
                v[4 + int(not ok)] += 1
    require(sum(limited.values()) == sample["lengthLimitedReplies"], "stop count")
    require(next(calls, None) is None and kinds["generation"] == summary["nSkills"] == len(skill),
            "residual call or skill count")
    require(Counter(Counter(by_slot.values()).values()) == {8: 69, 9: 4}, "task exposure")
    require(all(len({by_slot[i, j] for j in range(12)}) == 12 for i in range(49)), "within-trial duplicate")
    require(sum(sum(v[4:]) for g in counts.values() for v in g.values()) == sample["nonConformingVerdicts"],
            "nonconforming reply totals")
    require(all(set(g) == set(tasks) for g in counts.values()), "missing task")
    dif = json.loads((folder / "differential.json").read_bytes())
    require(dif == json.loads((department / f"template{t}-differential.json").read_bytes()),
            "public differential content mismatch")
    analysis = json.loads((department / f"template{t}-cell-diagnostics.json").read_bytes())
    pins["p2-models"] = file_hash(root / f"p2-models-template{t}.json")
    require(pins["p2-models"] == analysis["source"]["sha256"], "original analysis hash")
    # This index order also reports the exact schedule used for cluster resampling.
    clusters = {cell: [[tasks.index(task), *vector] for task, vector in groups.items()]
                for cell, groups in counts.items()}
    return {"terminal": terminal, "sha256": pins, "gitHashReported": summary["gitHash"],
            "executions": len(raw), "skills": len(skill), "calls": dict(kinds),
            "limitedReplies": sample["lengthLimitedReplies"], "limitsByCellStage": dict(limited),
            "distinctFailed": failed_counts({k for k, passed in by_code.items() if not passed}),
            "differential": {k: dif[k] for k in ("candidates", "disagreeing", "tasksWithDisagreement")},
            "retainedOrder": {c: list(d) for c, d in retained.items()},
            "clusters": clusters}, no_verifier, by_slot


def audit(root, public):
    task_bytes = (public / "selection/selected-tasks.txt").read_bytes().replace(b"\r\n", b"\n")
    tasks = task_bytes.decode().splitlines()
    require(len(set(tasks)) == len(tasks) == 73 and digest(task_bytes.replace(b"\n", b"\r\n")) == SELECTION,
            "task list")
    raw_log = (root / "main-run-20261207.log").read_bytes()
    require(digest(raw_log) == LOG, "terminal log hash")
    # PowerShell combined native UTF-16 output with the launcher's UTF-8 lines.
    log = raw_log.replace(b"\0", b"").decode("utf-8-sig", errors="replace")
    require(log.index("[main-run-A] runner exit") < log.index("[main-run-B] gate") <
            log.index("[main-run-B] runner exit") < log.index("all requested templates done at"), "terminal sequence")
    runs = {}
    for t in "AB":
        runs[t], baseline, schedule = audit_one(root, public, t, tasks, log)
        if t == "A":
            control, first = baseline, schedule
        else:
            require(control == baseline and len(control) == 5880 and first == schedule, "A/B design control")
    return {"format": "P2A-20261207-recount-v1", "terminalLogSha256": LOG, "taskIdsWindowsSha256": SELECTION,
            "modelDigest": MODEL, "bankManifestSha256": BANK, "matchedNonVerifierSteps": len(control),
            "qualificationLimitation": "Different task frame and sequence. P2-A deviation 7 retained.",
            "binaryLimitation": "The DLL digest is a pre-start observation only.",
            "eventCoverage": "B pre-check covers A. No post-B device-event receipt in this archive.",
            "runs": runs}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("p2a", type=Path)
    opts = parser.parse_args()
    print(json.dumps(audit(opts.archive, opts.p2a), indent=1, allow_nan=False))
