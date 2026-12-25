"""Compare request-indexed and logical delays on clipped output pairs."""
import argparse
import csv
import io
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.return_lane import checked
from verify.clean_pair import POLICIES, explain
from verify.posted import LogicalDelays

TRAP = (14,38,10,1,21,1,15,1,5,5,1,1)
CASES = (
    ('Skip a forwarded write', TRAP, '00011', 6),
    ('Alternating delays', (1,11), '1', 6),
    ('Full pair first', (5,5,5,1,1,1), '1', 4),
    ('Tail first', (7,7,1,1,1,1), '1', 4),
)


def matrices(n):
    return ([[2,-3,4,5,-7,1][:n]],
            [[((17*i+11*j)%31)-15 for j in range(5)] for i in range(n)],2,140)


def replay(policy, delays, mask, n=6, logical=True):
    if n not in (4,6) or policy not in POLICIES:
        raise ValueError('unsupported example')
    table = LogicalDelays(delays)
    job = checked(matrices(n),refill='dual',queue=(6,(1,),mask),
                  posted=(policy,10,table if logical else delays,mask),lane='rr')
    uses,changes = explain(job,policy,10)
    return inspect(job,n,delays,logical,uses), changes


def inspect(job,n,delays,logical,uses):
    # Independently enumerate potential transfers in matrix order. The old
    # serial stream advances only at a physical request. Both keep dense IDs.
    plan = [(k,p,op) for k in range(0,n,2) for p in (0,2,4)
            for op in ('W' if k==0 else 'R' if k+2==n else 'RW')]
    a,b,_,budget = matrices(n)
    def dot(k,p):
        return sum(a[0][i]*b[i][p] for i in range(k)) if p<5 else 0

    if job['scratch']!=budget or job['c']!=[dot(n,p) for p in range(5)]:
        raise ValueError('budget or output changed')
    replies = {r[1]:r for r in job['returns']}
    accesses = {u.clock:u for u in uses}
    serial = traffic = 0
    steps = []
    for t,e in enumerate(job['events']):
        op,k,p = e[:3]
        if op not in ('W','R','K','Y') or not e[4]:
            continue
        rank = len(steps)
        if rank>=len(plan) or (k,p,'W' if op=='W' else 'R')!=plan[rank]:
            raise ValueError('unexpected logical access')
        size = 4 if p==4 else 8
        if size!=e[3]:
            raise ValueError('wrong transfer width')
        end = k+2 if op=='W' else k
        data = [dot(end,p),dot(end,p+1)]
        delay = receipt = tag = None
        if op in ('R','W'):
            tag = serial
            delay = delays[(rank if logical else serial)%len(delays)]
            r = replies[tag]
            receipt = r[0]
            if receipt<t+delay or r[2:]!=[op,p,0,*data]:
                raise ValueError('early or incorrect receipt')
            serial += 1
            if op=='R':
                traffic += size
        elif e[5:7]!=data:
            raise ValueError('wrong local prefix')
        writer = tag if op=='W' else accesses[t].writer
        steps.append([op,k,p,t,tag,delay,receipt,writer])
    if len(plan)!=len(steps) or serial!=len(replies) or traffic!=job['bytes']['R']:
        raise ValueError('incomplete trace or traffic')
    return dict(clocks=job['cycles'],reads=traffic,steps=steps)


def demo():
    rows = []
    for name,delays,mask,n in CASES:
        runs = [[replay(p,delays,mask,n,logical)[0] for p in POLICIES]
                for logical in (True,False)]
        rows.append(dict(name=name,delays=delays,mask=mask,n=n,runs=runs))
    return 'const tailOrder = '+json.dumps(rows,separators=(',',':'))+';\n'


def sweep():
    out = io.StringIO()
    writer = csv.writer(out,lineterminator='\n')
    writer.writerow(['ready','a','b','binding','policy','reload_bytes','clocks','sources'])
    flips = [0,0]
    counts = [[0]*3 for _ in range(2)]
    for mask in ('1','0001','00011'):
        for a in range(1,21):
            for b in range(1,21):
                delta = []
                for logical in (False,True):
                    costs = []
                    for p in POLICIES:
                        run,_ = replay(p,(a,b),mask,logical=logical)
                        costs.append((run['reads'],run['clocks']))
                        sources = ''.join(s[0] for s in run['steps'] if s[0]!='W')
                        writer.writerow([mask,a,b,'logical' if logical else 'serial',p,*costs[-1],sources])
                    diff = [u-r for u,r in zip(costs[2],costs[0])]
                    counts[logical][1+(diff[0]>0)-(diff[0]<0)] += 1
                    delta.append(diff)
                for i in range(2):
                    flips[i] += delta[0][i]*delta[1][i]<0
    print('unused vs retain, fewer/equal/more bytes (serial, logical)',counts)
    print('Strict reversals in reload bytes and clocks',flips)
    lines = out.getvalue().splitlines(keepends=True)
    return {'tail_order-'+mask+'.csv':lines[0]+''.join(line for line in lines[1:]
            if line.startswith(mask+',')) for mask in ('1','0001','00011')}


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write',action='store_true')
    parser.add_argument('--sweep',action='store_true')
    args = parser.parse_args()
    files = {'tail_order.js':demo()}
    if args.sweep:
        files.update(sweep())
    for name,data in files.items():
        path = ROOT/'examples'/name
        if args.write:
            path.write_text(data,encoding='utf8')
        elif path.read_text(encoding='utf8')!=data:
            raise ValueError('stale '+name)
