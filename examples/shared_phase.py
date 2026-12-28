"""Replay the cost and loss of sharing one lane cursor across tile spans."""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from examples.lane_rotation import EXE, run, variant

DATA = ROOT/'examples'/'shared_phase.js'
# Output rows, columns, mesh edge, port bytes, aborted prefixes
CASES = [(9,17,4,8,0), (8,17,4,7,0), (5,29,4,8,0), (2,2,2,8,8)]


def setup(m,n,d,width,aborts):
    a = [i%7-3 for i in range(m)]
    b = [i%11-5 for i in range(n)]
    job = ' '.join(map(str,[m,1,n,*a,*b]))+'\n'
    flags = ['--resume','1','--size',str(d),'--bandwidth',str(width),
             '--stalls','1','--order','snake','--write-ready','0001']
    if aborts:
        flags += ('--replace 1 --credits 2 --tags 4 --return-path tagged --latency 2 '
                  '--response elastic --banks 16 --copy-width 4 --split-words 1 '
                  '--reset-list').split()+[','.join(str(16*i-1) for i in range(1,aborts+1))]
    return flags, job*(aborts+1)


def replay(exe,case):
    m,n,d,width,aborts = case
    flags,job = setup(*case)
    clean = run(EXE,flags+['--trace','1'],0,job=job)
    beats = [[e['cycle'],e.get('generation',0),e['tile'],e['offset'],len(e['data'])//2]
             for e in clean['trace'] if e['panel']=='C' and e['ready']]
    data = dict(shape=case, beats=beats, cycles=clean['stats']['cycles'], policies=[])
    for mode in (6,7):
        baseline = run(EXE,flags,mode,job=job)
        watch = baseline['address_watch']
        if (baseline['c']!=clean['c'] or baseline['stats']!=clean['stats'] or
                watch['mismatches'] or watch['compared']!=len(beats)):
            raise ValueError('clean computation or comparison count changed')
        hits = []
        for target in range(4*min(m,d)*min(n,d)):
            out = run(exe,flags,mode,target,job)
            w = out['address_watch']
            if out['stats']!=clean['stats'] or out['trace'] or w['compared']!=len(beats):
                raise ValueError('unexpected transfer budget or trace')
            first = w['first']
            if first and (first['offset']!=target or first['actual']!=first['expected']^1 or
                          first['clock']!=beats[w['first_beat']-1][0]):
                raise ValueError('witness does not match injection')
            hits.append(w['first_beat'])
        data['policies'].append(dict(bits=watch.get('shared_phase_bits',watch['local_phase_bits']),
                                     hits=hits))
    data['bound'] = watch['final_job_all_offsets_sampled_by_bound']
    return data


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--update',action='store_true')
    args = parser.parse_args()
    with variant() as exe:
        rows = [replay(exe,c) for c in CASES]
    for r in rows:
        print(r['shape'],len(r['beats']),r['cycles'],r['bound'])
        for p in r['policies']:
            hits = p['hits']
            print('  bits, detected, last first hit, missing offsets',p['bits'],
                  sum(bool(n) for n in hits),max(hits),[i for i,n in enumerate(hits) if not n])
    js = 'const sharedPhaseStudy='+json.dumps(rows,separators=(',',':'))+';\n'
    if args.update:
        DATA.write_text(js)
    elif DATA.read_text()!=js:
        parser.error('stale shared phase replay')
