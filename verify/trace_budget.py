"""Check fixed-latency trace service by record number and audit reset costs."""
from dataclasses import dataclass, replace

from verify.diagnose import require
from verify.trace_reader import validate_service


@dataclass(frozen=True)
class Record:
    accept: int
    append: int
    issue: int
    grant: int
    reply: int
    deliver: int


def _opening(mask):
    # One lookup per event even when the next service edge is far away.
    gaps = [(mask*2).index('1', k)-k for k in range(len(mask))]
    return lambda t: t+gaps[t % len(gaps)]


def schedule_records(local, cfg):
    """Predict six wall edges per record for an isolated, reset-free reader."""
    if (cfg.sink_bits is not None and (type(cfg.sink_bits) is not int
            or cfg.sink_bits not in (8, 16, 32))):
        raise ValueError('invalid sink width')
    if (cfg.resets or cfg.peer is not None or type(cfg.words) is not int or not 1 <= cfg.words <= 256
            or type(cfg.stage) is not int or cfg.stage not in (0, 1)
            or type(cfg.first) is not int or not 1 <= cfg.first <= 256
            or type(cfg.reader_tags) is not int or not 2 <= cfg.reader_tags <= 4
            or not isinstance(cfg.ready, str) or len(cfg.ready) > 32
            or '1' not in cfg.ready or set(cfg.ready)-set('01')):
        raise ValueError('unsupported trace calendar')
    service = ('1', '1') if cfg.service is None else cfg.service
    validate_service(service)
    request, response, ready = map(_opening, (*service, cfg.ready))
    dates = []
    slip = 0
    previous = -1
    for i, t in enumerate(local):
        if type(t) is not int or t <= previous:
            raise ValueError('expected increasing producer dates')
        previous = t
        offer = t+slip
        prior = dates[-1] if i else Record(*([-1]*6))
        free = dates[i-cfg.words].deliver if i >= cfg.words else 0
        append = max(offer, prior.append+1, free)
        accept = max(offer, prior.append) if cfg.stage else append
        slip = accept-t
        # Two undelivered reads use both credits. Delivery frees a credit
        # immediately and its physical ID was freed on an earlier edge.
        credit = dates[i-2].deliver if i >= 2 else 0
        issue = max(append, credit)
        grant = request(max(issue, prior.grant+1))
        reply = response(max(grant+cfg.first, prior.reply+1))
        end = max(reply, prior.deliver)
        for _ in range(32//(cfg.sink_bits or 32)):
            end = ready(end+1)
        dates.append(Record(accept, append, issue, grant, reply, end))
    return dates


def calendar(local, cfg):
    """Preserve the original three-date interface."""
    return [(r.accept, r.append, r.deliver) for r in schedule_records(local, cfg)]


def minimum_words(local, cfg):
    """Minimum readable ring depth for zero producer holds at fixed staging.

    With two or more addresses, the two live credits limit issue before
    address reuse can delay it. Size from the unlimited no-hold stream.
    A single address serializes reads and needs its own feasibility check.
    """
    local = tuple(local)
    if not local or len(local) > 257:
        raise ValueError('expected 1 to 257 installations')
    single = schedule_records(local, replace(cfg, words=1))
    if all(t == r.accept for t, r in zip(local, single, strict=True)):
        return 1
    full = schedule_records(local, replace(cfg, words=256, stage=1))
    sent = peak = 0
    for i, t in enumerate(local):
        while sent < i and full[sent].deliver <= t:
            sent += 1
        peak = max(peak, i+1-sent)
    needed = max(2, peak-cfg.stage)
    if needed > 256:
        raise ValueError('no feasible ring within 256 words')
    return needed


def account(job,cfg):
    """Conserve records across staging, ring and sink. Track stale IDs separately."""
    trace = job['coupled']
    local = [i for i,e in enumerate(job['events']) if e[0]=='I']
    accepted,appended,delivered,issues,stale = [],[],[],[],[]
    active = {}
    epoch = peak = tag_peak = 0
    for t,r in enumerate(trace):
        epoch += r[0]
        if r[19] and r[20]:
            accepted.append(t)
        if r[12]>=0:
            require(r[12]==len(appended),'append order')
            appended.append(t)
        if r[8]>len(delivered):
            require(r[6]==len(delivered),'delivery order')
            delivered.append(t)
        depth = len(accepted)-len(appended)
        ring = len(appended)-len(delivered)
        require(depth==int(bool(r[21])) and 0<=depth<=cfg.stage,'staging balance')
        require(0<=ring<=cfg.words and r[13]-r[8]==ring,'ring balance')
        peak = max(peak,depth+ring)
        # Test allocation against pre-edge ID ownership, even on a reply.
        if r[1]>=0:
            require(0<=r[2]<cfg.reader_tags and r[2] not in active,'ID reuse')
            active[r[2]] = (epoch,r[1])
            issues.append([t,r[1],r[2]])
        if r[3]>=0:
            require(r[4] in active,'unknown reply')
            owner,seq = active.pop(r[4])
            require(seq==r[3] and r[5]==int(owner!=epoch),'wrong reply owner')
            if r[5]:
                stale.append(t)
        tag_peak = max(tag_peak,len(active))
        require(0<=r[10]<=2 and r[10]==r[9]+sum(e==epoch for e,_ in active.values()),
                'response reservation')
    require(not active and len(accepted)==len(appended)==len(delivered)==len(local),
            'unfinished trace')
    if not cfg.resets and cfg.peer is None:
        dates = schedule_records(local,cfg)
        require(list(zip(accepted,appended,delivered))==
                [(r.accept,r.append,r.deliver) for r in dates],'calendar mismatch')
        require([i[0] for i in issues]==[r.issue for r in dates],'late issue')
        grants = ([t for t,r in enumerate(job['service']) if r[2]]
                  if cfg.service is not None else [i[0] for i in issues])
        require(grants==[r.grant for r in dates],'grant mismatch')
        require([t for t,r in enumerate(trace) if r[3]>=0]==[r.reply for r in dates],
                'reply mismatch')
    publish = job['publication_clocks']
    return dict(publish=publish,joint=len(trace),holds=publish-job['cycles'],
                tail=len(trace)-publish,peak=peak,ids=tag_peak,issues=issues,
                stale=stale,accepted=accepted,appended=appended,delivered=delivered)
