"""Exercise replacement across shapes, port policies and interrupted output."""
from argparse import ArgumentParser
from pathlib import Path
from random import Random
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from verify.split_k import BINARY, run, expected, compare
from verify.publication import publication
from verify.recovery_history import history
from verify.return_lane import audit


def stress(binary, seed=108):
    rng = Random(seed)
    clocks = stale = resets = count = contests = dropped = 0
    for i in range(240):
        depth = rng.randint(1,11)
        k = depth*rng.randint(1,5)+rng.randrange(depth)
        m,n = rng.randint(1,6),rng.randint(1,7)
        q,slots = rng.randint(1,8),rng.randint(1,9)
        masks = ['0'*rng.randrange(4)+'1'+'0'*rng.randrange(3) for _ in range(5)]
        delays = [rng.randint(1,64) for _ in range(rng.randint(1,15))]

        def pair():
            return ([[rng.randint(-128,127) for _ in range(k)] for _ in range(m)],
                    [[rng.randint(-128,127) for _ in range(n)] for _ in range(k)])

        shared_lane = i%4 != 0
        mode = rng.choice(('dual','shared') if shared_lane else ('dual','shared',None,'ping','a-first'))
        panels = depth*(m+n)*(2 if mode=='ping' else 1)
        initial = pair()
        args = (*initial,depth,panels+8*(q+slots)+rng.randrange(4*m*n),masks[:3])
        for policy in ('global','address','forward','retain'):
            lane = rng.choice(('rr','panel','spill')) if shared_lane else None
            opts = dict(refill=mode,queue=(q,delays,masks[3]) if lane else None,
                        lane=lane,posted=(policy,slots,delays,masks[3]))
            clean = expected(*args,replace=('overlap',masks[4],[]),**opts)
            # Bias half the schedules toward the end of a tile.
            late = [t for t,e in enumerate(clean['events']) if e[0] in ('C','V','Z')]
            first = rng.choice(late) if i%2 and late else rng.randrange(clean['cycles'])
            later = [first+rng.randint(2,clean['cycles']+8) for _ in range(rng.randint(1,6))]
            edges = sorted({first,first+1,*later})
            rest = [pair() for _ in edges]
            for method in ('overlap','drain'):
                opts.update(replace=(method,masks[4],rest))
                try:
                    job = run(*args,binary=binary,reset=edges,**opts)
                    compare(job,expected(*args,reset=edges,**opts))
                    history(job)
                    publication(job,[initial,*rest],edges,masks[4])
                    if lane:
                        audit(job,opts['queue'],opts['posted'],lane)
                except Exception:
                    print('seed, index, args, reset, options',seed,i,args,edges,opts)
                    raise
                count += 1
                contests += job.get('contests',0)
                clocks += job['cycles']
                resets += job['resets']
                stale += job.get('stale',0)
                dropped += job['discarded_bytes']
    print(count,'runs,',clocks,'clocks,',resets,'resets,',stale,'stale spill returns,',
          contests,'contests,',dropped,'discarded bytes')


if __name__=='__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--binary',type=Path,default=BINARY)
    parser.add_argument('--seed',type=int,default=108)
    stress(**vars(parser.parse_args()))
