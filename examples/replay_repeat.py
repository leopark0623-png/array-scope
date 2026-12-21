"""Replay the two-window controller independently of the browser calculation."""
from collections import Counter
from disturbance import ROOT, WAITS, DEADLINE, capture, read
from replay_repairs import load


def replay(binary):
    stats = Counter()
    protected = load('repair','repair')
    table = next(p['table'] for p in protected['policies'] if p['protect'] and p['bits']==5)
    prior = {(tuple(key),tick):times[table[2*int(h[:5],2)+reset%2]]
             for h,reset,times,key,tick in protected['rows']}
    for c in load('disturbance','study')['cases']:
        clean = capture(binary,c['key'],repeat=6)
        if [e['cycle'] for e in clean['trace'] if read(e)]!=[e[0] for e in c['events']]:
            raise ValueError('clean targets changed')
        if len(clean['trace'])!=c['clocks'] or clean['observation']['index']!=c['index']:
            raise ValueError('clean controller changed')
        stats['clean'] += 1
        for tick,release,reset,_,total,pinned,gen,_ in c['events']:
            run = capture(binary,c['key'],tick,repeat=6)
            time = len(run['trace'])
            if (run['observation']['history']!=c['index']//2 or
                run.get('retry_wait',0)!=WAITS[c['index']] or time!=pinned or
                run['reset_at']!=reset or not read(run['trace'][release])):
                raise ValueError((c['key'],tick,'clean decision not recovered'))
            prev = prior[tuple(c['key']),tick] if tick<6 else total
            if prev<=DEADLINE<time:
                raise ValueError('lost a protected pass')
            if tick>=9 and time>DEADLINE:
                stats[('initial','update','retry')[gen]] += 1
            stats['trials'] += 1
            stats['clocks'] += time
            stats['late'] += time>DEADLINE
            stats['late after window'] += tick>=9 and time>DEADLINE
            stats['recovered'] += total>DEADLINE>=time
            stats['lost'] += total<=DEADLINE<time
            stats['peak'] = max(stats['peak'],time)
    if [stats[k] for k in ('clean','trials','late','recovered','lost')]!=[60,3190,372,13,0]:
        raise ValueError(stats)
    return dict(stats)


if __name__=='__main__':
    print(replay(ROOT/'build/arrayscope'))
