"""Find masked writes across a reset using two separately compiled C++ models."""
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from verify.diagnose import diagnose,require
from verify.handoff import make_plan
from verify.split_k import compare,expected,run


def scenario(edges=(1,), tags=(2,4,2), read='1', ack='1', mode='overlap', **options):
    a,b = [[2,-3,4]],[[1,2],[3,4],[5,6]]
    def flip(matrix):
        return [[-v for v in row] for row in matrix]
    rest = [(flip(a),flip(b)) if i%2==0 else (a,b) for i in range(len(edges))]
    args = (a,b,2,22,(read,'1','1'))
    opts = dict(posted=('guarded',2,(2,),ack),replace=(mode,'1',rest,[2]*len(rest)),
                reset=edges,descriptor=True,tags=tags,**options)
    return args,opts


def check_pair(binary,args,opts):
    plan = make_plan(args,opts)
    reference = expected(*args,**opts)
    good = run(*args,**opts,observe=True)
    bad = run(*args,**opts,observe=True,binary=binary)
    compare(good,reference)
    compare(bad,reference)
    report = diagnose(good,2,'both',plan,require_shadow=True)
    require(report['candidates']==['healthy'],'unexpected spill fault')
    legacy = {k:v for k,v in bad.items() if k!='shadow_writes'}
    require(legacy=={k:v for k,v in good.items() if k!='shadow_writes'},'visible effect')
    require(diagnose(legacy,2,'both',plan)['descriptor']['shadow']=='unobserved','missing probe')
    stale = [t for t,e in enumerate(reference['events']) if e[0]=='G' and e[6] and e[7]!=e[1]]
    if stale:
        try:
            diagnose(bad,2,'both',plan,require_shadow=True)
        except ValueError as exc:
            require(str(exc).startswith(f'clock {stale[0]} tag ') and 'shadow enable 1 expected 0'
                    in str(exc),'wrong failure '+str(exc))
        else:
            raise ValueError('accepted stale write')
    else:
        require(good==bad,'unexpected change without a stale reply')
    return plan,good,bad,len(stale)


def sweep(binary):
    total = active = writes = blocked = interrupted = 0
    for count in (1,2):
        for first in range(1,5):
            for second in range(1,5):
                for read,ack in [('1','1'),('010','001'),('11','1000')]:
                    tags = count,first,second
                    args,opts = scenario((),tags,read,ack)
                    # Find the first uninterrupted activation with no reset during setup.
                    ref = expected(*args,**opts)
                    install = next(t for t,e in enumerate(ref['events']) if e[0]=='I')
                    for edge in range(install+1):
                        _,good,_,n = check_pair(binary,*scenario((edge,),tags,read,ack))
                        active += n>0
                        writes += n
                        total += 1
                        interrupted += edge==install
                        blocked += any(e[0]=='G' and e[5]>=0 and not e[6] for e in good['events'])
    stats = [total,active,writes,blocked,interrupted]
    require(stats==[900,604,684,624,96],'changed campaign '+str(stats))
    print('pairs, detected runs, stale writes, reply stalls (runs), reset at install',stats)


def main(write):
    from wide_mutation import mutant
    with mutant('shadow') as binary:
        plan,good,bad,n = check_pair(binary,*scenario())
        require(n==1 and good['shadow_writes']==[[4,0],[6,1],[7,1]] and
                good['commit']==[1,23] and good['c']==[13,16],'changed fixture')
        for name,obj in [('plan',plan),('control',good),('fault',bad)]:
            path = ROOT/'examples'/('shadow-'+name+'.json')
            data = json.dumps(obj,separators=(',',':'))+'\n'
            if write:
                path.write_text(data)
            require(path.read_text()==data,'stale '+name)
        demo = dict(events=good['events'][:9],control=good['shadow_writes'],
                    fault=bad['shadow_writes'],output=good['c'],commit=good['commit'])
        path = ROOT/'examples'/'shadow.js'
        data = 'const shadowCapture = '+json.dumps(demo,separators=(',',':'))+';\n'
        if write:
            path.write_text(data)
        require(path.read_text()==data,'stale demo')
        sweep(binary)


if __name__=='__main__':
    main('--write' in sys.argv)
