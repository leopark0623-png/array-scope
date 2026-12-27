"""Find the earliest safe release of a finite peer burst on a shared port."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from itertools import product
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from examples.service_search import (BINARY, REQUESTS, RESPONSES, SHAPES, baseline,
                                     decode, pack, require, setting)
from verify.coupled import measure
from verify.shared_deadline import finish
from verify.trace_budget import account

MASKS = ('101', '1010')
LIMIT = 147
ARRIVALS = range(55)
DATA = ROOT/'examples/deadline_shared-data.js'


def admission(rows, arrival, limit=LIMIT):
    """Select before learning the sink phase or reset history."""
    if type(arrival) is not int or not 0 <= arrival < len(rows) or type(limit) is not int or limit < 1:
        raise ValueError('invalid arrival or deadline')
    return next((s for s in range(arrival,len(rows)) if rows[s]['joint'] <= limit), None)


def query(start, masks=MASKS):
    if type(start) is not int or start not in ARRIVALS:
        raise ValueError('invalid start')
    return windows(start,masks,depth=1)


def pattern(depth, delays):
    if delays is None:
        return ()
    if (depth!=2 or type(delays) is not tuple or len(delays)!=8
            or any(type(d) is not int or d not in (5,6) for d in delays)):
        raise ValueError('expected two slots and eight five- or six-clock delays')
    return ('ordered',delays)


def windows(start, masks, *, depth, delays=None, pause=None, duration=1, output=False, second=None):
    if type(depth) is not int or depth not in (1,2):
        raise ValueError('invalid peer depth')
    if type(start) is not int or not 0 <= start <= 512:
        raise ValueError('invalid start')
    suffix = (' '+''.join(map(str,delays))) if pattern(depth,delays) else ''
    mode = '--jitter' if suffix else ('--shared' if depth==1 else '--paired')
    if type(output) is not bool or type(duration) is not int or not 1<=duration<=3:
        raise ValueError('invalid output or duration')
    if second is not None and (type(second) is not tuple or len(second)!=2 or
            any(type(x) is not int for x in second) or type(pause) is not int or
            not 0<=pause<second[0]<8 or not 1<=second[1]<=3-duration):
        raise ValueError('invalid second hold')
    if pause is None and (output or duration!=1):
        raise ValueError('explicit pause position required')
    if pause is not None:
        if not suffix or type(pause) is not int or not -1<=pause<=7:
            raise ValueError('invalid stall position')
        mode = '--stall'
        suffix += ' '+str(pause)
        if output or duration!=1 or second is not None:
            mode = '--burst'
            suffix += f' {duration} {int(output)}'
            if second is not None:
                mode = '--split'
                suffix += f' {second[0]} {second[1]}'
    words = [pack(shape,i==7) for i,shape in enumerate(SHAPES)]
    lines = [' '.join(map(str,words))]
    for phase in range(5):
        cfg = setting((2,'Head',*masks),phase)
        lines.append(' '.join(map(str,(2,1,*cfg.service,phase,start)))+suffix)
    result = subprocess.run([BINARY,mode],input='\n'.join(lines)+'\n',text=True,
                            capture_output=True,check=True)
    return result.stdout.splitlines()


def replay(src, start, phase, edges, masks=MASKS, *, depth=1, delays=None, ready="1", output=False, stretch=False, onset=None):
    if type(depth) is not int or depth not in (1,2):
        raise ValueError('invalid peer depth')
    window = () if depth==1 else (2,ready)
    order = pattern(depth,delays)
    if type(output) is not bool or (output and not order):
        raise ValueError('output buffer requires explicit ordered delays')
    if output:
        order += ('buffer',)
    latency = delays[0] if order else 5
    cfg = replace(setting((2,'Head',*masks),phase),resets=edges,
                  peer=('rr',8,start,latency,0,*window,*order))
    if onset is not None and (stretch or type(onset) is not int or not 1 <= onset <= 254):
        raise ValueError('expected one inserted low edge')
    if stretch or onset is not None:
        cut = 41 if stretch else onset
        # Explicit bits for the full run, including the inserted low edge.
        bits = cfg.ready * 52
        cfg = replace(cfg, ready=bits[:cut]+'0'+bits[cut:255])
        job = measure(*src,cfg,binary=ROOT/'build/long-trace')
        require(len(job['coupled']) <= len(cfg.ready),'finite stimulus exhausted')
    else:
        job = measure(*src,cfg)
    info = account(job,cfg)
    grants, returns, collisions = [], [], [[],[]]
    for t,(r,s,p) in enumerate(zip(job['coupled'],job['service'],job['peer'],strict=True)):
        if p[1]:
            grants.append(t)
        if p[3]:
            returns.append(t)
        for ch,(waiting,offered,won) in enumerate(((s[3],p[0],p[1]),(s[4],p[2],p[3]))):
            mask = masks[ch]
            if waiting and offered>=0 and mask[t%len(mask)]=='1':
                collisions[ch].append([t,'peer' if won else 'trace'])
    require(len(grants)==len(returns)==8, 'incomplete burst')
    accepted = ([t for t,v in enumerate(job['peer_sink']) if v[2]] if depth==2 else returns)
    require(len(accepted)==8,'incomplete sink')
    extra = {}
    if ready!='1':
        extra = dict(accepted=accepted,held=[t for t,v in enumerate(job['peer_sink'])
                                             if v[0]>=0 and not v[2]])
    return dict(**extra,matrix=info['publish'],joint=info['joint'],peer=accepted[-1]+1,
                grants=grants,returns=returns,deliveries=info['delivered'],
                stale=info['stale'],collisions=collisions)


def summarize(src, start, masks=MASKS):
    phases = []
    runs = checked = late = 0
    for phase,line in zip(range(5),query(start,masks),strict=True):
        raw,peer = line.split('|')
        times = dict(decode(raw))
        runs += len(times)
        late += sum(t>LIMIT for t in times.values())
        worst = max(times,key=times.get)
        end,a,b = map(int,peer.split())
        edges = tuple(t for t in (a,b) if t!=-1)
        require(edges in times and 0 < end <= times[edges], 'invalid peer witness')
        for resets in sorted({(),worst,edges}):
            sample = replay(src,start,phase,resets,masks)
            require(sample['joint']==times[resets], 'joint mismatch')
            require(sample['peer']<=end and (resets!=edges or sample['peer']==end),
                    'peer mismatch')
            checked += 1
        phases.append(dict(joint=times[worst],edges=list(worst),peer=end,peerEdges=list(edges)))
    j = max(range(5),key=lambda p:phases[p]['joint'])
    k = max(range(5),key=lambda p:phases[p]['peer'])
    return dict(joint=phases[j]['joint'],phase=j,edges=phases[j]['edges'],
                peer=phases[k]['peer'],peerPhase=k,peerEdges=phases[k]['peerEdges'],
                late=late,runs=runs,checked=checked)


def audit(case):
    start,masks = case
    count = 0
    for phase,line in zip(range(5),query(start,masks),strict=True):
        raw,peer = line.split('|')
        peak = 0
        for edges,expected in decode(raw):
            joint,end = finish(start,phase,edges,masks)
            if joint!=expected:
                raise ValueError((case,phase,edges,joint,expected))
            peak = max(peak,end)
            count += 1
        require(peak==int(peer.split()[0]),'wrong peak peer time')
    return count


def sweep():
    src = baseline()
    rows = [summarize(src,s) for s in ARRIVALS]
    alternatives = {q+'/'+r: (rows[30] if (q,r)==MASKS else summarize(src,30,(q,r)))
                    for q,r in product(REQUESTS,RESPONSES)}
    samples = rows + [v for k,v in alternatives.items() if k!='/'.join(MASKS)]
    print(sum(v['runs'] for v in samples),'reader runs,',
          sum(v['checked'] for v in samples),'full replays')
    starts = [admission(rows,t) for t in ARRIVALS]
    require(None not in starts,'unserved arrival')
    print('Best at 30',min(v['joint'] for v in alternatives.values()))
    for name,choices in [('Immediate',ARRIVALS),('Deferred',starts)]:
        print(name,'worst joint',max(rows[s]['joint'] for s in choices),
              'max deferral',max(s-t for t,s in enumerate(choices)),
              'max peer time from arrival',max(rows[s]['peer']-t for t,s in enumerate(choices)))
    return dict(rows=rows,starts=starts,at30={k:v['joint'] for k,v in alternatives.items()})


if __name__=='__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    group = cli.add_mutually_exclusive_group()
    group.add_argument('--write',action='store_true')
    group.add_argument('--replay',nargs='+',type=int,metavar='N',
                       help='start, phase and up to two increasing reader reset edges')
    group.add_argument('--audit',type=int,choices=range(1,9),help='workers for independent timing checks')
    args = cli.parse_args()
    if args.audit:
        cases = [(s,MASKS) for s in ARRIVALS]
        cases.extend((30,m) for m in product(REQUESTS,RESPONSES) if m!=MASKS)
        with ProcessPoolExecutor(max_workers=args.audit) as pool:
            print(sum(pool.map(audit,cases)),'independent finish checks')
        sys.exit(0)
    if args.replay:
        if len(args.replay)<2:
            cli.error('missing phase')
        start,phase,*edges = args.replay
        if (start not in ARRIVALS or phase not in range(5) or len(edges)>2
                or sorted(set(edges))!=edges or any(t<0 or t>=1000 for t in edges)):
            cli.error('invalid replay')
        run = replay(baseline(),start,phase,tuple(edges))
        if edges and edges[-1]>=run['joint']:
            cli.error('reset after completion')
        print(json.dumps(run,indent=2))
    else:
        data = 'const sharedDeadlineData = '+json.dumps(sweep(),separators=(',',':'))+';\n'
        if args.write:
            DATA.write_text(data,encoding='utf8')
        require(DATA.read_text(encoding='utf8')==data,'stale shared deadline data')
