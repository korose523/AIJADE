#!/usr/bin/env python3
"""Link P1-B mutations to source spans and check file sensitivity without compiling or running the mutants.

Use Python 3.9+ and a Git clone with history, or --kit pointing to the detached review kit.
"""
from collections import Counter, defaultdict
from pathlib import Path
import argparse
import hashlib
import json
import re
import subprocess


HERE = Path(__file__).resolve().parent
RUN = '5cfcb1224a42d3330a76b94e3c9a3c7c5afde455'
# All nine file bytes agree across RUN and the plan. Only PLAN is an ancestor of ARCHIVE.
PLAN = '992282542975dc6caa251432f6b77a4c0e1a521e'
ARCHIVE = '31d6b8680f2e0fe7673f1e6deb44961d59c96115'
DATA_PIN = '08e9eb77baa47415c76c480891c62003d29d65d63607f18998626b13c5137851'
LEDGER_PIN = '2dd5e9b7140abbac6d3453141977ed9a256aeee8ea8ea56a4a6cfb9df55b2d7c'
READING_PIN = '99e6de5c4df4ed19065c9d75cc13d31fdda9fbae1d859950b45b82a936148135'
LEDGER = 'experiments/p1/independent-fault-set.json'
READING = 'experiments/p1/survivor-reading.json'


def check(condition, detail):
    if not condition:
        raise ValueError(detail)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def pinned(data, expected):
    check(digest(data) == expected, 'archive SHA-256 mismatch')
    return data


def git(repo, request):
    """Use fixed object IDs and repository paths, never working-tree content or checkout filters."""
    command = ['git', '--no-replace-objects', '-C', str(repo), 'cat-file', '--batch']
    data = subprocess.check_output(command, input=''.join(z + '\n' for z in request).encode('ascii'))
    result = {}
    for obj in request:
        line, data = data.split(b'\n', 1)
        check(not line.endswith(b' missing'), 'history unavailable for ' + obj + ' (a full clone is required)')
        oid, kind, size = line.split()
        n = int(size)
        blob, data = data[:n], data[n:]
        check(kind == b'blob' and data.startswith(b'\n') and len(blob) == n, 'incomplete object')
        check(hashlib.sha1(b'blob ' + size + b'\0' + blob).hexdigest().encode() == oid, 'Git object mismatch')
        result[obj] = blob
        data = data[1:]
    check(not data, 'unexpected extra object')
    return result


def load(repo=None, kit=None, run_tree=False):
    meta = json.loads(pinned((HERE / 'mutation-spans.json').read_bytes(), DATA_PIN))
    paths = sorted(meta['sourceSha256'])
    check(len(paths) == 9 and all(re.fullmatch(r'src/Aijade\.[A-Za-z]+/[A-Za-z0-9]+/[A-Za-z0-9]+\.cs', p)
                                  for p in paths), 'unexpected source population')
    source = RUN if run_tree else PLAN
    req = [source + ':' + p for p in paths] + [ARCHIVE + ':' + p for p in (LEDGER, READING)]
    if kit is not None:
        base = Path(kit).resolve()
        objects = {}
        for key in req:
            commit, path = key.split(':')
            file = (base / 'inputs' / commit / path).resolve()
            check(base in file.parents, 'kit path')
            objects[key] = file.read_bytes()
    else:
        objects = git(repo if repo is not None else HERE, req)
    ledger = json.loads(pinned(objects[ARCHIVE + ':' + LEDGER], LEDGER_PIN))
    reading = json.loads(pinned(objects[ARCHIVE + ':' + READING], READING_PIN))
    return (meta, {p: objects[source + ':' + p] for p in paths}, ledger, reading)


def score(count):
    k, s, n = (count[key] for key in ['Killed', 'Survived', 'NoCoverage'])
    total = k + s + n
    executed = k + s
    return {'killed': k, 'survived': s, 'uncovered': n, 'scored': total, 'executed': executed,
            'unscored': sum(count.values()) - total,
            'amongScored': round(k / total, 6) if total else None,
            'amongExecuted': round(k / executed, 6) if executed else None}


def coordinate(lines, offsets, row, column):
    # UTF-16 and Unicode code point offsets coincide on all nine pinned files.
    check(type(row) is int and 1 <= row <= len(lines), 'row')
    check(type(column) is int and 1 <= column <= len(lines[row - 1]) + 1, 'column')
    return offsets[row - 1] + column - 1


def recount(meta, files, ledger, reading):
    check(meta['schema'] == 1 and meta['runCommit'] == ledger['runCommit'] == RUN, 'wrong run')
    check(meta['identicalSourcesAt'] == PLAN and meta['archive'] == ARCHIVE, 'plan and archive')
    check(meta['columns'] == ['key', 'startColumn', 'endLine', 'endColumn', 'replacement', 'changedTextSha256'],
          'unknown span schema')
    check(ledger['mutantColumns'] == ['key','file','line','mutator','static','tool','hand','onP1aLine'],
          'unknown ledger schema')
    records = {x[0]: x for x in ledger['mutants']}
    check(len(records) == len(ledger['mutants']) == len(meta['rows']) == 1944, 'row count')
    check(set(files) == set(meta['sourceSha256']) and len(files) == 9, 'source file set')
    by_file = {}
    for path, blob in sorted(files.items()):
        text = pinned(blob, meta['sourceSha256'][path]).decode('utf-8-sig')
        check('\r' not in text and all(ord(c) < 0x10000 for c in text), 'unexpected coordinate convention')
        lines = text.split('\n')
        offsets = [0]
        for line in lines:
            offsets.append(offsets[-1] + 1 + len(line))
        name = Path(path).name
        check(name not in by_file, 'source basename collision')
        by_file[name] = (text, lines, offsets)
    used, survivors, exact_sites, changed = set(), set(), set(), set()
    collisions = defaultdict(set)
    groups = defaultdict(lambda: defaultdict(Counter))
    reruns = Counter()
    for key, startcol, endline, endcol, repl, expected in meta['rows']:
        check(key in records and key not in used, 'unknown or duplicate key')
        used.add(key)
        _, name, line, operator, static, tool, rerun, _ = records[key]
        matrix = key.split('-', 1)[0]
        check(isinstance(repl, str) and matrix in ('drift', 'gate'), 'row format')
        original, lines, offsets = by_file[name]
        start = coordinate(lines, offsets, line, startcol)
        end = coordinate(lines, offsets, endline, endcol)
        check(start < end and original[start:end] != repl, 'invalid or unchanged mutation')
        modified = original[:start] + repl + original[end:]
        check(digest(modified.encode('utf-8')) == expected, 'changed-source digest ' + key)
        exact_sites.add((name, start, end, repl))
        changed.add((name, expected))
        collisions[(key.partition(':')[0], name, line, operator)].add(key)
        check((rerun is not None) == (static is True and tool == 'Survived'), 'rerun scope')
        if rerun is not None:
            check(rerun in ('Killed', 'Survived'), 'rerun code')
            reruns[rerun] += 1
        verdict = rerun or tool
        check(verdict in {'Killed','Survived','NoCoverage','Ignored','CompileError','Timeout'}, 'status')
        if verdict == 'Survived':
            survivors.add(key)
        groups[matrix][name][verdict] += 1
    check(used == set(records) and set(by_file) == {n for vals in groups.values() for n in vals}, 'coverage')
    check(len(survivors) == 357 and reruns == {'Killed':124,'Survived':51}, 'outcome counts')
    pending, seen = set(), set()
    for r in reading['rows']:
        key = r['key']
        check(key not in seen and key in survivors, 'unlinked survivor')
        check(records[key][1:4] == [r['file'],r['line'],r['mutator']]
              and r['matrix'] == key.split('-',1)[0], 'survivor fields')
        seen.add(key)
        if r['category'] == 'equivalent':
            pending.add(key)
    check(seen == survivors and len(pending) == 28, 'survivor coverage')
    shared = [site for site in collisions.values() if len(site) > 1 and pending & site]
    results = {}
    for matrix, pieces in sorted(groups.items()):
        total = sum(pieces.values(), Counter())
        results[matrix] = {'pooled': score(total),
                           'components': {k: score(c) for k,c in sorted(pieces.items())},
                           'omissions': {k: score(total-c) for k,c in sorted(pieces.items())}}
    return {'scope':'Retrospective source and file-composition checks. No execution or equivalence decision.',
            'rows':len(used), 'uniqueChanges':len(exact_sites), 'distinctChangedFiles':len(changed),
            'originalFiles':len(by_file), 'reruns':dict(reruns),'survivors':len(survivors),
            'provisionalSubset':len(pending),'sharedFileLineOperatorGroupsInSubset':len(shared),
            'subsetItemsSharingAGroup':sum(len(v & pending) for v in shared), 'matrices':results}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    options=parser.add_mutually_exclusive_group()
    options.add_argument('--repo', type=Path, help='AIJADE clone with full history')
    options.add_argument('--kit', type=Path, help='root of an extracted offline audit kit')
    parser.add_argument('--run-tree', action='store_true', help='check directly against p1-b-run (requires its objects in the clone)')
    args=parser.parse_args()
    if args.kit is not None and args.run_tree:
        parser.error('Use --run-tree with a clone including p1-b-run. The kit contains the byte-identical plan sources.')
    result=recount(*load(args.repo, args.kit, args.run_tree))
    check(json.loads((HERE/'mutation-composition.json').read_bytes())==result,'saved report differs')
    print(json.dumps(result, sort_keys=True, ensure_ascii=False, indent=2, allow_nan=False))


if __name__=='__main__':
    main()
