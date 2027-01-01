"""Audit a continuous three-job capture with both fair arbiters enabled."""
from output_port import capture, trial


def spacing(mask):
    """Maximum distance between consecutive grants of a periodic mask."""
    if not mask or set(mask)-set('01') or '1' not in mask:
        raise ValueError('expected a periodic binary mask with a grant')
    ones = [i for i,b in enumerate(mask) if b=='1']
    return max(b-a for a,b in zip(ones,ones[1:]+[ones[0]+len(mask)]))


def deadline(read,reader,write):
    """Elapsed clock limit from first offer, assuming stable VALID."""
    i,r,g = map(spacing,(read,reader,write))
    return min(3*g,max(i,r)+g)-1


def audit(cfg,run):
    """Reconstruct priority from past losses without consulting either debt bit."""
    if cfg.get('bus')!='fair' or cfg.get('output_port')!='fair' or cfg['reset']>=0:
        raise ValueError('requires two fair arbiters and uninterrupted jobs')
    masks = [cfg['read'],cfg.get('reader_ready','1'),cfg['write']]
    limit = deadline(*masks)
    frames = run['trace']
    beats = run['reader']['beats']
    first = max(cfg['reader_start'],run['snapshots'][1][0])
    if not beats or any(b[0]!=first+i for i,b in enumerate(beats)):
        raise AssertionError('non-contiguous reader offers')
    held = [None]*3
    losses = [0]*3
    history = []
    stores = []
    for t in range(max(len(frames),first+len(beats))):
        e = frames[t] if t<len(frames) else {}
        beat = beats[t-first] if first<=t<first+len(beats) else None
        inp = e.get('input',e)
        def key(p):
            return e['generation'],p['panel'],p['target'],p['offset'],p['data']
        identities = [key(inp) if inp.get('panel') in ('A','B') else None,
                      (beat[1],beat[3],tuple(beat[6])) if beat else None,
                      key(e) if e.get('panel')=='C' else None]
        if e and (e['cycle']!=t or bool(e['valid'])!=(e['panel']!='-')):
            raise AssertionError(f'clock {t} invalid producer frame')
        for k,old in enumerate(held):
            if old is not None and identities[k]!=old:
                raise AssertionError(f'clock {t} changed held {"IRC"[k]}')
        eligible = [ident is not None and mask[t%len(mask)]=='1'
                    for ident,mask in zip(identities,masks)]
        grants = [bool(identities[0] and inp['ready']),bool(beat and beat[4]),
                  bool(identities[2] and e['ready'])]
        protection = [k for k in (0,1) if eligible[k] and losses[k]]
        store = eligible[2] and not protection
        if grants!=[eligible[0] and not store,eligible[1] and not store,store]:
            raise AssertionError(f'clock {t} grant mismatch, eligible={eligible}, losses={losses}')
        if identities[2] and not held[2]:
            begin = t
        if store:
            if t-begin>limit:
                raise AssertionError(f'clock {t} deadline missed')
            stores.append((begin,t,losses[2]))
        history.append((''.join(k for k,v in zip('IRC',eligible) if v),
                        ''.join(k for k,v in zip('IRC',grants) if v),
                        ''.join('IR'[k] for k in protection) if eligible[2] else ''))
        for k in range(3):
            held[k] = None if grants[k] else identities[k]
            losses[k] = losses[k]+int(eligible[k]) if held[k] else 0
            if losses[k]>(2 if k==2 else 1):
                raise AssertionError(f'clock {t} excessive denials')
    if any(held) or not stores:
        raise AssertionError('unfinished capture')
    return stores,history


def witness(gap):
    """Phase the request at the first contended store of the middle job."""
    if not (1<=gap<=32 or gap==64):
        raise ValueError('examples cover gaps 1 through 32 and the 64-clock endpoint')
    period = min(2*gap,64)
    cfg = dict(trial('fair',3,0,'1'),read='1'+'0'*(period-1),
               write='1'+'0'*(gap-1),width=1,space=128,
               a=[[1]],b=[[1]*4],update=([[1]*3]*2,[[2]*4]*3))
    # A dedicated reader cannot delay the producer with three banks.
    control = capture(**dict(cfg,output_port=None))
    clock = next(e['cycle'] for e in control['trace']
                 if e['generation']==1 and e['panel']=='C' and e['ready']
                 and e.get('input',{}).get('contended'))
    return dict(cfg,reader_start=clock,reader_ready=cfg['write'])


if __name__=='__main__':
    print('gap  offered  accepted  eligible losses  elapsed clocks')
    for gap in (1,4,8,16,32,64):
        cfg = witness(gap)
        stores,_ = audit(cfg,capture(**cfg))
        a,b,lost = next(row for row in stores if row[0]==cfg['reader_start']+1)
        print(f'{gap:3} {a:8} {b:9} {lost:16} {b-a:15}')
