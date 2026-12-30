"""Replay two cancelled bank grants and compare two admission rules."""
import argparse
from collections import Counter
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from verify.phase_learning import Adaptive, Hypotheses, planned_grants
from examples.retirement import SIGNED, MASKS, SPARSE
from examples.response_restart import (DEMO, EXE, arguments, audit, calendar, encode,
                                       idle, offers, pattern, plan, require, reservation)


PORTS = ('10','001','01')  # read, write, commit at local clock zero


def window(job, width, mask, latency, cut, mode, ports=PORTS):
    """Predict the second reset window without using a DUT event."""
    rows, _, old = plan(job,width,mask,latency,'tagged',cut,mode,ports)
    first = next(e['cycle'] for e in rows[cut+1:] if e.get('grants'))
    last = next(e['cycle'] for e in rows[cut+1:] if e.get('response',{}).get('ready'))
    return rows,old,first,last


def predict(job, width, mask, latency, cut, second, rule, mode, registered=False, avoid=None, waits=None, learner=None, motion=None, setup=0, ports=PORTS):
    rows,old,live,last = window(job,width,mask,latency,cut,mode,ports)
    require(live<second<=last, 'outside second window')
    rows = rows[:second]
    left = [live]
    if not any(e.get('stale',{}).get('ready') for e in rows):
        left.append(old)
    left.sort(key=lambda i:(i+latency[i%len(latency)],i))
    rows.append(idle(second,'reset',2))
    require(type(setup) is int and 0<=setup<=256,'invalid setup')
    rows.extend(idle(t,'phase_setup',3) for t in range(second+1,second+1+setup))
    # Shift only the gate start. Reservations still begin on the
    # first clock following reset, even if setup outlasts both drops.
    for t,phase,_,_,_,valid,_,read,ready in offers(width,(ports[0],mask),DEMO,job,second+setup):
        if valid:
            break
        row = idle(t,phase,3)
        if read is not None:
            row['sample_read'] = bool(read)
        if ready is not None:
            row['sample_ready'] = bool(ready)
        rows.append(row)
    origin = len(rows)
    # Reserve in due order. While both slots are occupied no third
    # generation grant can compete with the first reservation.
    link = dict(policy='drain' if rule=='all' else 'tagged',latency=latency)
    start = second+1
    for i in left:
        old_slot = reservation(link,mask,i,start,origin=origin)
        old_slot['admit'] = start-1-origin
        start = origin+old_slot['release']+1
    if registered:
        # The packet calendar gives absolute discard times relative to
        # origin. Delay only the transition from blocked to eligible.
        if rule=='all':
            old_slot['admit'] = old_slot['release']+1
            old_slot['policy'] = 'tagged'
        elif len(left)==2:
            old_slot['admit'] += 1
    if motion is not None:
        change,delta = motion
        require(change>second and delta in (-1,1) and len(latency)==64 and rule=='all',
                'invalid motion')
        old_slot.update(motion=motion,origin=origin)
    if avoid is not None:
        require(type(avoid) is int and 0<=avoid<64 and len(latency)==64 and
                rule=='all' and mode=='elastic', 'invalid avoidance policy')
        old_slot.update(forbidden=(avoid-origin)%64, origin=origin, waits=waits, learner=learner)
    c,_,body = calendar(job,origin,3,2,'snake',2,width,0,0,*ports,
                        banks=4,copy_width=2,response=mode,response_ready=mask,link=old_slot)
    rows.extend(body)
    return rows,c,[old,live]


def check(run, job, width, mask, latency, cut, second, rule, mode, registered=False, avoid=None,
          sensor=None, delayed=0, motion=None, recovery=None, probe=0, setup=0, ports=PORTS):
    if setup:
        require(type(run.get('phase_setup')) is int and run['phase_setup']==setup,
                'wrong setup time')
    else:
        require('phase_setup' not in run,'unexpected setup')
    require(('registered_free' in run)==registered, 'slot timing mode')
    waits = []
    if probe in ('adaptive','guarded','progress'):
        total = planned_grants(job) if probe=='progress' else None
        learner = Adaptive(avoid,sensor,delayed,mask,recovery,registered,probe!='adaptive',total)
    else:
        learner = Hypotheses(avoid,sensor,delayed,mask,recovery,probe) if sensor else None
    require('latency_step2' not in run,'unexpected second step')
    if motion is not None:
        change,delta = motion
        require(run.get('latency_step')==dict(clock=change,shift=(-delta)%64),'wrong motion')
    else:
        require('latency_step' not in run,'unexpected motion')
    rows,c,issues = predict(job,width,mask,latency,cut,second,rule,mode,registered,avoid,waits,learner,motion,setup,ports)
    if recovery is not None:
        require(learner and motion and run.get('phase_recovery')==recovery and
                run.get('conflicts')==learner.conflicts and all(type(t) is int for t in run['conflicts']),
                'wrong conflict record')
    else:
        require('phase_recovery' not in run and 'conflicts' not in run,'unexpected recovery')
    if probe:
        record = run.get('probe_wait')
        require(learner is not None,'missing probe learner')
        expected = dict(ordinal=probe,clock=learner.probe_clock())
        if probe in ('adaptive','guarded','progress'):
            expected = dict(policy=probe,clock=learner.probe_clock(),
                            decision=learner.chances[0] if learner.chances else -1)
        if probe=='progress':
            require(total==len(learner.pairs),'wrong planned count')
            expected.update(planned=total,prior=learner.prior,bucket=learner.bucket)
        require(record==expected and all(type(record[k]) is type(v) for k,v in expected.items()),
                'wrong probe record')
        t = record['clock']
        require(t==-1 or (0<=t<len(rows) and rows[t].get('grants') and t not in waits),
                'probe must issue a packet')
    else:
        require('probe_wait' not in run,'unexpected probe')
    if learner:
        record = run.get('learning')
        require(record==dict(sensor=sensor,delay=delayed,masks=learner.history) and
                type(record['delay']) is int and all(type(v) is int for v in record['masks']),
                'wrong learning history')
    else:
        require('learning' not in run and not delayed,'unexpected learner')
    if avoid is None:
        require('avoid_phase' not in run and 'deferred_issues' not in run,'unexpected avoidance')
    else:
        # A delayed update can block consecutive edges. Derive real
        # opportunities from the ungated admission tests in the calendar.
        require(type(run.get('avoid_phase')) is int and run['avoid_phase']==avoid,
                'wrong avoidance phase')
        require(isinstance(run.get('deferred_issues'),list) and
                all(type(t) is int for t in run['deferred_issues']) and
                run['deferred_issues']==waits, 'wrong deferred issues')
    require(run['response_resets']==[cut,second] and run['aborted_issues']==issues and
            run['refill_after']==rule and run['return_path']['latency']==latency and
            run['responses']['mask']==mask and run['responses']['mode']==mode,'configuration')
    # The port audit reconstructs every obsolete offer from the grant ledger.
    audit(run,run['responses'])
    require(len(run['trace'])==len(rows),('length',len(run['trace']),len(rows)))
    for t,(got,want) in enumerate(zip(run['trace'],rows)):
        if t>second:
            got = {k:v for k,v in got.items() if k!='stale'}
        require(got==want,('clock',t,got,want))
    a,b = job
    left,right = min(2,len(a))*len(b),min(2,len(b[0]))*len(b)
    require(run['panel_resets']==[dict(cycle=t,generation=i,a_bytes=left,b_bytes=right)
            for i,t in enumerate([cut,second],1)] and
            run['discarded_input_bytes']==2*(left+right),'panel accounting')
    reads = sum(len(e['data'])//2 for e in rows if e['ready'] and e['panel'] in ('A','B'))
    require(run['stats']['resets']==3 and run['stats']['read_bytes']==reads,'read accounting')
    require(run['transaction']==dict(generation=3,commit_ready=ports[2],commit_cycle=len(rows)-1,
            discarded_bytes=0,committed_bytes=4*len(a)*len(b[0])) and run['c']==c,'publication')
    watch = run['input_watch']
    require(not any(watch[k] for k in ('bad_lanes','source_errors','data_errors','lane_errors'))
            and watch['advances']==sum(e['phase']=='mac' for e in rows),'lane identity')


def command(width, mask, latency, cut, second, rule, exe=EXE, mode='elastic'):
    return arguments(width,mask,latency,'tagged',cut,exe,mode)[:-2]+[
        '--response-resets',f'{cut},{second}','--refill-after',rule,'--trace-retirement','1']


def replay(mask, latency, cut, second, rule, job=SIGNED, width=4, exe=EXE, mode='elastic', registered=False, avoid=None,
          sensor=None, delayed=0, motion=None, recovery=None, probe=0, setup=0, ports=PORTS):
    cmd = command(width,mask,latency,cut,second,rule,exe,mode)
    read,write,commit = ports
    for option,bits in [('--read-ready',read),('--write-ready',write),('--commit-ready',commit)]:
        cmd[cmd.index(option)+1] = bits
    if setup:
        cmd += ['--phase-setup',str(setup)]
    if motion is not None:
        change,delta = motion
        cmd += ['--latency-step',f'{change},{(-delta)%64}']
    if recovery is not None:
        cmd += ['--phase-recovery',recovery]
    if probe:
        cmd += ['--probe-wait',str(probe)]
    if registered:
        cmd += ['--register-free','1']
    if avoid is not None:
        cmd += ['--avoid-phase',str(avoid)]
    if sensor:
        cmd += ['--learn-phase',sensor,'--learn-delay',str(delayed)]
    run = json.loads(subprocess.check_output(cmd,input=encode(*job)*2,text=True,timeout=10))
    check(run,job,width,mask,latency,cut,second,rule,mode,registered,avoid,sensor,delayed,motion,recovery,probe,setup,ports)
    return run


def record(run):
    link = run['return_path']
    trace = run['trace']
    drops = link['drops'][:]
    quiet = run['retirement']['quiet_cycle']
    if link['outstanding']>=0:
        drops.append([link['outstanding'],quiet])
    return dict(drops=drops,grant=next(e['cycle'] for e in trace if e.get('grants')
                and e['generation']==3),commit=run['transaction']['commit_cycle'],
                quiet=quiet,peak=link['peak'],value=run['c'][0][0])


def pair(mask, lag, second, exe=EXE):
    issue,latency = pattern(4,mask,lag,SIGNED)
    return {rule:record(replay(mask,latency,issue+1,second,rule,exe=exe))
            for rule in ('first','all')}


def sweep(exe=EXE):
    windows,changes = Counter(),Counter()
    best,worst = (0,None),(0,None)
    for mask in MASKS:
        for lag in range(1,65):
            issue,latency = pattern(4,mask,lag,SIGNED)
            rows,_,live,last = window(SIGNED,4,mask,latency,issue+1,'elastic')
            drop = next((e['cycle'] for e in rows if e.get('stale',{}).get('ready')),len(rows))
            for t in range(live+1,last+1):
                windows['same' if t==drop else 'before' if t<drop else 'after']+=1
                data = pair(mask,lag,t,exe)
                delta = data['all']['commit']-data['first']['commit']
                changes['earlier' if delta>0 else 'later' if delta<0 else 'same']+=1
                if delta>best[0]:
                    best = delta,(mask,lag,t,data)
                if delta<worst[0]:
                    worst = delta,(mask,lag,t,data)
    print(sum(windows.values()),'paired reset windows',dict(windows))
    print('First-slot commit compared with full drain',dict(changes))
    print('Maximum saving',best,'minimum saving',worst)
    require(windows==dict(before=423,same=26,after=977),'window coverage')
    return changes



def capture(mask, lag, second, slow, exe):
    issue,latency = pattern(4,mask,lag,SIGNED)
    if slow:
        latency[29] = 64
    result = {}
    for rule in ('first','all'):
        run = replay(mask,latency,issue+1,second,rule,exe=exe)
        take = next(e['cycle'] for e in run['trace'] if e.get('response',{}).get('ready'))
        result[rule] = dict(**record(run),take=take)
    return dict(issues=run['aborted_issues'],cuts=run['response_resets'],**result)


def examples(exe=EXE):
    data = {key:[capture('1',lag,20,slow,exe) for lag in range(1,65)]
            for key,slow in (('normal',False),('slow',True))}
    data['collision'] = [capture(SPARSE,lag,second,False,exe)
                         for lag,second in [(13,24),(13,25),(14,24)]]
    return data


def chart(data):
    """Signed savings in commit clocks under two periodic latency tables."""
    out = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 940 430" role="img">',
           '<title>When should the next grant issue?</title>',
           '<desc>Positive savings favor the first free slot. A slow phase at 29 can reverse the choice.</desc>',
           '<rect width="940" height="430" rx="14" fill="#112b38"/>',
           '<g font-family="sans-serif" fill="#effaf6" font-size="16">',
           '<text x="44" y="45" font-size="26" font-weight="bold">Commit clocks saved by reusing the first free slot</text>',
           '<text x="44" y="77" fill="#72dfc4">Phase 29 takes 1 clock</text>',
           '<text x="320" y="77" fill="#ffb779">Phase 29 takes 64 clocks</text>',
           '<text x="892" y="77" text-anchor="end">Resets at 10 and 20</text>']
    for delta in [-64,-32,0,32,64,96]:
        y = 240-1.25*delta
        color = '#afc2ca' if delta==0 else '#31515e'
        out.append(f'<path d="M88 {y}H863" stroke="{color}"/>')
        out.append(f'<text x="74" y="{y+5}" text-anchor="end">{delta}</text>')
    for lag in [1,10,20,30,40,50,60,64]:
        out.append(f'<text x="{92+12*(lag-1)}" y="354" text-anchor="middle">{lag}</text>')
    for key,color,dx in [('normal','#72dfc4',-3),('slow','#ffb779',3)]:
        for i,pair_data in enumerate(data[key]):
            delta = pair_data['all']['commit']-pair_data['first']['commit']
            if delta:
                x = 92+12*i+dx
                out.append(f'<path d="M{x} 240v{-1.25*delta}" stroke="{color}" stroke-width="5"/>')
                if i in (20,63) and (i==63 or key=='slow'):
                    y = 240-1.25*delta
                    out.append(f'<text x="{x+8 if delta>0 else x-43}" y="{y+5}" fill="{color}">{delta:+d}</text>')
    out.extend(['<text x="472" y="386" text-anchor="middle">Latency at phase 9 (clocks)</text>',
                '<text x="472" y="414" text-anchor="middle" fill="#b2d2da">Synthetic signed INT8 product · READY always high · Two reply slots in both policies</text>',
                '</g></svg>'])
    return '\n'.join(out)+'\n'


def check_demo(exe):
    data = examples(exe)
    for key in ('normal','slow'):
        deltas = [p['all']['commit']-p['first']['commit'] for p in data[key]]
        print(key,'earlier / equal / later',sum(v>0 for v in deltas),deltas.count(0),
              sum(v<0 for v in deltas),'range',min(deltas),max(deltas))
    page = (ROOT/'double-reset.html').read_text()
    require(json.loads(page.split('id="records">',1)[1].split('</script>',1)[0])==data,
            'stale replay')
    require((ROOT/'examples/double-reset.svg').read_text()==chart(data),'stale chart')
    print('131 paired records and chart matched')


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--exe',default=EXE)
    parser.add_argument('--mask',choices=(*MASKS[:-1],'sparse'),default='sparse')
    parser.add_argument('--lag',type=int,choices=range(1,65),metavar='1..64',default=13)
    parser.add_argument('--second',type=int,default=24)
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--sweep',action='store_true')
    group.add_argument('--check-demo',action='store_true')
    group.add_argument('--slow',action='store_true',help='set phase 29 latency to 64 clocks')
    args = parser.parse_args()
    mask = SPARSE if args.mask=='sparse' else args.mask
    if args.check_demo:
        check_demo(args.exe)
    elif args.sweep:
        sweep(args.exe)
    else:
        issue,latency = pattern(4,mask,args.lag,SIGNED)
        _,_,grant,take = window(SIGNED,4,mask,latency,issue+1,'elastic')
        if not grant<args.second<=take:
            parser.error(f'choose --second in {grant+1}..{take}')
        print(json.dumps(capture(mask,args.lag,args.second,args.slow,args.exe),indent=2))
