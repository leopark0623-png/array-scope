"""Cross-check the corner planner with independent C++ traces."""
from collections import Counter
from itertools import product
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from corner_plan import Profile, rotations, minimax, estimate, worst_time
from verify.swap import sites, predict
from examples.corner import stimulus, execute, matmul, require


PROFILES = (
    Profile(),
    Profile('0001',(3,1,6),'serial',True,'101','01'),
    Profile('10001',(7,1,2,9),'elastic',True,'10','001','01'),
    Profile('0110',(1,8,2,5,3),'serial',False,'110','1001','0001'),
)


def observe(d,k,p,ext,*,samples=0,recorded=None,decision_delay=0,valid_only=False,
            program=None,detail=None,rom=False,gap=0,packet_log=None,latency_step=None,latency_step2=None,
            start_mask=None,read_bypass=False,registered=False):
    job = stimulus(d,k,-1,'row' if ext=='row' else 'coded')
    first,second = job,job
    if isinstance(gap,tuple):
        first_wait, second_wait = gap
        opts = ['--lookup-gaps',f'{first_wait},{second_wait}']
        reads = [1,2+first_wait,3+first_wait+second_wait][:samples]
    else:
        opts = ['--lookup-gap',str(gap)] if gap else []
        reads = list(range(1,1+samples*(gap+1),gap+1))
    elapsed = reads[-1] if reads else 0
    if latency_step is not None:
        opts.extend(['--latency-step',','.join(map(str,latency_step))])
    if latency_step2 is not None:
        opts.extend(['--latency-step2',','.join(map(str,latency_step2))])
    if program is not None:
        first,second = stimulus(d,k,-1,'row'),stimulus(d,k,-1,'coded')
        flag = {False: '--launch-tree', True: '--launch-rom',
                'dense': '--dense-rom', 'dag': '--launch-dag'}[rom]
        opts.extend([flag,program])
    elif start_mask is not None:
        opts.extend(['--start-mask',str(start_mask)])
    elif samples:
        opts.extend(['--sample-ready',str(samples)])
    if decision_delay:
        opts.extend(['--decision-delay',str(decision_delay)])
    if valid_only:
        opts.extend(['--valid-only','1'])
    if read_bypass:
        opts.extend(['--read-bypass','1'])
        if p.read[1]=='1':
            reads,elapsed,decision_delay = [],0,1
    if registered:
        opts.extend(['--register-read','1'])
        reads = [t+1 for t in reads]
        elapsed += 1
    run = execute(first,second,0,size=d,mode=p.mode,mask=p.response,watch=3,tap=False,
                  pattern=','.join(map(str,p.latency)),policy='tagged' if p.mode=='elastic' else 'drain',
                  extra=('--read-ready',p.read,'--write-ready',p.write,'--commit-ready',p.commit,
                         '--stalls',str(int(p.stalls)),*opts))
    if program is not None:
        require(run['launch_choice']==('R' if ext=='row' else 'C'),'wrong test selected')
    if start_mask is not None:
        require(run.get('start_mask')==start_mask and 'launch_choice' not in run,'wrong timing controller')
    if latency_step is not None:
        from verify.return_path import audit
        audit(run,run['responses'])
        require(run['latency_step']==dict(clock=latency_step[0],shift=latency_step[1]),
                'missing step in trace')
        second_step = None if latency_step2 is None else dict(clock=latency_step2[0],shift=latency_step2[1])
        require(run.get('latency_step2')==second_step,'wrong second step in trace')
    trace = run['trace']
    require(run['c']==matmul(*job) and run['input_watch']['bad_lanes']==0,'bad matrix or input')
    require(len(trace)==run['stats']['cycles'] and trace[-1]['phase']=='commit'
            and trace[-1]['ready'] and trace[0]['phase']=='reset','missing commit or reset')
    ends = [[None]*3 for _ in range(4)]
    grants,events = [],[]
    for t,e in enumerate(trace):
        require(t==e['cycle'],'bad time')
        if read_bypass and t==1:
            require(e.get('sample_read') is (p.read[1]=='1'),'wrong idle read pin')
        else:
            require('sample_read' not in e,'unexpected read sample')
        if 1<=t<=elapsed+decision_delay:
            phase = 'decide' if t>elapsed else 'lookup' if t not in reads else (
                'blind' if valid_only else 'sample')
            if registered and t==1:
                phase = 'read_sample'
            require(e['phase']==phase and not e['valid'] and not e['ready']
                    and not e.get('grants') and not e.get('response') and not e['data'],
                    'invalid pre-launch activity')
            if phase=='sample':
                bit = e['sample_ready']
                require(bit is (p.response[t%len(p.response)]=='1'),'wrong sample')
                if recorded is not None:
                    recorded.append(str(int(bit)))
            else:
                require('sample_ready' not in e,'leaked READY')
                if phase=='blind' and recorded is not None:
                    recorded.append('x')
            continue
        require('sample_ready' not in e and e['phase'] not in ('sample','blind','decide','lookup','read_sample'),
                'unexpected pre-launch event')
        if e['phase'] in ('reset','commit'):
            continue
        slot = {'load':0,'mac':1,'stall':1,'store':2}[e['phase']]
        ends[e['tile']][slot] = t+1
        if e.get('grants'):
            grants.append(t)
        response = e.get('response')
        if response and response['ready']:
            events.append(('packet',response['issued'],t))
        if e['phase']=='mac':
            events.append(('advance',e['tile'],e['step'],t))
    packets = len(grants)
    expected = []
    estimate(d,k,ext,p,events=expected,samples=elapsed,decision_delay=decision_delay,
             latency_step=latency_step,latency_step2=latency_step2)
    if detail is not None:
        detail.update(read=next(e['cycle'] for e in trace if e['phase']=='load' and e['ready']),
                      grant=grants[0],accept=events[0][-1])
    require(packets==run['responses']['packets'] and
            grants==[e[1] for e in expected if e[0]=='packet'],'incorrect issue history')
    require(events==expected,f'bad acceptance or advance at {d} {k} {ext} {p}')
    if packet_log is not None:
        packet_log.extend(event[1:] for event in events
                          if event[0]=='packet')
    return len(trace),packets,tuple(map(tuple,ends))


def check(d,k,p):
    phases = []
    for q,row,col in rotations(d,k,p):
        for name,cost in [('row',row),('column',col)]:
            actual = observe(d,k,q,name)
            require(cost==actual,f'{d} {k} {q} {name} predicted {cost}, observed {actual}')
        phases.append([q.response,row,col])
    return phases


def sweep():
    totals = Counter()
    captures = []
    for d,k,ext in product(range(2,7),range(1,7),('row','coded')):
        job = stimulus(d,k,-1,ext)
        for site in sites(job,d):
            _,delta = predict(job,d,site)
            require(delta,f'unobservable site {site}')
            totals['algebraic_sites'] += 1
    for d,k,profile in product(range(2,7),range(1,7),range(len(PROFILES))):
        p = PROFILES[profile]
        phases = check(d,k,p)
        costs = [(r.cycles,c.cycles) for _,r,c in phases]
        choice,risk_r,risk_c = minimax(costs)
        deadline,max_r,max_c = worst_time(costs)
        totals['conflicts'] += (risk_r-risk_c)*(max_r-max_c)<0
        totals['phase_zero'] += risk_r if costs[0][0]<costs[0][1] else risk_c
        totals['groups'] += 1
        totals['reversals'] += risk_r>0 and risk_c>0
        totals['fixed_row'] += risk_r
        totals['fixed_column'] += risk_c
        totals['planned'] += min(risk_r,risk_c)
        for _,r,c in phases:
            totals['pairs'] += 1
            delta = r.cycles-c.cycles
            totals['ties'] += delta==0
            totals['ambiguous'] += delta!=0 and r.packets==c.packets
            totals['wrong'] += delta*(r.packets-c.packets)<0
        if (d,k) in ((2,1),(2,2),(2,3),(3,3),(4,2),(5,4),(6,6)):
            captures.append(dict(d=d,k=k,profile=profile,phases=phases,
                                 choice=choice,row=risk_r,column=risk_c,
                                 deadline=deadline,maxRow=max_r,maxColumn=max_c))
    return dict(totals),captures


if __name__=='__main__':
    totals,captures = sweep()
    print(totals,flush=True)
    require(totals==dict(algebraic_sites=7502,groups=120,conflicts=13,phase_zero=651,reversals=56,fixed_row=1758,
                         fixed_column=795,planned=427,pairs=480,ties=44,ambiguous=277,wrong=19),
            'coverage changed')
    data = json.dumps(captures,separators=(',',':'),sort_keys=True)
    page = ROOT/'lane-watch.html'
    prefix,tail = page.read_text().split('const plans=')
    generated = prefix+'const plans='+data+';'+tail.split(';',1)[1]
    if sys.argv[1:]==['--write']:
        page.write_text(generated)
    else:
        require(len(sys.argv)==1 and generated==page.read_text(),'stale planner captures')
