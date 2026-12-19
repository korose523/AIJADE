#!/usr/bin/env python3
"""Summarize the author's 18 December 2026 P2-A case-reading rulings (method: task-intent questions, see
docs/追加实验注册稿/P2-A_用例核读_按题意问题裁定_方法变更记录_20261218.md) for the thesis facts table.
Reads only the frozen bank, the question files, the author's hash-chained answers and one export; executes no
task, candidate or reference program and calls no model. Every count is recomputed and checked against the export.

usage: summarize.py <p2a.json> <questions_dir> <answers.jsonl> <export_dir> <out.json>"""
import hashlib, json, sys
from pathlib import Path
DATA, QDIR, ANS, EXP, OUT = map(Path, sys.argv[1:6])
sha = lambda b: hashlib.sha256(b).hexdigest()
raw = DATA.read_bytes(); groups = {g['task']: g for g in json.loads(raw)['groups']}
rows = [json.loads(l) for l in ANS.read_text(encoding='utf-8').splitlines() if l.strip()]
head = '0' * 64
def need(ok, msg):
    if not ok: sys.exit('summarize: ' + msg)
for r in rows:
    body = {k: v for k, v in r.items() if k != 'hash'}
    need(r['prev'] == head and sha(json.dumps(body, ensure_ascii=False, sort_keys=True).encode()) == r['hash'], 'hash chain broken')
    head = r['hash']
need(len(groups) == 73 and {json.loads(f.read_bytes())['task'] for f in QDIR.glob('*.json')} == set(groups), 'question files do not match the 73 tasks')
last = {}
for r in rows: last[(r['task'], r['target'])] = r
qs, deleted, rulings, agree, pendRec, pendRes, changed = {}, {}, 0, 0, 0, 0, 0
recs = {'keep': 0, 'delete': 0, 'pending': 0}; author = {'keep': 0, 'delete': 0}; samplesAvail = 0
for f in sorted(QDIR.glob('*.json')):
    b = f.read_bytes(); q = json.loads(b); t = q['task']; n = len(groups[t]['items'])
    targets = [(x['id'], x['recommend'], x['caseIndices']) for x in q['questions']] + [('rest', q['rest']['recommend'], q['rest']['caseIndices'])]
    samplesAvail += sum(min(3, len(x['caseIndices'])) for x in q['questions']) + min(5, len(q['rest']['caseIndices']))
    for tid, rec, idx in targets:
        e = last.get((t, tid)); need(e is not None, f'{t} {tid} unruled')
        need(e['questionFileSha256'] == sha(b) and e['dataSha256'] == sha(raw), f'{t} {tid} ruled on another file')
        need(e['choice'] in ('keep', 'delete'), f'{t} {tid} not keep/delete')
        rulings += 1; author[e['choice']] += 1
        if tid != 'rest': recs[rec] += 1
        if rec == 'pending': pendRec += 1; pendRes += 1
        elif e['choice'] == rec: agree += 1
        else: changed += 1
        if e['choice'] == 'delete':
            for i in idx: deleted.setdefault(t, set()).add(i)
    qs[t] = q
samples = {k: v for k, v in last.items() if k[1].startswith('sample:')}
ix = json.loads((EXP / 'case-index.json').read_text(encoding='utf-8'))
base = lambda t, i: groups[t]['items'][i]['source'].startswith('base')
tot = sum(len(g['items']) for g in groups.values()); dele = sum(len(v) for v in deleted.values())
for t, g in groups.items():
    need(sorted(deleted.get(t, ())) == ix[t]['deleted'], f'{t} differs from export')
kept = {t: len(g['items']) - len(deleted.get(t, ())) for t, g in groups.items()}
keptBase = {t: sum(1 for i in range(len(g['items'])) if base(t, i) and i not in deleted.get(t, ())) for t, g in groups.items()}
rec = json.loads((EXP / 'index-receipt.json').read_text(encoding='utf-8'))
need(rec['kept'] == tot - dele and rec['deleted'] == dele and rec['answersSha256'] == sha(ANS.read_bytes()), 'export receipt totals or answers hash differ')
need(rec['dataSha256'] == sha(raw), 'export made from another bank')
need(rec['questionFiles'] == {f.name: sha(f.read_bytes()) for f in sorted(QDIR.glob('*.json'))}, 'question files changed since export')
for name, h in rec['files'].items(): need(sha((EXP / name).read_bytes()) == h, name + ' hash differs')
out = dict(schema='aijade.p2a.case-reading-summary.v1', method='task-intent questions ruled by the first author',
  tasks=len(groups), cases=tot, baseCases=sum(1 for t, g in groups.items() for i in range(len(g['items'])) if base(t, i)),
  questions=sum(len(q['questions']) for q in qs.values()), recommendations=recs, rulings=rulings,
  rulingsAsRecommended=agree, rulingsAgainstRecommendation=changed, pendingRecommendationsRuledByAuthor=pendRes,
  authorRulings=author, deleted=dele, kept=tot - dele,
  deletedBase=sum(1 for t, s in deleted.items() for i in s if base(t, i)), keptBase=sum(keptBase.values()),
  tasksWithDeletions=sum(1 for s in deleted.values() if s), tasksKeepingOneCase=sorted(t for t, k in kept.items() if k == 1),
  tasksKeepingNoBaseCase=sorted(t for t, k in keptBase.items() if k == 0), minKept=min(kept.values()),
  spotChecksAvailable=samplesAvail, spotChecksRecorded=len(samples),
  spotChecksWrong=sum(1 for e in samples.values() if e['choice'] == 'sampleWrong'),
  firstRuling=rows[0]['time'], lastRuling=rows[-1]['time'], answerEntries=len(rows),
  inputs=dict(dataSha256=sha(raw), answersSha256=sha(ANS.read_bytes()), exportDir=EXP.name,
              exportFiles=rec['files'], questionFiles=rec['questionFiles']),
  executed=dict(programs=0, modelCalls=0))
OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
print(json.dumps({k: v for k, v in out.items() if k != 'inputs'}, ensure_ascii=False, indent=1)); print('sha256', sha(OUT.read_bytes()))
