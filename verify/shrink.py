"""Reduce an operand failure by re-executing a fixed one-PE streaming model."""
from dataclasses import dataclass, replace
import json
import subprocess

from bounds import Scheduler, groups
from .edges import require
from .lineage import locate


@dataclass(frozen=True)
class Case:
    a: tuple
    b: tuple
    path: tuple
    reads: tuple
    writes: tuple

    @property
    def shape(self):
        return len(self.a),len(self.b),len(self.b[0])

    def counts(self):
        model = Scheduler(*self.shape,size=1,cache=2,bandwidth=1,stage=2)
        return groups(model,self.path)[2:]

    def validate(self):
        require(self.a and self.b and self.b[0],'empty matrix')
        m,k,n = self.shape
        require(m*n<=16 and k<=8,'reducer supports 16 tiles and 8 products per tile')
        for matrix,width in [(self.a,k),(self.b,n)]:
            require(all(len(row)==width and all(type(v) is int and -128<=v<=127 for v in row)
                        for row in matrix),'malformed matrix')
        require(self.counts()==(len(self.reads),len(self.writes)),'wrong wait vector lengths')
        require(all(type(x) is int and 0<=x<=63 for x in self.reads+self.writes),'invalid wait')

    def args(self):
        return ['--resume','1','--trace','1','--inspect','1','--size','1','--cache','2',
                '--bandwidth','1','--stage','2','--delays','1','--path',','.join(map(str,self.path))]

    def stdin(self):
        rows = [self.shape,*self.a,*self.b,self.reads,self.writes]
        return ''.join(' '.join(map(str,row))+'\n' for row in rows)

    def cuts(self):
        # Remove a row, a reduction term or a column. Preserve route order
        # and retain the prefix of each ordinal script after renumbering.
        m,k,n = self.shape
        for axis,length in enumerate(self.shape):
            if length==1:
                continue
            for pos in reversed(range(length)):
                def drop(row):
                    return row[:pos]+row[pos+1:]
                a,b = self.a,self.b
                if axis==0:
                    a = drop(a)
                elif axis==1:
                    a,b = tuple(map(drop,a)),drop(b)
                else:
                    b = tuple(map(drop,b))
                route = []
                for tile in self.path:
                    i,j = divmod(tile,n)
                    if (axis==0 and i==pos) or (axis==2 and j==pos):
                        continue
                    route.append((i-int(axis==0 and i>pos))*len(b[0])+j-int(axis==2 and j>pos))
                small = replace(self,a=a,b=b,path=tuple(route))
                r,w = small.counts()
                if r<=len(self.reads) and w<=len(self.writes):
                    yield replace(small,reads=self.reads[:r],writes=self.writes[:w])

    def waits(self):
        for key in ('writes','reads'):
            script = getattr(self,key)
            for pos,value in enumerate(script):
                for trial in range(value):
                    yield replace(self,**{key:script[:pos]+(trial,)+script[pos+1:]})


def execute(exe,case):
    case.validate()
    raw = subprocess.check_output([exe,*case.args()],input=case.stdin(),text=True,timeout=10)
    run = json.loads(raw)
    require(run['read_waits']==list(case.reads) and run['write_waits']==list(case.writes),
            'different script')
    issue = locate(run,[(case.a,case.b)],case.path)
    golden = [[sum(x*y for x,y in zip(row,col)) for col in zip(*case.b)] for row in case.a]
    return dict(shape=list(case.shape),cycles=run['stats']['cycles'],blocked=run['stats']['blocked'],
                output_matches=run['c']==golden,first=issue)


def signature(result):
    f = result['first']
    if not f or not f['sources']:
        return None
    operands = [(side,s['byte'],s['observed'],s['hit'],s['early'])
                for side,s in f['sources'].items() if s['byte']!=s['observed']]
    if not operands:
        return None
    return f['fields'],operands,result['output_matches']


def reduce_case(case,replay):
    """Every accepted step strictly reduces shape or total wait count."""
    history = [replay(case)]
    target = signature(history[0])
    require(target is not None,'no active operand failure')
    while True:
        for candidates in (case.cuts(),case.waits()):
            for candidate in candidates:
                result = replay(candidate)
                if signature(result)==target:
                    case = candidate
                    history.append(result)
                    break
            else:
                continue
            break
        else:
            require(replay(case)==history[-1],'unstable final replay')
            return case,history
