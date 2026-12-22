"""Pair reads by job and reduction index, including reads lost to reset."""
import argparse
import csv
from dataclasses import dataclass
from itertools import combinations
import io
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
from examples.reserve_study import burst_input, checked_capture
from examples.pace_study import measure
from verify.edges import require

POLICIES = ('reserve2', 'paced')


@dataclass(frozen=True)
class Read:
    release: int
    head: int
    issue: int
    due: int
    end: int
    action: str
    blocks: str

    def parts(self):
        return [self.head-self.release, self.issue-self.head,
                self.due-self.issue, self.end-self.due]

    def record(self):
        return [self.release, *self.parts(), self.end, self.action, self.blocks]


def ledger(run):
    """Decode an already checked, one-round-per-diagonal dot product.

    The unconstrained source emits one request per clock after 16 loads.
    Match by generation and coordinate. Wire addresses are temporary.
    """
    link = run['return_path']
    cuts = link['resets']
    require(run['size']==run['m']==run['n']==1 and run['k']==32 and
            cuts[0]==0 and link['latency']==[1] and not run['stalls'],
            'expected the 32-term fixture')
    heads, reasons, issued, reads = {}, {}, {}, {}
    for t,g,tile,q,used,decision in run['issue_audit']:
        key = (g,q)
        require(tile==0 and 1<=g<=len(cuts) and 0<=q<32 and key not in issued,
                'unexpected coordinate')
        release = cuts[g-1]+17+q
        head = heads.setdefault(key,t)
        blocks = reasons.setdefault(key,[])
        require(t==head+len(blocks) and head>=release, 'missing issue edge')
        if decision!='issue':
            blocks.append({'credit':'C','reuse':'S','tag':'T'}[decision])
            continue
        require(head==(release if q==0 else issued[g,q-1]+1), 'wrong head edge')
        issued[key] = t

    at = {t:key for key,t in issued.items()}
    owners = {}
    for t,action,tag,slot,seq,_ in run['wire']:
        addr = (tag,slot,seq)
        if action=='issue':
            require(addr not in owners and t in at, 'unmatched reservation')
            owners[addr] = at.pop(t)
        elif action in ('take','drop'):
            require(addr in owners, 'orphan return')
            key = owners.pop(addr)
            g,q = key
            start = issued[key]
            due = start+1
            require(t>=due and (action=='drop')==(g<len(cuts) and t>=cuts[g]),
                    'wrong return edge or generation')
            reads[key] = Read(cuts[g-1]+17+q, heads[key], start, due, t, action,
                              ''.join(reasons[key]))
    require(not owners and not at and len(reads)==len(issued), 'incomplete drain')
    require(all((len(cuts),q) in reads for q in range(32)), 'missing final read')
    return reads


def capture(binary, count, cuts, policy, bits=3):
    require(3<=count<=10 and policy in POLICIES and 0<=bits<=3, 'invalid study options')
    raw,case = burst_input(1,count,cuts,policy)
    case[case.index('--sequence-bits')+1] = str(bits)
    path,run = checked_capture(binary,raw,case+['--audit-issue','1'],cuts)
    require(run is not None, 'missed deadline')
    if bits==3:
        measure(path,cuts,run)
    return ledger(run),run


def compare(binary, count, cuts, bits=3):
    (old,a),(new,b) = [capture(binary,count,cuts,p,bits) for p in POLICIES]
    both = old.keys() & new.keys()
    last = len(cuts)+1
    kept = [k for k in both if k[0]==last]
    lower = [k for k in both if new[k].end-new[k].due < old[k].end-old[k].due]
    def earlier(keys):
        return sum(new[k].end<old[k].end for k in keys)
    def later(keys):
        return sum(new[k].end>old[k].end for k in keys)
    def peak(data):
        return max(r.end-r.release for r in data.values())
    row = [count, *cuts, *([0]*(2-len(cuts))), len(both),len(old)-len(both),len(new)-len(both),
           len(lower),earlier(lower),later(lower),earlier(both),later(both),earlier(kept),later(kept),
           peak(old),peak(new),a['stats']['cycles'],b['stats']['cycles']]
    return row,old,new


FIELDS = ['copies','reset_a','reset_b','matched','reserve_only','paced_only',
          'shorter_response','shorter_early','shorter_late','early','late',
          'final_early','final_late','reserve_peak','paced_peak','reserve_cycles','paced_cycles']


def sweep(binary,bits=3):
    for n in range(3,11):
        for size in range(3):
            for cuts in combinations(range(19,32),size):
                yield compare(binary,n,cuts,bits)[0]


def demo(binary):
    records = []
    for cuts,bits,focus in [((26,),3,3), ((),2,9), ((21,24),3,3),
                            ((),3,4), ((),1,3), ((),0,3), ((22,),1,31)]:
        row,old,new = compare(binary,9,cuts,bits)
        pairs = [[g,q, old[g,q].record() if (g,q) in old else None,
                        new[g,q].record() if (g,q) in new else None]
                 for g,q in sorted(old.keys() | new.keys())]
        records.append(dict(cuts=cuts,bits=bits,focus=focus,generation=2 if cuts==(22,) else 1,cycles=row[-2:],pairs=pairs))
    return (HERE/'issue.template').read_text().replace(
        'ISSUE_DATA',json.dumps(records,separators=(',',':')))


def width_row(bits, rows):
    total = [sum(col) for col in zip(*rows)]
    delta = [r[-1]-r[-2] for r in rows]
    return [bits,len(rows),*total[3:13],sum(d<0 for d in delta),
            sum(d>0 for d in delta),min(delta),max(delta)]


def outputs(binary):
    out = io.StringIO()
    writer = csv.writer(out,lineterminator='\n')
    writer.writerow(FIELDS)
    base = list(sweep(binary))
    writer.writerows(base)
    yield 'issue.csv',out.getvalue()
    yield '../issue.html',demo(binary)
    summary = io.StringIO()
    writer = csv.writer(summary,lineterminator='\n')
    writer.writerow(['bits','cases',*FIELDS[3:13],'faster','slower','min_delta','max_delta'])
    for bits in range(4):
        writer.writerow(width_row(bits,base if bits==3 else list(sweep(binary,bits))))
    yield 'issue-width.csv',summary.getvalue()


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--check',action='store_true')
    mode.add_argument('--capture',nargs=4,metavar=('COPIES','RESETS','POLICY','BITS'))
    opts = parser.parse_args()
    exe = ROOT/'build/arrayscope'
    if opts.capture:
        n,reset,policy,bits = opts.capture
        try:
            cuts = () if reset=='none' else tuple(map(int,reset.split(',')))
            print(json.dumps(capture(exe,int(n),cuts,policy,int(bits))[1]))
        except ValueError as err:
            parser.error(str(err))
    else:
        for name,content in outputs(exe):
            path = HERE/name
            if opts.check:
                require(path.read_bytes()==content.encode(),f'{name} differs')
                print('Verified',name)
            else:
                path.write_bytes(content.encode())
