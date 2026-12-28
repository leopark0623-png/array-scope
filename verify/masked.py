"""Find shortest ordered depth subsets retaining a transient sum discrepancy."""
from itertools import combinations

from .edges import compare, require, validate


def signature(report):
    f = report['first']
    require(f and f['control']=='1' and f['fields']==['sum'], 'need an advancing sum failure')
    r,c = f['row'],f['col']
    q = report['frames'][f['clock']][2]-1-r-c
    x,y = f['expected'],f['observed']
    require(x[0] and x[2], 'need valid operands')
    return (r,c,q,x[1],x[3],y[4]-x[4])


def project(size, epoch, terms):
    a,b = epoch['a'],epoch['b']
    require(terms and list(terms)==sorted(set(terms)) and 0<=terms[0]<=terms[-1]<len(b),
            'expected increasing depth indices')
    e = dict(a=[[row[i] for i in terms] for row in a], b=[b[i] for i in terms],
             enable='1'*(len(a)+len(b[0])+len(terms)-2))
    return dict(size=size,epochs=[e])


def search(report, capture, record=None):
    """Fixed tile and PE. Do not equate a final match at one PE with a clean tile."""
    case = report['case']
    validate(case)
    r,c,q,x,y,delta = signature(report)
    epoch = case['epochs'][report['first']['epoch']]
    k = len(epoch['b'])
    require(k<=10,'exact search limited to depth 10')
    require(epoch['enable'].count('1')==len(epoch['a'])+len(epoch['b'][0])+k-2,
            'incomplete tile')
    last = next(f for f in reversed(report['frames']) if f[0]==report['first']['epoch'])
    require(not last[4],'original tile has visible errors')
    counts = []
    best = decoy = None
    for length in range(1,k+1):
        row = dict(depth=length,tried=0,same=0,cell=0,tile=0)
        for terms in combinations(range(k),length):
            if q not in terms:
                continue
            trial = project(case['size'],epoch,terms)
            result = compare(trial,capture(trial))
            row['tried'] += 1
            first = result['first']
            if not first or first['control']!='1' or first['fields']!=['sum'] or not (
                    first['expected'][0] and first['expected'][2]):
                continue
            if signature(result)!=(r,c,terms.index(q),x,y,delta):
                continue
            if record is not None:
                record(terms,result)
            row['same'] += 1
            wrong = result['frames'][-1][4]
            if str(r*case['size']+c) in wrong:
                continue
            row['cell'] += 1
            if wrong:
                if decoy is None:
                    decoy = list(terms)
            else:
                row['tile'] += 1
                if best is None:
                    best = list(terms)
        counts.append(row)
    require(best is not None,'no fully masked replay without holds')
    return dict(best=best,decoy=decoy,counts=counts)
