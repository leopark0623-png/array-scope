"""Check autonomous spill arrivals against sorted issue dates and enabled-edge retirement."""
from verify.coupled import BINARY,verify
from verify.diagnose import diagnose,require
from verify.handoff import make_plan
from verify.posted import spill_delay
from verify.split_k import expected,run


def check(job,args,opts,cfg,capacity,reserve=None):
    # The coupled checker below independently constrains every enable from
    # installation offers, buffer capacity and the trace-reader ledger.
    trace = job['coupled']
    require(all(isinstance(r,list) and len(r)==22 for r in trace),'invalid trace')
    enabled = [t for t,r in enumerate(trace) if r[19]]
    require(len(enabled)==job['cycles'] and enabled,'missing producer edges')
    credits = None
    if reserve is not None:
        require(reserve in ('strict','recycle','split','bounded') and 1<=capacity<=32,'bad reservation')
        credits = (capacity,reserve)
    ref = expected(*args,**opts,enabled=enabled,credits=credits)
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
    if credits:
        if reserve in ('split','bounded'):
            from verify.split_reply import audit_split
            audit_split(job,capacity,slots,enabled,bounded=reserve=='bounded')
        else:
            audit_credits(job,capacity,reserve)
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
    by_id = {r[1]:r for r in ref['returns']}
    ordered = [by_id[tag] for _,tag in arrivals] if reserve=='bounded' else ref['returns']
    for (arrival,tag),(local,retired,*_) in zip(arrivals,ordered,strict=True):
        require(tag==retired and arrival<=enabled[local],'wrong retirement order')
        delta[arrival] += 1
        delta[enabled[local]] -= 1
    backlog = job['backlog']
    require(len(backlog)==len(delta),'missing occupancy')
    bound = slots if reserve in ('split','bounded') else min(slots,capacity)
    fill = 0
    for t,(change,value) in enumerate(zip(delta,backlog,strict=True)):
        fill += change
        require(type(value)==int and value==fill and 0<=fill<=bound,
                f'clock {t} incorrect return occupancy')
    require(fill==0,'nonempty return buffer')


def audit_credits(job,capacity,policy):
    """Conserve reservations from accepted requests and actual retirements."""
    receipts = {r[0]:r[1] for r in job['returns']}
    require(len(receipts)==len(job['returns']),'duplicate retirement edge')
    live = set()
    tag = 0
    for t,event in enumerate(job['events']):
        before = len(live)
        if t in receipts:
            require(receipts[t] in live and event[0]!='X',f'clock {t} unowned return')
            live.remove(receipts[t])
        used = before if policy=='strict' else len(live)
        if event[0]=='H' and event[5]==4:
            require(used==capacity and event[6]==before,f'clock {t} spurious credit wait')
        if event[0] in ('W','R'):
            require(used<capacity,f'clock {t} unreserved offer')
            if event[4]:
                live.add(tag)
                tag += 1
    require(not live and tag==job['completed'],'leaked reservation')


def simulate(args,opts,cfg,capacity,binary=BINARY,reserve=None):
    job = run(*args,**opts,observe='data',binary=binary,capture=cfg.prefix(),
              return_buffer=capacity,reserve=reserve,reader_tags=cfg.reader_tags,
              recovery=cfg.recovery,guard_until=cfg.guard_until,allow_edge=cfg.allow_edge,sink_bits=cfg.sink_bits,keep_head=cfg.keep_head,
              keep_slots=cfg.keep_slots,service=cfg.service,peer=cfg.peer)
    check(job,args,opts,cfg,capacity,reserve)
    return job
