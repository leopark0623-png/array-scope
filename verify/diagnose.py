"""Localize a guarded spill failure on an observed schedule, with an optional job plan."""
import argparse
import json
from pathlib import Path

from verify.recovery_history import history

SIGNALS = {'bus': (), 'slot': (2,), 'reset': (1,), 'both': (1,2)}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def integers(row):
    return isinstance(row,list) and all(type(x) is int for x in row)


def validate(job, slots, signals, plan=None):
    """Validate framing and reconstruct ownership independently of probe values."""
    require(type(slots) is int and 1 <= slots <= 32, 'invalid slots')
    require(signals in SIGNALS, 'unknown signals')
    require(isinstance(job,dict) and all(isinstance(job.get(k),list)
            for k in ('events','returns','c')) and isinstance(job.get('bytes'),dict)
            and all(type(job.get(k)) is int for k in ('cycles','completed','resets','stale')),
            'missing trace fields')
    events = job['events']
    require(events and len(events)==job['cycles'], 'full trace required')
    require(integers(job['c']) and job['c'], 'missing result')
    if plan is None:
        require(not {'commit','discarded_bytes','staging','peak_scratch'}.intersection(job),
                'replacement capture requires --plan')
    setup = isinstance(plan,dict) and 'descriptor' in plan
    if not setup:
        require(not {'descriptor_state','shadow_writes','descriptor_bytes','activations','aborted_bytes',
                     'fetch_peak','stale_fetch','setup_port'}.intersection(job),
                'expected descriptor plan')
    counts = dict(R=0,W=0,C=0)
    output = []
    samples = []
    held = None
    for t,e in enumerate(events):
        msg = f'clock {t} invalid event'
        require(isinstance(e,list) and e and isinstance(e[0],str) and len(e[0])==1,msg)
        op = e[0]
        if held and op!='X':
            require(e[:4]+e[5:]==held, f'clock {t} changed stalled request')
        held = None
        if op in 'GILOU':
            require(setup and len(e)==(11 if op=='G' else 7) and integers(e[1:]),msg)
            continue
        if op in 'QD':
            require(len(e)==11 and integers(e[1:10]) and integers(e[10]),msg)
            continue
        if op=='P':
            require(len(e)==8 and integers(e[1:3]+e[4:7]) and e[3] in ('A','B','-')
                    and e[7] in ('done','port','live','take','wait'),msg)
            continue
        if op=='V':
            require(plan is not None,'publication requires --plan')
        require(op in 'ABTMXWRKYHJZCV' and len(e)==7 and integers(e[1:]) and e[4] in (0,1),msg)
        if op=='X':
            require(e[1:]==[0,0,0,1,0,0],msg)
            samples.append(t)
            output.clear()
        if op in 'WRKYJC':
            require(e[3] in (4,8) and 0<=e[2]<256 and e[2]%2==0,msg)
        if op in 'KY':
            require(e[4]==1,msg)
        if op in counts:
            if not e[4]:
                held = e[:4]+e[5:]
                continue
            counts[op] += e[3]
            if op=='C':
                require(e[2]==len(output),msg)
                output.extend(e[5:5+e[3]//4])
    require(not held and output==job['c'] and events[-1][0] in (('V',) if plan is not None else ('C','Z')),
            'incomplete or inconsistent output')
    require(all(job['bytes'].get(k)==v for k,v in counts.items()),'incorrect traffic totals')
    last = -1
    for r in job['returns']:
        require(isinstance(r,list) and len(r)==7 and integers(r[:2]+r[3:])
                and r[2] in ('W','R') and last<r[0]<len(events),'invalid response')
        last = r[0]
        if r[2]=='W' and not r[4]:
            samples.append(last)
    spans = history(job)
    if plan is not None:
        from verify.handoff import audit
        audit(job,plan,slots,spans)
    if signals!='bus' or 'probes' in job:
        probes = job.get('probes')
        if signals in ('bus','reset') and isinstance(probes,list) and all(
                integers(r) and len(r)==2 for r in probes):
            require([r[0] for r in probes]==[t for t,e in enumerate(events) if e[0]=='X']
                    and all(r[1] in (0,1) for r in probes),'missing or malformed reset probes')
            return spans
        require(isinstance(probes,list) and all(integers(r) and len(r)==3 and r[1] in (0,1)
                and -1<=r[2]<job['completed'] for r in probes)
                and [r[0] for r in probes]==sorted(samples),'missing or malformed probes')
    return spans


def diagnose(job, slots, signals='bus', plan=None, persistent=False, require_shadow=False, require_data=False):
    """Compare no fault, one missed wait clear, or one suppressed upgrade.

    A state is (saved writer, wait bit). Merge identical states while retaining
    all compatible explanations. Only the healthy path may spawn a new fault.
    The optional persistent hypothesis omits every reset clear. It can
    coincide with a single miss, so preserve both explanations when needed.
    The healthy prediction runs separately until the first source mismatch.
    """
    spans = validate(job,slots,signals,plan)
    if require_data:
        require('descriptor_state' in job,'missing descriptor data probe')
    if require_shadow:
        require('shadow_writes' in job,'missing tagged shadow probe')
    events = job['events']
    issue = {start:tag for start,_,_,_,tag in spans}
    end = {tag:finish for _,finish,_,_,tag in spans}
    width = {tag:events[start][3] for start,_,_,_,tag in spans}
    returns = {r[0]:r for r in job['returns']}
    probes = {p[0]:p for p in job.get('probes',[])}
    latest, used = {}, set()
    waiting = None
    busy = 0
    healthy = (-1,0)
    states = {healthy:['healthy']}
    if persistent:
        states[healthy].append('never-clear-on-reset')
    first = {}
    for t,e in enumerate(events):
        op, pos = e[0], e[2]
        r = returns.get(t)
        tag = issue.get(t)
        if op!='X':
            require((op=='J')==(waiting is not None) and (op!='J' or
                    (e[5]==waiting and not e[4] and e[2:4]==events[starts_at][2:4])),
                    f'clock {t} incorrect blocking read')
        if tag is not None:
            require(busy<slots,f'clock {t} issue into full queue')
        busy += int(tag is not None)-int(r is not None)
        writer = latest.get(pos)
        if op in 'RKY':
            require(writer is not None and width[writer]==e[3],f'clock {t} missing or wrong-width writer')
            if end[writer]>=t:
                used.add(writer)

        def step(state, causes, predict=False):
            saved, wait = state
            if op in 'RKY':
                source = 'Y' if end[writer]>=t else 'K' if saved==writer else 'R'
                if op!=source:
                    if predict:
                        first['source'] = [t,source,op,writer]
                    return None
                if source=='K':
                    saved = -1

            choices = []
            if op=='X':
                if wait:
                    if 'healthy' in causes:
                        choices.append((-1,1,[f'miss-reset@{t}']))
                    if 'never-clear-on-reset' in causes:
                        choices.append((-1,1,['never-clear-on-reset']))
                        causes = [c for c in causes if c!='never-clear-on-reset']
                saved,wait = -1,0
            elif r and not r[4]:
                incoming = r[1]
                if r[2]=='R':
                    wait = 0
                elif incoming not in used:
                    if saved==-1:
                        saved = incoming
                    elif width[saved]<width[incoming] and not wait:
                        if 'healthy' in causes:
                            choices.append((saved,wait,[f'drop-upgrade@{t}']))
                        saved = incoming
            if causes or predict:
                choices.append((saved,wait,causes))
            for slot,bit,labels in choices:
                if t in probes and (signals!='reset' or op=='X'):
                    predicted = (t,bit,slot)
                    mismatch = False
                    for k in SIGNALS[signals]:
                        if predicted[k]!=probes[t][k]:
                            mismatch = True
                            if predict:
                                first.setdefault(('','wait','slot')[k],[t,predicted[k],probes[t][k]])
                    if mismatch and not predict:
                        continue
                # A grant allocates after this edge's sample.
                if tag is not None:
                    if busy==slots or (op=='W' and writer==slot):
                        slot = -1
                    if op=='R':
                        bit = 1
                if predict:
                    return slot,bit
                following.setdefault((slot,bit),[]).extend(labels)

        following = {}
        if healthy is not None:
            healthy = step(healthy,[],True)
        for state,causes in states.items():
            step(state,causes)
        states = following
        if op=='X':
            latest.clear()
            waiting = None
        elif op=='J' and end[waiting]==t:
            waiting = None
        if tag is not None:
            if op=='R':
                waiting,starts_at = tag,t
            else:
                latest[pos] = tag

    fits = sorted(label for group in states.values() for label in group)
    status = ('unexplained' if not fits else 'ambiguous' if len(fits)>1
              else 'consistent' if fits==['healthy'] else 'isolated')
    report = dict(status=status, candidates=fits, first=first)
    if plan is not None:
        merges = [0]
        for e in events:
            if e[0]=='X':
                merges.append(0)
            elif e[0]=='M':
                merges[-1] += 1
        report['publication'] = dict(owner=job['commit'][0],clock=job['commit'][1],
                                     discarded_bytes=job['discarded_bytes'],
                                     checked_merges_by_job=merges,
                                     stale_reads=[r[0] for r in job['returns'] if r[2]=='R' and r[4]])
        if 'descriptor' in plan:
            report['descriptor'] = dict(activations=[t for t,e in enumerate(events) if e[0]=='I'],
                                        aborted_bytes=job['aborted_bytes'],
                                        stale_replies=job.get('stale_fetch',0),
                                        data='checked' if 'descriptor_state' in job else 'unobserved',
                                        shadow='checked' if 'shadow_writes' in job else 'unobserved')
    return report


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('capture',type=Path)
    parser.add_argument('--slots',type=int,required=True)
    parser.add_argument('--signals',choices=SIGNALS,default='bus')
    parser.add_argument('--plan',type=Path,help='independent job inputs for --replace or --reshape')
    parser.add_argument('--persistent',action='store_true',help='also test omission of every wait clear on reset')
    parser.add_argument('--require-shadow',action='store_true',help='require the tagged write-enable probe')
    parser.add_argument('--require-data',action='store_true',help='require tagged descriptor data samples')
    args = parser.parse_args()
    try:
        workload = json.loads(args.plan.read_text()) if args.plan else None
        if args.plan and not isinstance(workload,dict):
            raise ValueError('expected a replacement plan object')
        capture = json.loads(args.capture.read_text())
        print(json.dumps(diagnose(capture,args.slots,args.signals,workload,
                                  args.persistent,args.require_shadow,args.require_data),indent=2))
    except (ValueError,OSError) as exc:
        parser.error(str(exc))
