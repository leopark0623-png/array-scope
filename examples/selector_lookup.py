"""Compare retiming, reusing a graph and searching one graph for two timings."""
from collections import Counter
from dataclasses import replace
from itertools import product
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from dag_plan import candidates, frontier
from examples.dag_check import exhaustive
from examples.plan_check import PROFILES, observe, require, stimulus
from examples.input_watch import EXE, encode


def reject(d,k,p,bits,prefix):
    args = [EXE,*'--resume 1 --trace 1 --order snake --banks 2 --bandwidth 2 --copy-width 2'.split(),
            '--size',str(d),'--response',p.mode,'--response-ready',p.response,
            '--reset-at','0','--return-path','tagged' if p.mode=='elastic' else 'drain',
            '--latency',','.join(map(str,p.latency)),'--check-inputs','3','--replace','1',
            '--read-ready',p.read,'--write-ready',p.write,'--commit-ready',p.commit,
            '--stalls',str(int(p.stalls)),'--launch-dag',bits,'--lookup-gap','1','--decision-delay','1']
    data = ''.join(encode(*stimulus(d,k,-1,a)) for a in ('row','coded'))
    result = subprocess.run(args,input=data,text=True,capture_output=True,timeout=10)
    message = f'DAG rejected observed history {prefix} at clock {2*len(prefix)-1}'
    require(result.returncode==2 and not result.stdout and message in result.stderr,
            'wrong failure '+result.stderr)


def inspect(d,k,p,stats):
    # Run fixed jobs once for each possible idle duration. Derive each
    # observation history by subsampling the longest actual C++ prefix.
    phases = [replace(p,response=p.response[i:]+p.response[:i]) for i in range(len(p.response))]
    costs, streams = {}, []
    for i,q in enumerate(phases):
        for length in (0,1,2,3,5):
            for name in ('row','column'):
                seen = []
                costs[i,length,name[0].upper()] = observe(d,k,q,name,samples=length,
                                                         decision_delay=1,recorded=seen)
                stats['fixed'] += 1
        streams.append(''.join(seen))
    spans = [[0,1,2,3],[0,1,3,5]]
    def search(gaps):
        histories, rows = [], []
        for g in gaps:
            for i,s in enumerate(streams):
                histories.append(s[::g+1][:3])
                rows.append([[costs[i,n,a][0] for a in 'RC'] for n in spans[g]])
        tables,count = exhaustive(histories,rows)
        choices = list(candidates(d,k,p,gaps=gaps))
        require(len(choices)==count,'missing candidates')
        stats['policies'] += count
        plans = frontier(choices)
        for cap in range(2,57):
            oracle = min(v for b,v in tables[1].items() if b<=cap)
            require(min(x.worst for x,r in plans if r.size<=cap)==oracle,'cost mismatch')
        return plans[-1]

    def replay(plan,g,allow_error=False):
        choice,rom = plan
        runs = []
        for i,q in enumerate(phases):
            h = streams[i][::g+1][:3]
            prefix,code = next((u,a) for u,a in choice.tree.terminals() if h.startswith(u))
            if code=='!':
                require(allow_error and g==1,'unexpected rejection')
                reject(d,k,q,rom.bits,prefix)
                stats['rejected'] += 1
                runs.append([prefix,code,None])
                continue
            seen = []
            actual = observe(d,k,q,'row' if code=='R' else 'column',samples=len(prefix),
                             recorded=seen,program=rom.bits,rom='dag',gap=g,decision_delay=1)
            stats['accepted'] += 1
            require(''.join(seen)==prefix and actual==costs[i,spans[g][len(prefix)],code],
                    'timeline diverged from fixed control')
            runs.append([prefix,code,actual[0]])
        bound = None if any(r[1]=='!' for r in runs) else max(r[2] for r in runs)
        return dict(bits=rom.bits,runs=runs,bound=bound,gap=g)

    fast, slow, both = [search(gaps) for gaps in ((0,),(1,),(0,1))]
    a,b,c,u,v = (replay(fast,0),replay(fast,1,True),replay(slow,1),
                 replay(both,0),replay(both,1))
    joint = max(u['bound'],v['bound'])
    require([a['bound'],c['bound'],joint]==[x.worst for x,_ in (fast,slow,both)],'bad bound')
    stats['groups'] += 1
    stats['joint_cost'] += joint>max(a['bound'],c['bound'])
    stats['slower'] += c['bound']>a['bound']
    stats['faster'] += c['bound']<a['bound']
    if b['bound'] is None:
        stats['reject_groups'] += 1
    else:
        require(b['bound']>=c['bound'],'reused policy beats optimum')
        stats['reuse_cost'] += b['bound']>c['bound']
    return dict(d=d,k=k,mask=p.response,streams=streams,plans=[a,b,c,u,v])


def sweep():
    stats, cases = Counter(), []
    for d,k,i in product(range(2,7),range(1,7),range(4)):
        case = inspect(d,k,PROFILES[i],stats)
        cases.append(case)
    return stats,cases


if __name__=='__main__':
    stats,cases = sweep()
    require(dict(stats)==dict(fixed=4800,policies=103680,accepted=2376,groups=120,
                              joint_cost=9,slower=24,faster=0,reuse_cost=14,
                              rejected=24,reject_groups=11),'lookup totals changed '+str(stats))
    print(dict(stats),flush=True)
    page = ROOT/'selector-lookup.html'
    before,after = page.read_text().split('const cases=')
    generated = before+'const cases='+json.dumps(cases,separators=(',',':'))+';'+after.split(';',1)[1]
    if sys.argv[1:]==['--write']:
        page.write_text(generated)
    else:
        require(len(sys.argv)==1 and page.read_text()==generated,'stale lookup example')
