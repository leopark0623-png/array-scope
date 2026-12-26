"""Check autonomous spill arrivals against sorted issue dates and enabled-edge retirement."""
from verify.coupled import BINARY,verify
from verify.diagnose import diagnose,require
from verify.handoff import make_plan
from verify.posted import spill_delay
from verify.split_k import expected,run


def check(job,args,opts,cfg,capacity):
    # The coupled checker below independently constrains every enable from
    # installation offers, buffer capacity and the trace-reader ledger.
    trace = job['coupled']
    require(all(isinstance(r,list) and len(r)==22 for r in trace),'invalid trace')
    enabled = [t for t,r in enumerate(trace) if r[19]]
    require(len(enabled)==job['cycles'] and enabled,'missing producer edges')
    ref = expected(*args,**opts,enabled=enabled)
    plan = make_plan(args,opts)
    installs = []
    deadlines = []
    generation = rank = 0
    _,slots,delays,_ = opts['posted']
    for t,event in enumerate(ref['events']):
        op = event[0]
        if op=='X':
            generation += 1
            rank = 0
        if op=='I':
            item = plan['jobs'][generation]
            fields = len(item['a']),len(item['b']),len(item['b'][0]),item['depth']
            installs.append((t,fields))
        if op in ('W','R') and event[4]:
            tag = len(deadlines)
            delay = spill_delay(delays,tag,generation,op,rank)
            deadlines.append((enabled[t]+delay,tag))
        if op in ('W','R','Y','K') and event[4]:
            rank += 1
    require(len(installs)==len(plan['jobs']),'skipped installation')
    verify(job,ref,cfg,installs=installs)
    result = diagnose(job,slots,'both',plan,require_data=True)
    require('healthy' in result['candidates'],'invalid producer state')

    # One physical transfer per elapsed clock. Positive latency means no
    # future issue can preempt a deadline that has already been served.
    arrivals = []
    free = 0
    for due,tag in sorted(deadlines):
        arrival = max(free,due)
        arrivals.append([arrival,tag])
        free = arrival+1
    require(all(len(r)==2 and all(type(x)==int for x in r) for r in job['arrivals'])
            and arrivals==job['arrivals'],'incorrect spill arrival')
    require(len(arrivals)==len(ref['returns']),'unretired spill')
    # A response occupies space on [arrival, consumption). Range updates
    # handle a simultaneous pop and push without a transient double count.
    delta = [0]*job['publication_clocks']
    for (arrival,tag),(local,retired,*_) in zip(arrivals,ref['returns'],strict=True):
        require(tag==retired and arrival<=enabled[local],'wrong retirement order')
        delta[arrival] += 1
        delta[enabled[local]] -= 1
    backlog = job['backlog']
    require(len(backlog)==len(delta),'missing occupancy')
    fill = 0
    for t,(change,value) in enumerate(zip(delta,backlog,strict=True)):
        fill += change
        require(type(value)==int and value==fill and 0<=fill<=min(slots,capacity),
                f'clock {t} incorrect return occupancy')
    require(fill==0,'nonempty return buffer')


def simulate(args,opts,cfg,capacity,binary=BINARY):
    job = run(*args,**opts,observe='data',binary=binary,capture=cfg.prefix(),
              return_buffer=capacity)
    check(job,args,opts,cfg,capacity)
    return job
