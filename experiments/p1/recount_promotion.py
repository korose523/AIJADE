#!/usr/bin/env python3
"""Recompute a bounded P1 result table from public records. No database, model or renderer."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re

from audit_alternative_designs import audit, read_archive, INPUT_FILE, CODE_FILE, KEYS, require

ROOT = Path(__file__).resolve().parent
PINS = {
    "alternative-designs.json": "dbd75fee2d4ddc33721d0a7d64edc9ffbb48fa48cc61ba3da02d6f6250e4f8bb",
    "alternative-designs-code-faults.json": "f8e905b1420fc65c8180ebb328c175a426076e086d93e1e2928aad3162edc78b",
    "gate-mutation/mutation-report.json": "f4ed57e8272247069b30460e77f34b64d02a96070a9b5bc598178eb24f5de57c",
    "mutation/mutation-report.json": "0237b4884416f40e10a0d7bbb3744938f827ce1aa15127dfc15e1ed9ee15ab7e",
    "survivor-reading.json": "99e6de5c4df4ed19065c9d75cc13d31fdda9fbae1d859950b45b82a936148135",
    "external-renderer.json": "3becacfe7ebda37b09406413278bde175749fe865943728d17cb36406c062146",
    "independent-fault-set.json": "2dd5e9b7140abbac6d3453141977ed9a256aeee8ea8ea56a4a6cfb9df55b2d7c",
    "e2e-main.txt": "3ca3e0870cfc1de8a26fdb2df93bba263b1cc03fb749eda096e6c5dbfb075b96",
    "alternative-designs-paired-readback.json": "8528f65545daeddb72de28b6ee2609e69c67b5a595cc60f9027cbccc8f790bdd",
    "audit_alternative_designs.py": "a2725807b38aad19e7e1239cb0dceceffff10b46264708b720380ca21afbdbe2",
    "code_fault_summary.py": "a3d650502491b0a6b7e16d6c27853d82eae8ef1e4c1edf79b306bdf5bcca8123",
    "test_audit_alternative_designs.py": "c4f19df50c072199a1ddf7a1ea522685c31822dfb0b3bfe2be48cbaeb198ea4d"
}


def sources(directory):
    out = {}
    for name, expected in PINS.items():
        body = (directory/name).read_bytes().replace(b'\r\n', b'\n')
        require(sha256(body).hexdigest() == expected, f"source digest mismatch: {name}")
        if name.endswith('.py'):
            continue
        if name in (INPUT_FILE, CODE_FILE):
            out[name] = read_archive(name, body)
        else:
            out[name] = json.loads(body) if name.endswith('.json') else body.decode()
    return out


def paired(inputs, code, archived):
    require(audit(inputs, code) == archived, "source rows and paired P1-A audit disagree")
    hits = {}
    valid = {}
    categories = {}
    for arm in KEYS:
        rows = [r for r in inputs['rows'] if r['configuration'] == arm]
        inputs1 = [r for r in rows if r['set'] == '1']
        controls = [r for r in rows if r['set'] == 'valid']
        hits[arm] = {r['id'] for r in inputs1 if r['detected']}
        valid[arm] = [sum(r['detected'] for r in controls), len(controls)]
        categories[arm] = {r['id']:r['class'] for r in inputs1}
    one, liberal, contracts, lineage = KEYS
    require(all(c == categories[one] for c in categories.values()), "case classes differ between arms")
    groups = categories[one]
    require(len(set(groups.values())) == 8 and set(Counter(groups.values()).values()) == {3},
            "expected three inputs per fault class")
    detected = {arm: len(v) for arm,v in hits.items()}
    deltas = {arm: sum(r['eventsWritten'] for r in inputs['rows']
                       if r['set']=='1' and r['configuration']==arm and r['detected']) for arm in KEYS}
    faults = [r for r in code['rows'] if r['set']=='2']
    require({r['id'] for r in faults} == {'C1','C2','C3','C4','C5'}, "meaning faults missing")
    by_arm = {arm:[r['id'] for r in faults if r['cells'][arm]['detected']] for arm in KEYS}
    missed = set(groups)-set.union(*hits.values())
    return dict(inputFaults=len(groups), detections=detected,
                classes={k:{arm:sum(groups[item]==k for item in ids) for arm,ids in hits.items()}
                         for k in sorted(set(groups.values()))},
                strictAndAudit=sorted(hits[one]&hits[lineage]), strictOnly=sorted(hits[one]-hits[lineage]),
                auditOnly=sorted(hits[lineage]-hits[one]), strictOrAudit=len(hits[one]|hits[lineage]),
                missedByAll=sorted(missed), acceptedByDesignAmongMisses=sorted(missed & {'d1','o2'}),
                detectedEventRowDeltas=deltas, validInputFlagsAndTotals=valid,
                meaningFaultsCaught=by_arm, meaningFaultsTotal=len(faults),
                consumerTestsAfterFaultSelection=True)


def hand(data, unreachable=()):
    rows = data['mutants']
    require(len(rows)==len({row['id'] for row in rows})==20, "manual mutant identity")
    require(type(data['baseline']['failures']) is int and data['baseline']['failures']==0, "baseline did not pass")
    caught, survivors, skipped = set(), set(), set()
    for row in rows:
        status = row['observedVerdict']
        require(status in ('caught','survived','notImplemented') and
                row['implementable'] is (status!='notImplemented'), "manual status")
        {'caught':caught,'survived':survivors,'notImplemented':skipped}[status].add(row['id'])
    require(set(unreachable) <= survivors, "unreachable exclusion was not a survivor")
    n = len(caught)+len(survivors)
    return dict(assertions=data['baseline']['assertions'], caught=len(caught), implemented=n,
                excludedUnimplemented=sorted(skipped), excludedAsUnreachable=sorted(unreachable),
                afterExclusion=n-len(unreachable), missedAfterExclusion=sorted(survivors-set(unreachable)))


def tool_scores(tool, reading):
    require(tool['mutantColumns']==['key','file','line','mutator','static','tool','hand','onP1aLine'],
            "tool column mismatch")
    seen, alive = set(), {}
    raw = {arm: Counter() for arm in ('drift','gate')}
    final = {arm: Counter() for arm in raw}
    followup = Counter()
    for key, file, line, operator, static, status, check, added in tool['mutants']:
        arm = key.split('-')[0]
        require(key not in seen and arm in raw, "duplicate or unknown tool key")
        seen.add(key)
        require(type(static) is bool and type(added) is bool and
                status in {'Killed','Survived','NoCoverage','CompileError','Ignored'}, "tool outcome")
        require(check is None or (check in ('Killed','Survived') and static and status=='Survived'),
                "invalid individual re-execution")
        if check is not None:
            followup[arm] += 1
        raw[arm][status] += 1
        final[arm][check or status] += 1
        if (check or status)=='Survived':
            alive[key] = (arm,file,line,operator)
    require(len(seen)==1944, "incomplete tool file")
    labels = {a:Counter() for a in final}
    for r in reading['rows']:
        meta = (r['matrix'],r['file'],r['line'],r['mutator'])
        require(alive.pop(r['key'],None)==meta, "category does not belong to this surviving mutant")
        require(r['category'] in {'decision','diagnostic','equivalent'}, "unknown category")
        labels[r['matrix']][r['category']] += 1
    require(not alive, "missing survivor reading")
    results = {}
    for arm in final:
        tally = final[arm]
        n = sum(tally[k] for k in ('Killed','Survived','NoCoverage'))
        executed = n-tally['NoCoverage']
        eq = labels[arm]['equivalent']
        require(n>0 and executed>0 and n>eq, "undefined denominator")
        results[arm] = dict(total=sum(tally.values()), ignored=tally['Ignored'], compileError=tally['CompileError'],
            notCovered=tally['NoCoverage'], rawKilled=raw[arm]['Killed'], individuallyReexecuted=followup[arm],
            killed=tally['Killed'], survived=tally['Survived'], scoreDenominator=n,
            executedOnlyDenominator=executed, score=round(tally['Killed']/n,6),
            executedOnlyScore=round(tally['Killed']/executed,6), aiAssistedSurvivorLabels=dict(labels[arm]),
            sensitivityExcludingLabeledEquivalent=round(tally['Killed']/(n-eq),6))
    return results


def rendering(data):
    rounds=data['rounds']
    require([r['round'] for r in rounds]==['r1','r2','r3'], "renderer round identity")
    out=[]
    for r in rounds:
        runs = r['sessions']
        prefix = 'p1c-' + r['round']
        require([s['session'] for s in runs] == [prefix + name for name in ('','-killed','-v1','-restart','-restart')],
                "session order or restart missing")
        for s in runs:
            require(all(type(s[k]) is int and s[k]>=0 for k in ('registered','receipts','unknown')),
                    "invalid session counters")
            require(s['registered']==11 and s['registered']==s['receipts']+s['unknown'], "session coverage")
        h = r['group1']
        require(h['assertions']==h['recorded']==26 and h['same']+len(h['different'])==26, "group 1")
        two, three = r['group2'], r['group3']
        for group,n in ((two,6),(three,17)):
            require(len(group)==len({s['case'] for s in group})==n, "incomplete case group")
        for group_name, group in (('group2',two), ('group3',three)):
            require({s['case'] for s in group}=={s['case'] for s in rounds[0][group_name]},
                    "case identities differ across rounds")
        require({'I1 imported twice','I2 stopped part-way'} <= {s['case'] for s in three}, "recovery cases missing")
        for s in two:
            require(s['sameAsRecorded'] is (s['recorded']==s['got']), "group 2 disposition")
        for s in three:
            same=s['receiptsExpected']==s['receiptsWritten']
            if s['case']=='I1 imported twice':
                same = same and s['eventsAfterFirst']==s['eventsAfterSecond']==2*s['receiptsWritten']
            elif s['case']=='I2 stopped part-way':
                same = same and 0<s['eventsWhenStopped']<s['eventsAfterRerun']==2*s['receiptsWritten']
            else:
                same = (same and s['unknownExpected']==s['unknown'] and
                        s['unknown']+s['receiptsWritten']==11 and
                        set(s['expectedReasons'])<=set(s['reportedReasons']))
            require(s['sameAsExpected'] is same, "group 3 disposition")
        out.append(dict(round=r['round'], sessionRecords=len(runs),
                    distinctSessionIds=len({s['session'] for s in runs}), registered=sum(s['registered'] for s in runs),
                    receipts=sum(s['receipts'] for s in runs), unknown=sum(s['unknown'] for s in runs),
                    recordedChecks=[h['same'],h['assertions']],
                    replayAgreements=[sum(s['sameAsRecorded'] for s in two),len(two)],
                    adverseAgreements=[sum(s['sameAsExpected'] for s in three),len(three)]))
    return out


def recount(data):
    e2e=data['e2e-main.txt']
    labels=re.findall(r'^PASS\s+(\w+)',e2e,re.M)
    require(len(labels)==len(set(labels))==18 and '18/18 passed' in e2e and not re.search('^FAIL',e2e,re.M),
            "end-to-end transcript mismatch")
    return dict(source='31d6b8680f2e0fe7673f1e6deb44961d59c96115', endToEnd=labels,
        paired=paired(data[INPUT_FILE],data[CODE_FILE],data['alternative-designs-paired-readback.json']),
        contract=hand(data['mutation/mutation-report.json']),
        gate=hand(data['gate-mutation/mutation-report.json'],{'G1','G2','G3','G4','G6'}),
        mutationTool=tool_scores(data['independent-fault-set.json'],data['survivor-reading.json']),
        renderer=rendering(data['external-renderer.json']),
        scope=['Constructed promotion jobs. Input faults and later consumer tests share an author.',
               'Reachability exclusions are the original interpretation. No new semantic validation.',
               'The three renderer rounds reuse cases. They are not independent samples of renderers.',
               'The survivor labels remain AI-assisted. This readback establishes counts only.'])


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true',help='compare with the published table')
    opt=parser.parse_args()
    encoded=(json.dumps(recount(sources(ROOT)),indent=2,sort_keys=True,allow_nan=False)+'\n').encode()
    if opt.check:
        require((ROOT/'promotion-readback.json').read_bytes().replace(b'\r\n',b'\n')==encoded,
                "derived promotion summary changed")
        print("PASS", sha256(encoded).hexdigest())
    else:
        print(encoded.decode(),end='')
