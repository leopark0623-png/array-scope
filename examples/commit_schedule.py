"""Fit periodic publication slots while preserving selected handshakes."""
from functools import lru_cache
from store_bound import spacing, witness, capture
from store_forecast import next_slot, replay


def validate_period(period):
    if type(period) is not int or not 8 <= period <= 64 or period % 8:
        raise ValueError('period must be a multiple of eight in [8,64]')


def fit(period, windows):
    """Minimize the largest circular gap at exactly one opportunity per eight clocks.

    Each (arm, fire) requires the first open slot at or after arm to be fire.
    Return None for inconsistent constraints.
    """
    validate_period(period)
    required, forbidden = set(), set()
    for arm, fire in windows:
        if type(arm) is not int or type(fire) is not int or not 0 <= arm <= fire:
            raise ValueError('invalid publication window')
        if fire-arm >= period:
            return None
        required.add(fire % period)
        forbidden.update(t % period for t in range(arm, fire))
    if not required:
        return '10000000'*(period//8)
    budget = period//8
    if required & forbidden or len(required)>budget or period-len(forbidden)<budget:
        return None

    # Cut at a mandatory one. Never jump over another mandatory residue.
    anchor = min(required)
    stops = sorted(required-{anchor}) + [anchor+period]

    @lru_cache(None)
    def visit(pos, remaining):
        stop = next(x for x in stops if x>pos)
        if not remaining:
            return (anchor+period-pos, ()) if stop==anchor+period else None
        best = None
        for nxt in range(pos+1, min(stop,anchor+period-1)+1):
            if nxt % period in forbidden:
                continue
            tail = visit(nxt,remaining-1)
            if tail is not None:
                item = max(nxt-pos,tail[0]), (nxt,)+tail[1]
                if best is None or item < best:
                    best = item
        return best

    _, path = visit(anchor,budget-1)
    chosen = {anchor} | {k % period for k in path}
    return ''.join('1' if k in chosen else '0' for k in range(period))


def optimize(period, locks, arm, baseline):
    """Earliest final publication, then smallest maximum gap, without regression."""
    validate_period(period)
    if type(arm) is not int or type(baseline) is not int or not 0 <= arm <= baseline:
        raise ValueError('invalid target')
    fixed = list(locks)
    for t in range(arm,min(arm+period,baseline+1)):
        mask = fit(period,fixed+[(arm,t)])
        if mask:
            return t,spacing(mask),mask
    return None


def project(gap, middle_store, commit):
    """Closed timing calculation for the fixed third job in witness(gap).

    The reader is finished. A and two B bytes start tile zero. A remains
    cached, so just one more B byte competes with the eight output bytes.
    """
    if type(gap) is not int or not (1 <= gap <= 32 or gap == 64):
        raise ValueError('unsupported fixture')
    if type(middle_store) is not int or middle_store < 0 or len(commit)>64:
        raise ValueError('invalid edge or mask width')
    spacing(commit)
    period = min(2*gap,64)
    publish = next_slot(commit,middle_store+2)
    first = (publish//period+1)*period
    # Two MAC clocks after the third operand. A simultaneous store wins
    # the first conflict and the prefetched byte owns the following slot.
    write = ((first+2*period+2)//gap+1)*gap
    prefetch = first+3*period
    if prefetch >= write:
        prefetch += period
    tile_end = write+7*gap
    if write <= prefetch <= tile_end:
        tile_end += gap
    # Tile one has one MAC clock and four output bytes.
    final = ((max(prefetch,tile_end)+1)//gap+1)*gap+3*gap
    return publish, first, prefetch, tile_end, final, next_slot(commit,final+2)


def landmarks(job, run, offer):
    """For the three-job one-byte synthetic fixture with observed commit."""
    if job['commit_mode']!='observed' or job['producer_banks']!=3:
        raise ValueError('expected observed commit and three banks')
    frames = run['trace']
    grant = next(pred.clock for a,_,pred in replay(job,run) if a==offer)
    last = [max(e['cycle'] for e in frames if e['generation']==j and
                e['panel']=='C' and e['ready']) for j in range(3)]
    pubs = [r[0] for r in run['snapshots'][1:]]
    if pubs != [next_slot(job['commit'],t+2) for t in last]:
        raise AssertionError('publication calendar')
    launch = pubs[1]+1
    first = next_slot(job['read'],launch)
    if (frames[launch]['generation']!=2 or frames[first]['panel']!='A'
            or not frames[first]['ready'] or run['reader']['beats'][-1][0]>=launch):
        raise AssertionError('third job preconditions')
    prefetch = next(e['cycle'] for e in frames[launch:] if e.get('input',{}).get('ready')
                    or (e['early'] and e['ready'] and e['panel']=='B'))
    tile_end = max(e['cycle'] for e in frames[launch:] if e['tile']==0 and e['panel']=='C')
    if project(len(job['write']),last[1],job['commit']) != (
            pubs[1],first,prefetch,tile_end,last[2],pubs[2]):
        raise AssertionError('third job schedule')
    return dict(grant=grant,reader=run['reader']['beats'][-1][0],last=last,
                pubs=pubs,launch=launch,first=first,finish=pubs[2])


def pair(gap, probe=None):
    cfg = witness(gap)
    t = cfg['reader_start']
    result = []
    for shift in (0,1):
        job = dict(cfg,reader_start=t+shift)
        result.append(landmarks(job,probe(job) if probe else capture(**job),t+1))
    return result


def windows(row):
    return [(s+2,p) for s,p in zip(row['last'],row['pubs'])]


def designs(rows):
    control, shifted = map(windows,rows)
    arm, baseline = shifted[-1]
    return [optimize(n,control+shifted[:-1],arm,baseline) for n in range(8,65,8)]


if __name__=='__main__':
    rows = pair(3)
    print('period  shifted publication  max gap  mask')
    for fire,worst,mask in designs(rows):
        print(f'{len(mask):6} {fire:20} {worst:8}  {mask}')
