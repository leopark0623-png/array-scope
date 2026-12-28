"""Audit the C++ job and compare whole-frame collisions with the origin decoder."""
import argparse
from collections import defaultdict, Counter
from dataclasses import asdict
from itertools import combinations
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from verify import edges
from verify.tile_origin import FRAMES, LENGTH, MODES, WIRING, diagnose

DATA = ROOT/'examples'/'tile_origin.js'


def fixture():
    a = [[2*(4*i+k)-55 for k in range(4)] for i in range(14)]
    b = [[43-2*(11*k+j) for j in range(11)] for k in range(4)]
    epochs = [dict(a=a[f.row:f.row+4],b=[row[f.col:f.col+4] for row in b],
                   enable=f.control) for f in FRAMES]
    final = [sum(x*y for x,y in zip(row,col)) for row in a for col in zip(*b)]
    return dict(size=4,epochs=epochs),final


def captures(exe=ROOT/'build'/'tile-origin'):
    case,final = fixture()
    oracle = edges.compare(case,edges.drive(case))
    if oracle['first']:
        raise AssertionError(oracle['first'])
    states, remaining = [],set()
    for t,(i,go,count,grid,_) in enumerate(oracle['frames']):
        f = FRAMES[i]
        state,active = [],[]
        for z,(east,a,south,b,total) in enumerate(grid):
            r,c = divmod(z,4)
            q = count-1-r-c
            terms = min(4,max(0,q+1)) if r<f.height and c<f.width else 0
            state.extend([q if east else -1,a,q if south else -1,b,terms,total])
            if go=='1' and east and south:
                active.append(z)
        states.append(state)
        for n in (1,2):
            for group in combinations(active,n):
                remaining.add((t,sum(1<<z for z in group)))
    clean = [[] for f in FRAMES]
    events = []
    lines = subprocess.check_output([exe],text=True,timeout=30).splitlines()
    if lines.pop().split()!=['matrix',*map(str,final)]:
        raise AssertionError('wrong matrix')
    for line_no,line in enumerate(lines):
        t,mask,raw,protected,*registers = map(int,line.split())
        i,local = divmod(t,LENGTH)
        f = FRAMES[i]
        wanted = states[t].copy()
        if line_no<len(states):
            if t!=line_no or mask:
                raise AssertionError('missing reference clock')
            clean[i].append(raw)
        else:
            remaining.remove((t,mask))
            cells = [z for z in range(16) if mask>>z & 1]
            for z in cells:
                wanted[6*z+5] = states[t-1][6*z+5]
            events.append([i,local,cells,raw])
        if registers!=wanted:
            raise AssertionError(('register mismatch',t,mask))
        value = 0
        for z,total in enumerate(registers[5::6]):
            if total%2:
                value ^= WIRING[8][z]
        tag = f.tag('protected') if local==0 else 0
        if raw!=value or protected!=(value^tag):
            raise AssertionError(('capture mismatch',t,mask))
    if remaining or any(len(x)!=LENGTH for x in clean):
        raise AssertionError('missing injection or frame')
    return clean,events


def observations(clean,events,mode):
    refs = [bytes([row[0]^f.tag(mode),*row[1:]]) for f,row in zip(FRAMES,clean,strict=True)]
    for i,row in enumerate(refs):
        yield row,i,dict(kind='clean')
        for t in range(LENGTH):
            for bit in range(8):
                data = bytearray(row)
                data[t] ^= 1<<bit
                yield bytes(data),i,dict(kind='recorder',clock=t,bit=bit)
    for i,t,cells,value in events:
        data = bytearray(refs[i])
        data[t] = value
        f = FRAMES[i]
        yield bytes(data),i,dict(kind='write',clock=t,
            cells=[[f.row+z//4,f.col+z%4] for z in cells])


def compare(clean,events,mode):
    groups = defaultdict(list)
    for row,i,cause in observations(clean,events,mode):
        f = FRAMES[i]
        groups[row].append(dict(attempt=i,tile=f.tile,aborted=f.aborted,**cause))
    counts = Counter(clean=0,recorder=0,write=0,total=0)
    for row,truth in groups.items():
        result = diagnose(row,mode)
        if result['candidates']!=sorted(truth,key=lambda x:x['attempt']):
            raise AssertionError((row,truth,result))
        counts['total'] += len(truth)
        if len(truth)==1:
            counts[truth[0]['kind']] += 1
    return dict(counts)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    group = p.add_mutually_exclusive_group()
    group.add_argument('--write',action='store_true')
    group.add_argument('--example',type=Path)
    args = p.parse_args()
    clean,events = captures()
    if args.example:
        try:
            args.example.mkdir()
            for mode in MODES:
                for data,i,c in observations(clean,events,mode):
                    if i==2 and (c['kind']=='clean' or c.get('cells')==[[0,4],[1,5]]
                                 and c['clock']==3 or c.get('bit')==0 and c['clock']==0):
                        (args.example/f"{mode}-{c['kind']}.bin").write_bytes(data)
        except OSError as exc:
            p.error(str(exc))
        return
    summary = {m:compare(clean,events,m) for m in MODES}
    print(summary)
    frames = [dict(**asdict(f),tag=f.tag('protected')) for f in FRAMES]
    data = dict(frames=frames,clean=clean,events=events,summary=summary)
    js = 'const tileData = '+json.dumps(data,separators=(',',':'))+';\n'
    if args.write:
        DATA.write_text(js,encoding='ascii')
    elif DATA.read_text(encoding='ascii')!=js:
        raise AssertionError('stale example data')


if __name__=='__main__':
    main()
