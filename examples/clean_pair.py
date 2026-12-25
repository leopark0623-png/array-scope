"""Measure clean-copy policies on the same synthetic matrix workload."""
import argparse
import csv
import io
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.turns import MODES, CASE, checked
from verify.clean_pair import POLICIES, explain


def replay(policy, delay, mask='00011', lane='rr', reset=-1, slots=10):
    args = (*CASE[:3],60+8*slots)
    job = checked(args,refill='dual',queue=(5,(1,),mask),
                  posted=(policy,slots,(delay,),mask),lane=lane,reset=reset)
    if job['scratch'] != args[-1] or job['c'] != [-55504,3052,-44434,2314,-12372,552]:
        raise ValueError('changed layout or result')
    uses, changes = explain(job,policy,slots)
    return job,uses,changes


def sweep():
    out = io.StringIO()
    writer = csv.writer(out,lineterminator='\n')
    writer.writerow(['lane','ready','delay','policy','clocks','reload_bytes',
                     'sources','replaced','bypassed','capacity','same_address','forwarded'])
    counts = {p:[0,0,0,0,0,0] for p in POLICIES[1:]}
    for lane in MODES:
        for phase in range(1,32):
            mask = format(phase,'05b')
            for delay in range(1,17):
                for policy in POLICIES:
                    job,uses,changes = replay(policy,delay,mask,lane)
                    cost = (job['cycles'],job['bytes']['R'])
                    writer.writerow([lane,mask,delay,policy,*cost,''.join(u.source for u in uses),
                                     *(sum(c.reason==r for c in changes) for r in
                                       ('replaced','bypassed','capacity','same-address','forwarded'))])
                    if policy=='retain':
                        base = cost
                    else:
                        for i,(x,y) in enumerate(zip(cost,base)):
                            counts[policy][3*i+1+(x>y)-(x<y)] += 1
    print('Compared with retain, fewer / equal / more clocks, then reload bytes',counts)
    lines = out.getvalue().splitlines(keepends=True)
    return {'clean_pair-'+lane+'.csv':lines[0]+''.join(line for line in lines[1:]
                                               if line.startswith(lane+','))
            for lane in MODES}


def demo():
    grid = []
    cases = [('00011','rr',d) for d in range(1,17)] + [('11100','rr-all',11),('00001','rr',3)]
    for mask,lane,d in cases:
        row = []
        for policy in POLICIES:
            job,uses,changes = replay(policy,d,mask,lane)
            row.append(dict(clocks=job['cycles'],reads=job['bytes']['R'],uses=uses,changes=changes))
        grid.append(dict(mask=mask,lane=lane,delay=d,runs=row))
    return 'const reuseGrid = '+json.dumps(grid,separators=(',',':'))+';\n'


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write',action='store_true')
    parser.add_argument('--sweep',action='store_true')
    args = parser.parse_args()
    artifacts = {'clean_pair.js':demo()}
    if args.sweep:
        artifacts.update(sweep())
    for name,data in artifacts.items():
        path = ROOT/'examples'/name
        if args.write:
            path.write_text(data,encoding='utf8')
        elif path.read_text(encoding='utf8') != data:
            raise ValueError('stale '+name)
