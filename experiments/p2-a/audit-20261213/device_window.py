"""Read-only retrospective System log audit for the two 7 December runs.

Windows collection uses only wevtutil qe. No machine name, message body or
payload is written. Results describe retained events and never confer eligibility.
"""
import argparse
import datetime as dt
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
import xml.etree.ElementTree as ET

from read_archive import GATES, require, receipt

HERE = Path(__file__).resolve().parent
NS = "{http://schemas.microsoft.com/win/2004/08/events/event}"
SECOND = 10_000_000  # Windows FILETIME precision
DAY = 86400*SECOND
MARK = "2026-12-07T10:49:55.9620396+09:00"
END = {"A":"2026-12-07T15:59:24.9999999+09:00", "B":"2026-12-07T18:46:06.8191435+09:00"}
# Request extra records on both sides to prove retained coverage. No event-type
# filter: this also allows us to detect missing or repeated System record IDs.
QUERY = ("*[System[TimeCreated[@SystemTime >= '2026-12-06T03:00:00.000Z' and "
         "@SystemTime <= '2026-12-07T14:00:00.000Z']]]")
KINDS = {("nvlddmkm",153):"nvlddmkm153", ("microsoft-windows-whea-logger",17):"whea17"}
CLEAR = ("microsoft-windows-eventlog",104)
BOOT = ("microsoft-windows-kernel-general",12)


def ticks(value):
    match = re.fullmatch(r"(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)(?:\.(\d{1,7}))?(Z|[+-]\d\d:\d\d)",value)
    require(match is not None, "missing timezone or invalid System timestamp")
    stamp, fraction, zone = match.groups()
    instant = dt.datetime.fromisoformat(stamp + ("+00:00" if zone == "Z" else zone))
    return int(instant.timestamp())*SECOND+int((fraction or "").ljust(7,"0"))


def gates(public):
    output = {}
    for name,(suffix,pin) in GATES.items():
        path = public/"department-20261202"/"receipts"/f"W4-main-run-{name}-20261207-{suffix}.json"
        row,_ = receipt(path,pin)
        require(row["window"]["windowStart"]==MARK and row["window"]["strict24h"]["count"]==1
                and row["window"]["eventsAfterWindow"]==[] and row["host"],"unexpected original receipt")
        output[name] = (row["host"].casefold(), ticks(row["generatedAt"]))
    require(output["A"][0] == output["B"][0], "original machines disagree")
    return output["A"][0],{k:v[1] for k,v in output.items()}


def decode(raw):
    """Return only the System header fields necessary for the audit."""
    if raw.startswith((b"\xff\xfe",b"\xfe\xff")):
        text = raw.decode("utf-16")
    elif raw[:4] == b"<\x00E\x00" or raw[:4] == b"<\x00?\x00":
        text = raw.decode("utf-16-le")
    else:
        text = raw.decode("utf-8-sig")
    require("<!doctype" not in text.lower() and "<!entity" not in text.lower(), "unexpected XML declarations")
    root = ET.fromstring(text.strip())
    require(root.tag=="Events" and len(root)>0, "missing System event stream")
    for event in root:
        require(event.tag==NS+"Event", "bad event namespace")
        sys = event.find(NS+"System")
        require(sys is not None and sys.findtext(NS+"Channel")=="System", "unexpected log channel")
        name = sys.findtext(NS+"Computer","").strip().casefold().split(".")[0]
        provider = sys.find(NS+"Provider")
        created = sys.find(NS+"TimeCreated")
        require(name and provider is not None and created is not None, "missing System header")
        yield (int(sys.findtext(NS+"EventRecordID")), ticks(created.attrib["SystemTime"]), name,
               (provider.attrib["Name"].casefold(), int(sys.findtext(NS+"EventID"))))


def summarize(raw, host, gate_times):
    marker = ticks(MARK)
    a_end,b_end = ticks(END["A"]), ticks(END["B"])
    events = list(decode(raw))
    require(all(e[2]==host.casefold() for e in events), "wrong or mixed computer")
    require(events[0][1] < a_end - DAY - SECOND and events[-1][1] > b_end,
            "retained log does not bracket both 24-hour windows and completion")
    require(events[0][0]>0 and all(b[0]==a[0]+1 for a,b in zip(events,events[1:])),
            "missing, duplicated or unordered System record")
    require(all(not (a_end-DAY-SECOND<=t<=b_end and k==CLEAR) for _,t,_,k in events),
            "log clearance in coverage interval requires review")
    require(all(not (marker<t<=b_end and k==BOOT) for _,t,_,k in events),
            "boot changed after the disclosed boundary")
    relevant = [(t,KINDS[k]) for _,t,_,k in events if k in KINDS]
    require([kind for t,kind in relevant if t==marker]==["whea17"], "boot marker missing or duplicated")
    require(not any(a_end-SECOND<t<=a_end or a_end-DAY-SECOND<t<=a_end-DAY for t,_ in relevant),
            "an event lies in an unresolved endpoint second for A")
    def evaluate(stop):
        def counts(start,inclusive):
            x = [k for t,k in relevant if (t>=start if inclusive else t>start) and t<=stop]
            return {"count":len(x),**{v:x.count(v) for v in KINDS.values()}}
        return {"afterBootMarker":counts(marker,False),"strict24h":counts(stop-DAY,True)}
    for t in gate_times.values():
        check = evaluate(t)
        require(check["afterBootMarker"]["count"]==0 and check["strict24h"]["whea17"]==1
                and check["strict24h"]["count"]==1,"event stream contradicts archived gate")
    return {"schema":"device-window-recount-1", "status":"RETROSPECTIVE_REVIEW_REQUIRED",
            "eventStreamSha256":sha256(raw).hexdigest(), "systemRecords":len(events),
            "archivedGateSha256":{k:p for k,(_,p) in GATES.items()},
            "windowStartExcluded":MARK,"endInclusiveKST":END,
            "endpointNotes":"A uses the entire reported last second, B uses the launcher completion timestamp. "
                            "Neither retroactively establishes an uninterrupted hardware qualification.",
            "runs":{k:evaluate(ticks(v)) for k,v in END.items()}}


def collect(evtx=None):
    require(os.name=="nt","Windows wevtutil is needed for a real System query")
    exe = Path(os.environ["SystemRoot"])/"System32"/"wevtutil.exe"
    target = ["System"] if evtx is None else [str(evtx.resolve(strict=True)), "/lf:true"]
    proc = subprocess.run([str(exe),"qe",*target,"/q:"+QUERY,"/rd:false","/f:xml","/e:Events","/uni:true"],
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=240, check=False)
    require(proc.returncode==0 and not proc.stderr.strip() and proc.stdout, "System query failed or incomplete")
    return proc.stdout


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--p2a",type=Path,default=HERE.parent)
    group=cli.add_mutually_exclusive_group(required=True)
    group.add_argument("--system",action="store_true",help="query the original Windows machine")
    group.add_argument("--evtx",type=Path,help="query an authorized System.evtx using local Windows tools")
    cli.add_argument("--out",type=Path,required=True,help="a new, local, private JSON file")
    args=cli.parse_args()
    require(not args.out.exists() and args.out.parent.is_dir(), "choose a new result file in a private directory")
    host,when=gates(args.p2a)
    result=summarize(collect(args.evtx),host,when)
    with args.out.open("x",encoding="utf-8") as f:
        json.dump(result,f,indent=2)
        f.write("\n")
    print(result["status"])


if __name__=="__main__":
    try:
        main()
    except (ValueError,TypeError,OSError,KeyError,ET.ParseError,subprocess.TimeoutExpired) as exc:
        # Do not emit System payloads, user directories or host names on failure.
        raise SystemExit("UNVERIFIED: retained System evidence or query incomplete. No zero inferred. "
                         "Check channel, identity, original event, coverage, record continuity and permissions. "
                         "Error category "+type(exc).__name__) from None
