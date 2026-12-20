"""Bounded two-job reduction using the reference service calendar."""
from dataclasses import dataclass
from itertools import product
import json
from pathlib import Path
import subprocess
import sys

from .edges import require
from .lineage import locate

# Reuse the black-box suite's independent port model and integer matrix product.
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tests'))
from test_replace import calendar
from test_stream import sample
from test_model import encode

CONFIG = (2,'snake',2,3,6,1,'001','01','001')
KEYS = ('size','order','cache','bandwidth','stage','stalls','read-ready',
        'write-ready','commit-ready')


def args(reset):
    flags = ['--resume','1','--replace','1','--inspect','1','--trace','1',
             '--reset-at',str(reset)]
    for key,value in zip(KEYS,CONFIG):
        flags.extend(['--'+key,str(value)])
    return flags


def shape(job):
    a,b = job
    return len(a),len(b),len(b[0])


def crops(job, keep_tail):
    """Drop old rows from the front, new rows from the end. Keep q and j prefixes."""
    a,b = job
    m,k,n = shape(job)
    for h,d,w in product(range(1,m+1),range(3,k+1),range(1,n+1)):
        rows = a[m-h:] if keep_tail else a[:h]
        yield [r[:d] for r in rows],[r[:w] for r in b[:d]]


def anchors(old):
    """Find a would-be acceptance of the original final row after two denials."""
    _,origins,trace = calendar(old,0,0,*CONFIG)
    target = len(old[0])-1
    payload = bytes(x%256 for x in old[0][target][:3]).hex()
    for t,e in enumerate(trace):
        if t<2 or not e['ready'] or e['phase']!='stall' or not e['pending']:
            continue
        if e['panel']!='A' or origins[e['target']][0]!=target:
            continue
        if all(f['early'] and f['panel']=='A' and f['target']==e['target']
               and f['offset']==0 and f['data']==payload and f['ready']==(i==2)
               for i,f in enumerate(trace[t-2:t+1])):
            yield t


@dataclass
class Pair:
    old: tuple
    new: tuple
    reset: int

    def stdin(self):
        return encode(*self.old)+encode(*self.new)

    def reference(self):
        out,origins,trace = calendar(self.old,0,0,*CONFIG)
        if self.reset>=len(trace):
            return out,origins,trace
        require(self.reset>=0,'negative reset')
        out,origins,after = calendar(self.new,self.reset+1,1,*CONFIG)
        abort = dict(sample(self.reset,'reset'),generation=0,pending=0,visible=-1)
        return out,origins,trace[:self.reset]+[abort]+after

    def run(self,binary):
        raw = subprocess.check_output([binary,*args(self.reset)],input=self.stdin(),
                                      text=True,timeout=10)
        return json.loads(raw)

    def audit(self,run):
        result,origins,trace = self.reference()
        require(run['trace']==trace,'port calendar drift')
        require(run['reset_at']==self.reset,'reset drift')
        require(run['c']==result and run['origins']==origins,'output drift')
        gen = trace[-1]['generation']
        discarded = trace[self.reset-1]['pending'] if gen and self.reset else 0
        committed = 4*len(result)*len(result[0])
        require(run['transaction']==dict(generation=gen,commit_ready=CONFIG[-1],
                commit_cycle=len(trace)-1,discarded_bytes=discarded,
                committed_bytes=committed),'commit drift')
        return locate(run,[self.old,self.new])

    def witness(self,clean,fault):
        require(self.reset in anchors(self.old),'wrong reset priority or source')
        require(self.audit(clean) is None,'clean register error')
        first = self.audit(fault)
        require(first is not None,'missing fault')
        require(first['generation']==1 and first['tile']==0 and first['row']==0
                and first['col']==0 and first['fields']==['east'],'changed failure')
        a,b = (first['sources'][p] for p in 'AB')
        require(a['coord']==[0,1] and a['lane']==1 and not a['hit']
                and a['offer']==self.reset+1 and a['accepted']>self.reset
                and a['observed']==self.old[0][-1][1] and a['byte']==self.new[0][0][1]
                and b['coord']==[1,0] and b['byte']==b['observed']==0,'source drift')
        return dict(old=shape(self.old),new=shape(self.new),reset=self.reset,
                    clocks=len(clean['trace']),discarded=clean['transaction']['discarded_bytes'],
                    accepted=a['accepted'],cycle=first['cycle'],expected=a['byte'],
                    observed=a['observed'],held=clean['trace'][self.reset-1]['data'],
                    fresh=clean['trace'][a['accepted']]['data'],output=clean['c'][0][0])


def reduce_pair(pair,clean,fault):
    """Rank candidates by predicted clocks. Only return a reproduced witness."""
    def replay(p):
        return p.witness(p.run(clean),p.run(fault))

    start = replay(pair)
    require(min(shape(pair.old)[1],shape(pair.new)[1])>=3,'short seed')
    # A suffix depends on absolute ready phase, even with the same cropped job.
    suffix = {}
    ranked = []
    for old in crops(pair.old,True):
        for t in anchors(old):
            for new in crops(pair.new,False):
                key = t,shape(new)
                if key not in suffix:
                    suffix[key] = len(calendar(new,t+1,1,*CONFIG)[2])
                ranked.append((t+1+suffix[key],shape(old),shape(new),t,Pair(old,new,t)))
    require(ranked,'no candidates')
    cost,_,_,_,best = min(ranked,key=lambda x:x[:4])
    end = replay(best)
    require(end['clocks']==cost and cost<=start['clocks'],'wrong predicted length')
    require(all(start[k]==end[k] for k in ('held','fresh','expected','observed')),
            'changed packet')
    require(replay(best)==end,'unstable replay')
    return best,dict(seed=start,reduced=end,candidates=len(ranked))
