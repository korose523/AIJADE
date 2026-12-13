"""Post hoc support check. Equal task weights are a distinct descriptive estimand.
Do not use its restricted task set to replace the registered pooled rates.
"""
import argparse
from collections import Counter, defaultdict
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path

from read_archive import require, RUN
from report import same, load_counts

HERE=Path(__file__).resolve().parent
ARCHIVE='rq-c-s42-ollama-t30-r5'
LEGACY={'7B':'redo/'+ARCHIVE, '8B':'family-gpu/'+ARCHIVE,
        '7B-control-A':'template-gpu/A/'+ARCHIVE, '7B-control-B':'template-gpu/B/'+ARCHIVE}


def difference(counts):
    tp,fp,fn,tn=counts
    if not (tp+fn and fp+tn):
        return None
    return Fraction(tp,tp+fn)-Fraction(fp,fp+tn)


def number(x):
    return float(x) if x is not None else None


def describe(rows):
    """One row per task, TP FP FN TN. Ties are exact rational equalities."""
    totals=list(map(sum,zip(*rows)))
    both=[r for r in rows if difference(r) is not None]
    diffs=[difference(row) for row in both]
    signs=Counter((d>0)-(d<0) for d in diffs)
    jack=[difference([a-b for a,b in zip(totals,r)]) for r in rows]
    loo=[s for s in jack if s is not None]
    require(len(rows) and len(rows)==sum(sum(r)>0 for r in rows), "empty task")
    require(len(rows)==len(both)+sum(r[1]+r[3]==0 or r[0]+r[2]==0 for r in rows),"task partition")
    return {
        'neverPassAmongBoth':sum(a+b==0 for a,b,c,d in both),
        'alwaysPassAmongBoth':sum(c+d==0 for a,b,c,d in both),
        'tasks':len(rows),'skills':sum(totals),'tpFpFnTn':totals,
        'usableOnlyTasks':sum(r[1]+r[3]==0 for r in rows),
        'unusableOnlyTasks':sum(r[0]+r[2]==0 for r in rows),
        'bothTasks':len(both),'bothSkills':sum(map(sum,both)),
        'higher':signs[1],'tied':signs[0],'lower':signs[-1],
        'pooled':number(difference(totals)),
        'leaveOneTaskOutRange':[float(min(loo)),float(max(loo))] if loo else None,
        'pooledAmongBoth':number(difference(list(map(sum,zip(*both))))) if both else None,
        'equalWeightAmongBoth':float(sum(diffs)/len(diffs)) if diffs else None,
    }


def extract(folder,n,ntasks):
    body=(folder/'trials.jsonl').read_bytes().replace(b'\r\n',b'\n')
    steps=list(map(json.loads,body.splitlines()))
    require(len(steps)==n, 'missing steps')
    grouped=defaultdict(list)
    for row in steps:
        grouped[row['skillId']].append(row)
    # Independent from read_archive.py: group the entire recorded trajectory before
    # joining the first judgment to the last observed execution of that skill.
    bycell=defaultdict(lambda: defaultdict(Counter))
    changes=0
    for trace in grouped.values():
        f,last=trace[0],trace[-1]
        key=f['taskId']
        cell=f['condition']
        require(not f['reused'] and all(i['reused'] and i['taskId']==key and
                i['condition']==cell for i in trace[1:]), 're-use binding')
        if f['selfVerdict'] is None:
            require(cell.startswith('sv0-'),'missing judgment')
            continue
        require(type(last['execOk']) is bool and cell.startswith('sv1-') and
                f['selfVerdict'] in ('pass','fail'), 'judged skill')
        changes+=int(f['execOk']!=last['execOk'])
        for k in (cell,'pooled-verification-cells'):
            bycell[k][key][f['selfVerdict'],last['execOk']]+=1
    result={}
    for k,group in bycell.items():
        result[k]={task:[counts[a,b] for a in ('pass','fail') for b in (True,False)]
                   for task,counts in group.items()}
    require(len(result['pooled-verification-cells'])==ntasks,'task population')
    return result,{'executions':n,'skills':len(grouped),'firstLastOutcomeChanges':changes,
                   'trialsLfSha256':sha256(body).hexdigest()}


def summarize(data, legacy, archive=None, tasklist=None):
    result={'scope':'Exploratory. A task enters an equal-weight mean only if both outcomes occur. '
                    'No extrapolation to single-outcome tasks or unobserved programs. '
                    'The 44-task and 73-task runs are different designs.',
            'unit':'One generated skill, initial judgment and last execution. Ties use exact fractions.',
            'contrast':'Pr(pass | usable) minus Pr(pass | unusable).',
            'public73':{},'legacy44':{}}
    for t,x in data['runs'].items():
        if archive:
            raw,_=extract(archive/'main-run'/('template'+t)/RUN,11760,73)
        for cell,rows in x['clusters'].items():
            if archive:
                require({tasklist[i]:row for i,*row in (r[:5] for r in rows)}==raw[cell],
                        'independent task join disagrees')
            result['public73'][t+'/'+cell]={
                'primary':describe([v[1:5] for v in rows]),
                'excludeNonConforming':describe([[a,b,c-nc,d-nd] for _,a,b,c,d,nc,nd in rows
                                                   if a+b+c+d>nc+nd])}
    for name,folder in LEGACY.items():
        groups,meta=extract(legacy/folder,7200,44)
        cells={k:describe(list(v.values())) for k,v in groups.items()}
        result['legacy44'][name]={'source':folder,**meta,'byCell':cells}
    require(result['legacy44']['7B']['byCell']['pooled-verification-cells']['tpFpFnTn']==[654,59,78,80],
            '7B known totals')
    return result


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--p2a',type=Path,default=HERE.parent)
    cli.add_argument('--archive',type=Path,help='optional private P2-A directory for independent verification')
    cli.add_argument('--check',action='store_true')
    args=cli.parse_args()
    data=load_counts(HERE/'clusters.json')
    tasks=(args.p2a/'selection/selected-tasks.txt').read_text().splitlines()
    report=summarize(data,args.p2a.parent/'rq-c',args.archive,tasks)
    if args.check:
        require(same(report,json.loads((HERE/'overlap.json').read_bytes())), 'task support changed')
        print('Task support, equal-weight contrasts and leave-one-task-out ranges match.')
    else:
        print(json.dumps(report,indent=1,allow_nan=False))
