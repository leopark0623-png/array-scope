"""Check the identity of each accepted reload without consulting the lane values."""
from verify.diagnose import integers, require


def check(job, depths):
    """Single-bank posted interface. Tags cover both physical reads and writes.

    Derive the required producer from job, preceding K panel and word.
    A forwarded word creates no physical request. Even an accepted read
    that later gets cancelled must have sampled the right source.
    """
    require(depths and all(type(d) is int and d>0 for d in depths), 'bad panel depths')
    require(len(job['events'])==job['cycles'] and isinstance(job['sources'],list),
            'full trace required')
    tags = {}
    cursor = serial = generation = 0
    paths = []
    for t,e in enumerate(job['events']):
        op = e[0]
        if op=='X':
            generation += 1
            require(generation<len(depths), 'unexpected job')
            continue
        if op not in ('W','Y','K','R') or not e[4]:
            continue
        base,pos,size = e[1:4]
        depth = depths[generation]
        require(integers(e[1:]) and e[4]==1 and size in (4,8) and pos%2==0 and
                0<=pos<256 and base>=0 and base%depth==0, 'invalid transfer')
        for lane in range(size//4):
            word = pos+lane
            if op=='W':
                key = generation,base,word
                require(key not in tags,'duplicate store')
                tags[key] = serial,lane
                continue
            key = generation,base-depth,word
            require(key in tags, f'no producer for {key}')
            require(cursor<len(job['sources']), 'missing source')
            row = job['sources'][cursor]
            require(integers(row) and len(row)==4 and row[:2]==[t,word], 'bad source position')
            tag,src = tags[key]
            require(row[2:]==[tag,src],
                    f'edge {t} word {word} expected store {tag} lane {src}, got {row[2:]}')
            cursor += 1
        if op!='W':
            paths.append((t,op,pos,size//4))
        if op in ('W','R'):
            serial += 1
    require(cursor==len(job['sources']) and serial==job['completed'] and
            generation==job['resets'], 'incomplete request history')
    return paths
