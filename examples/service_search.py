"""Choose an equal-bandwidth port schedule before the sink phase is known."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from itertools import product
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from examples.recovery_grid import (BINARY, LOCAL, SHAPES, baseline, config, pack,
                                    predict, replay, require)

REQUESTS = ('101', '011', '110')
RESPONSES = ('0011', '0110', '1100', '1001', '0101', '1010')
DESIGNS = tuple(product((2,3), ('Head','Both'), REQUESTS, RESPONSES))
DATA = ROOT/'examples/search_service-data.js'


def setting(design, phase):
    ids, mode, req, ret = design
    if (design not in DESIGNS or type(phase) is not int or not 0 <= phase < 5):
        raise ValueError('invalid schedule or sink phase')
    return replace(config(ids,mode,()), service=(req,ret), ready='0'*phase+'1'+'0'*(4-phase))


def clocks(designs):
    words = [pack(shape,i==7) for i,shape in enumerate(SHAPES)]
    queries = [' '.join(map(str, words))]
    for design in designs:
        for phase in range(5):
            cfg = setting(design, phase)
            queries.append(' '.join(map(str,(cfg.reader_tags, 1+cfg.keep_slots,
                                             *cfg.service, phase))))
    result = subprocess.run([BINARY,'--windows'],input='\n'.join(queries)+'\n',
                            text=True,capture_output=True,check=True)
    return result.stdout.splitlines()


def decode(line):
    """Rebuild reset prefixes in traversal order and reject truncated rows."""
    values = iter(map(int,line.split()))

    def take(after):
        end = next(values,None)
        require(end is not None and max(91,after)<end<=1000, 'invalid completion')
        return end

    base = take(-1)
    yield (), base
    for a in range(base):
        first = take(a)
        yield (a,), first
        for b in range(a+1,first):
            yield (a,b), take(b)
    require(next(values,None) is None, 'trailing completion')


def audit(item):
    design, phase, line = item
    cfg = setting(design,phase)
    count = 0
    for resets, expected in decode(line):
        run = predict(LOCAL,92,replace(cfg,resets=resets))
        if run.joint != expected:
            raise ValueError((design,phase,resets,run.joint,expected))
        count += 1
    return count


def summarize(line):
    rows = dict(decode(line))
    singles = {k:t for k,t in rows.items() if len(k)==1}
    pairs = {k:t for k,t in rows.items() if len(k)==2}
    witness = max(pairs,key=pairs.get)
    peak = max(rows.values())
    require(pairs[witness] == peak and max(singles.values()) <= 147, 'check non-pair cases')
    return dict(base=rows[()], single=max(singles.values()), worst=peak,
                pair=list(witness), pairs=len(pairs), misses=sum(t>147 for t in pairs.values()))


def sweep(workers):
    src = baseline()
    lines = clocks(DESIGNS)
    cases = [(design,p) for design in DESIGNS for p in range(5)]
    items = [(d,p,line) for (d,p),line in zip(cases,lines,strict=True)]
    if workers:
        with ProcessPoolExecutor(max_workers=workers) as pool:
            total = sum(pool.map(audit,items))
        print(total,'independent Python finish checks',flush=True)
    data = []
    checked = count = 0
    for design in DESIGNS:
        phases = []
        for phase in range(5):
            line = lines[len(data)*5+phase]
            stats = summarize(line)
            count += 1 + stats['base'] + stats['pairs']
            times = dict(decode(line))
            # Keep the old collision even when the second edge falls after drain.
            for resets in sorted({tuple(stats['pair']),(63,98),(51,111)}):
                cfg = replace(setting(design,phase), resets=resets)
                run,_ = replay(src,cfg)
                ref = times[resets] if resets in times else times[resets[:1]]
                require(ref == run.joint, 'full model mismatch')
                checked += 1
            phases.append(stats)
        data.append(dict(ids=design[0],mode=design[1],request=design[2],
                         response=design[3],phases=phases))
    if workers:
        require(count == total, 'coverage mismatch')
    print(count,'C++ reader runs and',checked,'full split-K replays')
    return data


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--audit', type=int, choices=range(1,9), default=0,
                        help='cross-check every finish with this many Python workers')
    parser.add_argument('--write',action='store_true')
    parser.add_argument('--replay',nargs=7,metavar=('IDS','MODE','REQUEST','RETURN','PHASE','A','B'),
                        help='run one reset pair with the full model and print its event stream')
    parser.add_argument('--third',type=int,help='add one later reset to a replay only')
    args = parser.parse_args()
    if args.third is not None and not args.replay:
        parser.error('--third requires --replay')
    if args.replay:
        if args.audit or args.write:
            parser.error('choose replay or sweep')
        ids,mode,req,ret,p,a,b = args.replay
        try:
            cfg = setting((int(ids),mode,req,ret),int(p))
            edges = (int(a),int(b))
            if not 0 <= edges[0] < edges[1] <= 100000:
                raise ValueError('expected two increasing reset edges through 100000')
            if args.third is not None:
                if not edges[1] < args.third <= 100000:
                    raise ValueError('expected a later third edge through 100000')
                edges += (args.third,)
        except ValueError as e:
            parser.error(str(e))
        result, state = replay(baseline(),replace(cfg,resets=edges))
        print('Pre-reset (edge, stored, busy IDs)',state)
        print('Record / ID / issue / grant / reply / disposition')
        pending = list(result.replies)
        for (start,seq,tag),grant in zip(result.issues,result.grants,strict=True):
            end,_,_,old = next(r for r in pending if r[2]==tag)
            pending.remove((end,seq,tag,old))
            print(seq,tag,start,grant,end,'stale' if old else 'returned')
        print('Deliveries',result.deliveries)
        print('Matrix',result.publish,'joint',result.joint)
        sys.exit(0)
    rows = sweep(args.audit)
    for ids,mode in product((2,3),('Head','Both')):
        group = [r for r in rows if r['ids']==ids and r['mode']==mode]
        for label,subset in [('rotations',[r for r in group if r['response'] in RESPONSES[:4]]),
                             ('all',group)]:
            print(ids,mode,label,min((max(v['worst'] for v in r['phases']),
                                      r['request'],r['response']) for r in subset))
    content = 'const serviceSearch = '+json.dumps(rows,separators=(',',':'))+';\n'
    if args.write:
        DATA.write_text(content,encoding='utf8')
    require(DATA.read_text(encoding='utf8')==content,'stale search data')
