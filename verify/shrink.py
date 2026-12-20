"""Reduce an operand failure by re-executing a streaming mesh."""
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
    size: int = 1
    bandwidth: int = 1
    cache: int = 2
    stage: int = 2
    stalls: int = 0
    axes: tuple = ()

    def labels(self):
        """Map current rows, products and columns back to the seed."""
        return self.axes or tuple(tuple(range(n)) for n in self.shape)

    def route_after(self,axis,pos,span):
        # Traverse surviving output cells in the old tile order. The first
        # contributor to a new tile determines its rank, even after repacking.
        if axis==1:
            return self.path
        m,_,n = self.shape
        d = self.size
        cols = (n+d-1)//d
        new_cols = (n-span*int(axis==2)+d-1)//d
        route = {}
        for tile in self.path:
            y,x = divmod(tile,cols)
            for i in range(y*d,min(m,(y+1)*d)):
                for j in range(x*d,min(n,(x+1)*d)):
                    if pos<=(i if axis==0 else j)<pos+span:
                        continue
                    row = (i-span*int(axis==0 and i>pos))//d
                    col = (j-span*int(axis==2 and j>pos))//d
                    route[row*new_cols+col] = None
        return tuple(route)

    @property
    def shape(self):
        return len(self.a),len(self.b),len(self.b[0])

    def counts(self):
        model = Scheduler(*self.shape,size=self.size,cache=self.cache,bandwidth=self.bandwidth,
                          stage=self.stage,stalls=self.stalls)
        return groups(model,self.path)[2:]

    def validate(self):
        require(self.a and self.b and self.b[0],'empty matrix')
        m,k,n = self.shape
        d = self.size
        require(type(d) is int and 1<=d<=4,'mesh edge must be 1 to 4')
        require(((m+d-1)//d)*((n+d-1)//d)<=16 and k<=8,'at most 16 tiles and K <= 8')
        labels = self.labels()
        require(len(labels)==3 and all(len(v)==n and all(type(x) is int and x>=0 for x in v)
                and tuple(sorted(set(v)))==v for v,n in zip(labels,self.shape)),'invalid axis map')
        require(type(self.bandwidth) is int and 1<=self.bandwidth<=16,'invalid beat width')
        for matrix,width in [(self.a,k),(self.b,n)]:
            require(all(len(row)==width and all(type(v) is int and -128<=v<=127 for v in row)
                        for row in matrix),'malformed matrix')
        require(self.counts()==(len(self.reads),len(self.writes)),'wrong wait vector lengths')
        require(all(type(x) is int and 0<=x<=63 for x in self.reads+self.writes),'invalid wait')
        require(sum(self.reads+self.writes)<=90000,'script exceeds replay budget')

    def args(self):
        return ['--resume','1','--trace','1','--inspect','1','--size',str(self.size),'--cache',str(self.cache),
                '--bandwidth',str(self.bandwidth),'--stage',str(self.stage),
                '--delays','1','--path',','.join(map(str,self.path))]+(['--stalls','1'] if self.stalls else [])

    def stdin(self):
        rows = [self.shape,*self.a,*self.b,self.reads,self.writes]
        return ''.join(' '.join(map(str,row))+'\n' for row in rows)

    def cuts(self,aligned=True):
        # Removing just one row can move the fault to a different PE.
        # A whole tile strip or beat can restore the original alignment.
        for axis,length in enumerate(self.shape):
            stride = self.bandwidth if axis==1 else self.size
            if aligned and 1<stride<length:
                yield from self._cuts(axis,length,stride)
            if length>1:
                yield from self._cuts(axis,length,1)

    def _cuts(self,axis,length,span):
        # Repack the surviving cells and retain each ordinal script prefix.
        for pos in reversed(range(length-span+1)):
            def drop(row):
                return row[:pos]+row[pos+span:]
            a,b = self.a,self.b
            if axis==0:
                a = drop(a)
            elif axis==1:
                a,b = tuple(map(drop,a)),drop(b)
            else:
                b = tuple(map(drop,b))
            labels = list(self.labels())
            labels[axis] = drop(labels[axis])
            small = replace(self,a=a,b=b,path=self.route_after(axis,pos,span),axes=tuple(labels))
            r,w = small.counts()
            if r<=len(self.reads) and w<=len(self.writes):
                yield replace(small,reads=self.reads[:r],writes=self.writes[:w])

    def waits(self):
        if (self.size>1 or self.bandwidth>1) and (any(self.reads) or any(self.writes)):
            yield replace(self,reads=(0,)*len(self.reads),writes=(0,)*len(self.writes))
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


def identity(case,issue):
    """Preserve original dot-product term, physical cell and both input lanes."""
    a,b = (issue['sources'][side] for side in ('A','B'))
    rows,terms,cols = case.labels()
    i,q = a['coord']
    u,j = b['coord']
    require(q==u,'inconsistent reduction index')
    return (rows[i],terms[q],cols[j],issue['row'],issue['col'],a['lane'],b['lane'])


def signature(result,case=None):
    f = result['first']
    if not f or not f['sources']:
        return None
    operands = [(side,s['byte'],s['observed'],s['hit'],s['early'])
                for side,s in f['sources'].items() if s['byte']!=s['observed']]
    if not operands:
        return None
    key = f['fields'],operands,result['output_matches']
    if case is not None and (case.size>1 or case.bandwidth>1):
        return key+identity(case,f)
    return key


def reduce_case(case,replay,*,aligned=True):
    """Every accepted step strictly reduces shape or total wait count."""
    history = [replay(case)]
    target = signature(history[0],case)
    require(target is not None,'no active operand failure')
    while True:
        for candidates in (case.cuts(aligned),case.waits()):
            for candidate in candidates:
                result = replay(candidate)
                if signature(result,candidate)==target:
                    case = candidate
                    history.append(result)
                    break
            else:
                continue
            break
        else:
            require(replay(case)==history[-1],'unstable final replay')
            return case,history
