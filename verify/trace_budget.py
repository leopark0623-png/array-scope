"""Check fixed-latency trace service by record number and audit reset costs."""
from verify.diagnose import require


def calendar(local, cfg):
    """Return (accept, append, deliver) dates without sampling intervening edges.

    Assumes two response slots, at most two ring addresses and no reader
    resets. Input edges count enabled producer clocks, starting at zero.
    """
    if (cfg.sink_bits is not None and (type(cfg.sink_bits) is not int
            or cfg.sink_bits not in (8,16,32))):
        raise ValueError('invalid sink width')
    if (cfg.resets or cfg.service is not None or type(cfg.words) is not int or cfg.words not in (1,2)
            or type(cfg.stage) is not int or cfg.stage not in (0,1)
            or type(cfg.first) is not int or not 1<=cfg.first<=256
            or type(cfg.reader_tags) is not int or not 2<=cfg.reader_tags<=4
            or not isinstance(cfg.ready,str) or len(cfg.ready)>32
            or '1' not in cfg.ready or set(cfg.ready)-set('01')):
        raise ValueError('unsupported trace calendar')
    period = len(cfg.ready)
    wait = [(cfg.ready*2).index('1',k)-k for k in range(period)]
    dates = []
    slip = 0
    previous = -1
    for i,t in enumerate(local):
        if type(t) is not int or t<=previous:
            raise ValueError('expected increasing producer dates')
        previous = t
        offered = t+slip
        # A delivery frees its address for an append on the very same edge.
        written = max(offered,dates[i-cfg.words][2]) if i>=cfg.words else offered
        accepted = written if not cfg.stage else max(offered,dates[-1][1] if i else 0)
        slip += accepted-offered
        # At most two uncommitted records. A tag is available at append
        # because a delivered word returned at least one edge earlier.
        first = max(written+cfg.first+1,dates[-1][2]+1 if i else 0)
        end = first+wait[first%period]
        for _ in range(32//(cfg.sink_bits or 32)-1):
            end += 1 + wait[(end+1)%period]
        dates.append((accepted,written,end))
    return dates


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
    if not cfg.resets and cfg.service is None:
        require(list(zip(accepted,appended,delivered))==calendar(local,cfg),'calendar mismatch')
        require([i[0] for i in issues]==appended,'late issue')
    publish = job['publication_clocks']
    return dict(publish=publish,joint=len(trace),holds=publish-job['cycles'],
                tail=len(trace)-publish,peak=peak,ids=tag_peak,issues=issues,
                stale=stale,accepted=accepted,appended=appended,delivered=delivered)
