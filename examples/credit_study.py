"""Compare drain and tagged reads under matched packet payload budgets."""
import argparse
import csv
import io
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0,str(ROOT))
from examples import bank_reset_study as source
from verify import recycle, residency, stores
from verify.edges import require

DELAYS = [1]*13+[64,63,1]
MODES = [('drain',1),('tagged',1),('drain',2),('tagged',2)]


def capture(run):
    # Each character is a phase. Only port events need additional fields.
    phases = dict(load='L', fragment='F', copy='C', mac='M', stall='S',
                  reset='R', commit='K', store='W', drain='D', write='W')
    events = {}
    for t,e in enumerate(run['trace']):
        reply = e.get('response') or e.get('stale')
        lanes = len(e.get('grants',[]))
        collected = e.get('collect')
        if reply and reply['ready'] and 'response' in e and 'credits' not in run['return_path']:
            collected = reply['issued']
        if lanes or reply or collected is not None:
            events[t] = [lanes, reply and reply['issued'], int(bool(reply and reply['ready'])),
                         int('stale' in e), collected, e['tile'], e['step']]
    return dict(phases=''.join(phases[e['phase']] for e in run['trace']), events=events)


def outputs(binary):
    raw = source.stimulus()
    jobs = stores.jobs_from(raw)
    table = io.StringIO()
    writer = csv.writer(table,lineterminator='\n')
    writer.writerow('reset drain1 tagged1 drain2 tagged2'.split())
    study = dict(delays=DELAYS, budgets=[], sweep=[], cases={})
    for cut in range(15,79):
        costs, budgets = [], []
        for policy,depth in MODES:
            args = (source.FLAGS+' --response elastic --latency '+','.join(map(str,DELAYS))+
                    f' --credits {depth} --return-path {policy} --reset-at {cut}')
            run = json.loads(subprocess.check_output([binary,*args.split()],input=raw,text=True,timeout=15))
            require(not residency.check(run,jobs)['mismatches'],'PE mismatch')
            recycle.check(run)
            check = stores.audit(run,jobs)
            require(not any(check[k] for k in ('first_store','visible_errors','snapshot_drift')),
                    'store mismatch')
            require(run['c']==study.setdefault('result',run['c']),'published result changed')
            link = run['return_path']
            require([t for t,e in enumerate(run['trace'][:cut]) if e.get('grants')]==[13,14][:depth],
                    'different pre-reset issue sequence')
            require(run['trace'][cut]['phase']=='reset','missing reset')
            budgets.append(link['payload_bytes'])
            costs.append(run['stats']['cycles'])
            if cut in (15,20):
                study['cases'].setdefault(cut,[]).append(capture(run))
        require(budgets==[6,12,12,24],'different packet capacity')
        study['budgets'] = budgets
        study['sweep'].append(costs)
        writer.writerow([cut,*costs])
    yield 'credits.csv',table.getvalue()
    page = (HERE/'credits.template').read_text()
    yield '../credits.html',page.replace('CAPTURE_DATA',json.dumps(study,separators=(',',':')))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--check',action='store_true')
    args = parser.parse_args()
    for name,text in outputs(ROOT/'build/arrayscope'):
        path = HERE/name
        if args.check:
            require(path.read_bytes()==text.encode(),f'{name} differs')
            print('Verified',name)
        else:
            path.write_bytes(text.encode())
