"""Check a guarded job stream against an independently supplied workload."""
from verify.publication import publication
from verify.split_k import dimensions, schedule


def check_plan(plan, slots):
    if not isinstance(plan,dict) or set(plan)-{'descriptor'}!={
            'jobs','edges','ready','mode','budget','panel_slots','ping'}:
        raise ValueError('expected a complete replacement plan')
    jobs,edges,ready = plan['jobs'],plan['edges'],plan['ready']
    budget,panel,ping = plan['budget'],plan['panel_slots'],plan['ping']
    if (not isinstance(edges,list) or not isinstance(jobs,list) or len(jobs)!=len(edges)+1
            or type(budget) is not int or not 1<=budget<=65536
            or type(panel) is not int or not 0<=panel<=32 or type(ping) is not bool
            or (panel and ping) or plan['mode'] not in ('overlap','drain')
            or not isinstance(ready,str) or '1' not in ready or len(ready)>32 or set(ready)-set('01')):
        raise ValueError('invalid replacement plan')
    schedule(edges)
    operands,depths = [],[]
    for item in jobs:
        if not isinstance(item,dict) or set(item)!={'a','b','depth'}:
            raise ValueError('expected matrices and depth')
        a,b,d = item['a'],item['b'],item['depth']
        if not all(isinstance(mat,list) and mat and all(isinstance(r,list) and r for r in mat)
                   for mat in (a,b)):
            raise ValueError('invalid matrices')
        operands.append((a,b))
        depths.append(d)
    replace = (plan['mode'],ready,operands[1:],depths[1:])
    for a,b in operands:
        if (any(len(row)!=len(b) for row in a) or any(len(row)!=len(b[0]) for row in b)
                or any(type(v) is not int or not -128<=v<=127
                       for matrix in (a,b) for row in matrix for v in row)):
            raise ValueError('expected compatible signed byte matrices')
    layouts = []
    for m,k,n,d in dimensions(operands,depths[0],replace):
        reserved = 8*(panel+slots)+d*(m+n)*(2 if ping and k>d else 1)
        if budget<reserved:
            raise ValueError('insufficient scratch in plan')
        room = (budget-reserved)//4
        kept = 0 if k==d else m*n if room>=m*n else room-room%2
        layouts.append((m*n,kept,reserved+4*kept))
    return operands,depths,layouts


def operations(pair, depth, kept):
    """Generate only the logical requests and merges, with no timing model.

    Stop advancing on a stall. Reset discards this iterator, including partial
    sums for words that never reached the final output interface.
    """
    a,b = pair
    cols = len(b[0])
    sums = [0]*(len(a)*cols)
    for base in range(0,len(b),depth):
        stop = min(base+depth,len(b))
        for pos in range(0,len(sums),2):
            lanes = min(2,len(sums)-pos)
            spill = pos>=kept
            if base and spill:
                yield 'RKY',base,pos,4*lanes,None
            values = [0,0]
            for i in range(lanes):
                row,col = divmod(pos+i,cols)
                sums[pos+i] += sum(a[row][k]*b[k][col] for k in range(base,stop))
                values[i] = sums[pos+i]
            yield 'M',base,pos,lanes,values
            if stop==len(b):
                yield 'C',base,pos,4*lanes,values
            elif spill:
                yield 'W',base,pos,4*lanes,values


def check_panels(events, capacity):
    """Cancelled panel reads drain before the restart policy runs."""
    live,buffered = set(),set()
    draining = False
    for t,e in enumerate(events):
        op = e[0]
        if op=='X':
            buffered.clear()
            draining = bool(live)
            continue
        if (op=='D')!=draining:
            raise ValueError(f'clock {t} wrong panel drain phase')
        if op not in ('Q','D'):
            if live or buffered:
                raise ValueError(f'clock {t} outstanding panel data')
            continue
        advance,offer,send,reply,take,put,used,payload = e[3:]
        if (not capacity or used!=len(live)+len(buffered) or used>capacity
                or any(x not in (0,1) for x in (advance,send,take))):
            raise ValueError(f'clock {t} panel occupancy or flags')
        if draining and (advance or send or offer!=-1 or put!=-1):
            raise ValueError(f'clock {t} activity during panel drain')
        if put!=-1:
            if put not in buffered:
                raise ValueError(f'clock {t} unbuffered panel write')
            buffered.remove(put)
        if reply==-1:
            if take or payload:
                raise ValueError(f'clock {t} absent panel reply')
        elif reply not in live or not 1<=len(payload)<=8:
            raise ValueError(f'clock {t} unknown panel reply')
        elif take:
            live.remove(reply)
            if not draining:
                buffered.add(reply)
            elif not live:
                draining = False
        if send:
            if used==capacity or offer<0 or offer in live or offer in buffered:
                raise ValueError(f'clock {t} invalid panel issue')
            live.add(offer)


def audit(job, plan, slots, spans):
    operands,depths,layouts = check_plan(plan,slots)
    check_panels(job['events'],plan['panel_slots'])
    if 'descriptor' in plan:
        from verify.shadow import check_setup
        check_setup(job,plan,slots,operands,depths)
    edges = set(plan['edges'])
    if (type(job.get('discarded_bytes')) is not int or not isinstance(job.get('commit'),list)
            or len(job['commit'])!=2 or any(type(x) is not int for x in job['commit'])):
        raise ValueError('missing commit or discard record')
    shapes = {(len(a),len(b),len(b[0]),d) for (a,b),d in zip(operands,depths)}
    if 'descriptor' in plan or 'staging' in job or 'peak_scratch' in job or len(shapes)>1:
        if (job.get('staging')!=4*max(r[0] for r in layouts)
                or job.get('peak_scratch')!=max(r[2] for r in layouts)):
            raise ValueError('incorrect replacement capacity')

    def stream(g):
        return operations(operands[g],depths[g],layouts[g][1])

    generation = pending = 0
    sequence = stream(0)
    current = next(sequence)
    finishes = {end for _,end,_,_,_ in spans}
    draining = False
    for t,e in enumerate(job['events']):
        op = e[0]
        if (op=='X')!=(t in edges):
            raise ValueError(f'clock {t} reset priority')
        if op=='X':
            generation += 1
            sequence = stream(generation)
            current = next(sequence)
            draining = plan['mode']=='drain' and pending>0
            continue
        if op=='D':
            # A spill may retire during the panel flush.
            pending -= int(t in finishes)
            if not pending:
                draining = False
            continue
        if draining or current is None:
            want = 'Z' if pending else 'V'
            if op!=want:
                raise ValueError(f'clock {t} expected {want} before further work')
        elif op in ('Z','V'):
            raise ValueError(f'clock {t} premature drain or publication')
        if op=='Z' and e[1:]!=[0,0,0,0,0,pending]:
            raise ValueError(f'clock {t} wrong drain occupancy')
        if op in 'MRKYCW':
            kinds,base,pos,width,values = current
            if op not in kinds or e[1:4]!=[base,pos,width] or (op=='M' and not e[4]):
                raise ValueError(f'clock {t} job {generation} expected {kinds} at {base}/{pos}')
            if values is not None and e[5:]!=values:
                raise ValueError(f'clock {t} job {generation} {op} expected {values}, got {e[5:]}')
            if e[4]:
                current = next(sequence,None)
        pending += int(op in 'RW' and e[4])-int(t in finishes)
        if pending==0:
            draining = False
    publication(job,operands,plan['edges'],plan['ready'])
    if (job.get('kept'),job.get('scratch'))!=layouts[generation][1:]:
        raise ValueError('incorrect final layout')


def make_plan(args, opts):
    """Export the driver inputs before launching the simulator."""
    mode,ready,rest,*extra = opts['replace']
    depths = [args[2],*(extra[0] if extra else [args[2]]*len(rest))]
    jobs = [dict(a=a,b=b,depth=d) for (a,b),d in zip([args[:2],*rest],depths)]
    queue = opts.get('queue')
    plan = dict(mode=mode,ready=ready,jobs=jobs,edges=list(schedule(opts.get('reset',-1))),
                budget=args[3],panel_slots=queue[0] if queue else 0,ping=opts.get('refill')=='ping')
    if opts.get('descriptor'):
        from verify.shadow import setup_plan
        plan['descriptor'] = setup_plan(args,opts)
    return plan
