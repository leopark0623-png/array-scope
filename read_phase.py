"""Compare one launch mask with a clock-one read READY bypass."""
import argparse
from dataclasses import replace
import json

from launch_risk import Rule, frontier, outcomes, paired, profile, rules, select
from examples.latency_pair import observe, options, require


def study(d,k,job,changes=2,*,registered=False):
    """Score each fixed mask twice. Preserve the mask identity across phases."""
    tables = {read:[paired(d,k,job,replace(profile(0,i),read=read),changes,registered=registered)
                    for i in range(5)] for read in ('10','01')}
    scores = {read:{(r.mask,r.delay):r for r in rules(rows)}
              for read,rows in tables.items()}
    return tables,scores


def combine(scores,bypass):
    # A high read pin at clock one spends one decision clock and no lookups.
    for key,a in scores['10'].items():
        b = scores['01'][(0,1) if bypass else key]
        yield Rule(max(a.finish,b.finish),max(a.loss,b.loss),*key)


def replay(d,k,job,read,rows,key,bypass,*,registered=False):
    """Reproduce each local bound on the same two runs of the C++ model."""
    mask,delay = key
    skip = bypass and read=='01'
    active = (0,1) if skip else key
    result = {}
    for q,name in enumerate(('finish','loss')):
        pair,i,g,bits = max(outcomes(*active,rows,registered=registered),key=lambda row:row[0][q].value)
        w = pair[q]
        p = replace(profile(w.phase,i),read=read)
        timing = options(w.cuts)
        ends = []
        for m,l,gate,expected in [(0,1,False,''),(mask,delay,bypass,bits)]:
            seen = []
            cost = observe(d,k,p,job,start_mask=m,decision_delay=l,read_bypass=gate,
                           registered=gate and registered,
                           samples=len(expected),recorded=seen,gap=tuple(map(int,g)),**timing)
            require(''.join(seen)==expected,'wrong response samples')
            ends.append(cost[0])
        value = ends[1] if not q else ends[1]-ends[0]
        require(value==w.value,'C++ disagrees with the matched trace')
        result[name] = dict(value=value,ends=ends,phase=w.phase,ready=i,
                            gaps=g,bits=bits,cuts=w.cuts)
    return result


def registered_scores(tables):
    """The read pin occupies clock one even if it chooses the short path."""
    return {read:{r[2:]:r for r in rules(rows,registered=True)}
            for read,rows in tables.items()}


def compare(d,k,job,cap,changes=2,check=False):
    tables,scores = study(d,k,job,changes,registered=True)
    trained = select(scores['10'].values(),cap)
    shifted = scores['01'][trained.mask,trained.delay]
    result = dict(trained_10=trained._asdict(),reuse_01=shifted._asdict(),
                  reuse_safe=shifted.loss<=cap)
    if check:
        result['reuse_cases'] = replay(d,k,job,'01',tables['01'],trained[2:],False)
    for name in ('shared','bypass','registered'):
        gate = name!='shared'
        paid = name=='registered'
        points = frontier(combine(registered_scores(tables) if paid else scores,gate))
        if cap<points[0].loss:
            result[name] = dict(selected=None,minimum_cap=points[0].loss,
                                frontier=[r._asdict() for r in points])
            continue
        choice = select(points,cap)
        item = dict(selected=choice._asdict(),frontier=[r._asdict() for r in points])
        if check:
            item['cases'] = {read:replay(d,k,job,read,rows,choice[2:],gate,registered=paid)
                             for read,rows in tables.items()}
        result[name] = item
    # Decide before observing either pin. Avoid paying for a tie.
    shared = result['shared']['selected']
    delayed = result['registered']['selected']
    result['without_parallel_sampling'] = (
        'registered' if delayed and (delayed['finish'],delayed['loss']) <
        (shared['finish'],shared['loss']) else 'shared')
    return result


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('side',type=int,choices=(2,3,4))
    parser.add_argument('k',type=int,choices=range(1,6))
    parser.add_argument('job',choices=('row','column'))
    parser.add_argument('cap',type=int)
    parser.add_argument('--changes',type=int,choices=(0,1,2),default=2)
    parser.add_argument('--check',action='store_true',help='replay selected cases with build/flight')
    args = parser.parse_args()
    if args.cap<0:
        parser.error('cap must be nonnegative')
    print(json.dumps(compare(args.side,args.k,args.job,args.cap,args.changes,args.check),indent=2))
