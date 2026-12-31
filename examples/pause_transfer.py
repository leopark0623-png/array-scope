"""Replay fixed timestamp policies on moving and stationary memory calendars."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import csv
from itertools import product
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from examples.paired_pause import (ERRORS, FIXED, PERIOD, contract, controller,
                                   flight, integer, scenarios, table)

LABELS = ('fine', 'compact', 'guarded', 'fixed')


def stationary(path=ROOT/'examples/stationary.csv'):
    rows = []
    with path.open(newline='') as src:
        reader = csv.reader(src)
        if next(reader, None) != ['phase','warm','delayed']:
            raise ValueError('unexpected columns')
        for line in reader:
            p,t,u = map(int,line)
            if p != len(rows) or not (3 <= t <= 65533 and 3 <= u <= 65533):
                raise ValueError('invalid phase or duration')
            # Only the two progress columns are available on this calendar.
            rows.append([None,t,None,u])
    if len(rows) != PERIOD or any((p+r[i])%2 for p,r in enumerate(rows) for i in (1,3)):
        raise ValueError('incomplete or misaligned calendar')
    return rows


def measure(p):
    return [len(flight(p,c,'progress',False)['trace']) for c in (0,8)]


def compile_policy(moving, guard=None, earliest=3):
    integer(earliest,3,61,'earliest')
    args = [ROOT/'build/compile-feedback']
    if guard is None:
        args.extend(['compact', str(earliest)])
    elif earliest == 3:
        args.append('guarded')
    else:
        raise ValueError('guard requires the default deadline')
    calendars = [moving] if guard is None else [moving,guard]
    source = '2\n'+''.join(f'{r[1]} {r[3]}\n' for rows in calendars for r in rows)
    cap,*lines = subprocess.check_output(args, input=source, text=True).splitlines()
    plans = {}
    for line in lines:
        key,a,b,c = map(int,line.split())
        xy = divmod(key,8192)
        if xy in plans or not earliest <= a < b < c < 64:
            raise ValueError('invalid compiler result')
        plans[xy] = a,b,c
    return int(cap),plans


def cost(rows, p, delayed, plan, moving=None):
    now = p
    for j in range(64):
        now += 2 if j in plan else 0
        cold = delayed and j == 0
        duration = rows[now % PERIOD][3 if cold else 1]
        if moving is not None:
            trace = flight(now,8 if cold else 0,'progress',moving)['trace']
            if duration != len(trace):
                raise AssertionError((p,j,now,duration,len(trace)))
        now += duration
    return now-p


def direct(rows, moving, p, delayed, e, f):
    contract(p,64,delayed)
    for err in (e,f):
        integer(err,-2,2,'offset')
    t = rows[p][3 if delayed else 1]
    u = rows[(p+t)%PERIOD][1]
    plans = next(controller([(t+e,u+f)],compare=True))
    lower = next(l for i,d,_,l in scenarios(rows) if (i,d)==(p,delayed))
    return [(plan,cost(rows,p,delayed,plan,moving)-lower) for plan in (*plans,FIXED)]


def sweep(rows):
    cases = [(p,d,t,rows[(p+t)%PERIOD][1],l) for p,d,t,l in scenarios(rows)]
    calls = sorted({(t+e,u+f) for _,_,t,u,_ in cases for e,f in product(ERRORS,repeat=2)})
    answers = dict(zip(calls,controller(calls,compare=True)))
    for p,d,t,u,lower in cases:
        cache = {}
        for e,f in product(ERRORS,repeat=2):
            plans = (*answers[t+e,u+f],FIXED)
            for plan in plans:
                if plan not in cache:
                    cache[plan] = cost(rows,p,d,plan)-lower
            yield p,d,e,f,tuple(cache[s] for s in plans)


def deadline(rows, earliest):
    cap, plans = compile_policy(rows,earliest=earliest)
    total = peak = 0
    for p,d,t,lower in scenarios(rows):
        u = rows[(p+t)%PERIOD][1]
        clean = t//64,u//16
        for key in {((t+e)//64,(u+f)//16) for e,f in product(ERRORS,repeat=2)}:
            loss = cost(rows,p,d,plans[key])-lower
            peak = max(peak,loss)
            if key == clean:
                total += loss
    if peak != cap:
        raise AssertionError((peak,cap))
    return total,peak


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--audit', action='store_true')
    parser.add_argument('--deadline', type=int)
    args = parser.parse_args()
    train, test = table(), stationary()
    if args.audit:
        with ProcessPoolExecutor(max_workers=4) as pool:
            for p,pair in enumerate(pool.map(measure,range(PERIOD),chunksize=8)):
                if pair != test[p][1::2]:
                    raise AssertionError((p,pair))
        print('Verified 4,224 stationary C++ flights')
    if args.deadline is not None:
        total,peak = deadline(train,args.deadline)
        print('Earliest pause, clean mean, peak',args.deadline,total/(2*PERIOD),peak)
    for name,rows in [('moving',train),('stationary',test)]:
        results = list(sweep(rows))
        for i,label in enumerate(LABELS):
            clean = [r[i] for _,_,e,f,r in results if e == f == 0]
            peak = max(results,key=lambda v:v[-1][i])
            print(name,label,'mean',round(sum(clean)/len(clean),3),
                  'peak',peak[-1][i],'at',peak[:4])
