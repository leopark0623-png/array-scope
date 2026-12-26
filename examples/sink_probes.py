"""Measure what a byte sink reveals beyond the request, port and reset log."""
import argparse
from dataclasses import replace
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.coupled import SHAPES, workload
from examples.peer_audit import TINY
from verify.coupled import measure
from verify.diagnose import require
from verify.peer_audit import audit, export
from verify.sink_probes import WIRES, differences, minimum, sample
from verify.split_k import run
from verify.trace_link import reassemble
from verify.trace_reader import pack

DATA = ROOT/'examples'/'sink_probes-data.js'
SETS = {'base':SHAPES, 'other':((4,9,1,2),(6,11,3,1),(7,3,2,2),(2,5,3,2),
                               (4,6,4,1),(5,3,2,2),(6,2,3,1),SHAPES[-1])}
# These edits apply only to isolated copies. All keep the external reset.
RULE = 'if (reset && !keep_head) offset=0;'
EDITS = {
    'restart':(RULE,'if (reset) offset=0;'),
    'carry':(RULE,'// Incorrectly keep a partial offset after discarding the word.'),
    'mux':('Word(row[7])>>offset','Word(row[7])>>(reset ? 0 : offset)'),
}


def build(folder,name,*,edits=None):
    src = Path(folder)/name
    shutil.copytree(ROOT/'src',src)
    header = src/'coupled.hpp'
    text = header.read_text()
    for old,new in (edits if edits is not None else [EDITS[name]]):
        require(text.count(old)==1,'mutation site changed')
        text = text.replace(old,new)
    header.write_text(text)
    binary = src/'model'
    subprocess.run([*shlex.split(os.environ.get('CXX','c++')),'-std=c++17','-O2',
                    '-DARRAYSCOPE_RESIDUE22','-DARRAYSCOPE_COUPLED',
                    str(src/'split_k.cpp'),'-o',str(binary)],check=True)
    return binary


def observe(source,words,cfg,binary):
    args,opts,_ = source
    clean = measure(*source,cfg)
    bad = run(*args,**opts,observe='data',binary=binary,capture=cfg.prefix(),
              service=cfg.service,peer=cfg.peer,sink_bits=8,keep_head=cfg.keep_head)
    require(clean['c']==bad['c'],'matrix changed')
    trace = lambda j: export(j,cfg,workload=(args,opts),record_reset=True)
    good_csv, bad_csv = trace(clean),trace(bad)
    require(audit(good_csv).status=='match','control failed')
    require(len(clean['beats'])==len(bad['beats']),'wall lengths differ')
    port = audit(bad_csv)
    require((good_csv==bad_csv)==(port.status=='match'),'unexplained port difference')
    changed = differences(clean['beats'],bad['beats'])
    try:
        reassemble(bad,cfg,words)
    except ValueError as exc:
        require(bool(changed) and str(exc).startswith(f'clock {changed[0][0]} '),
                f'independent checker disagrees: {exc}')
    else:
        require(not changed,'missed sink mismatch')
    mask = 0
    for _,bits in changed:
        mask |= bits
    accepted = lambda j: [(t,b[1]) for t,b in enumerate(j['beats']) if b[3]]
    # Save a short aligned window plus every later disagreement. The full
    # histories can be regenerated using --case.
    t = cfg.resets[0]
    focus = changed[0][0] if changed else t
    edges = sorted(set(range(max(0,focus-3),min(len(clean['beats']),focus+5))) |
                   {t} | {edge for edge,_ in changed})
    result = dict(reset=t,port=port.edge if port.changes else None,mask=mask,
                  accepted=accepted(clean)!=accepted(bad),
                  rows=[[e,clean['beats'][e],bad['beats'][e]] for e in edges])
    return result,clean['beats'],bad['beats']


def compact(item):
    # The figure keeps the full disagreement set and a little context.
    item['rows'] = [[t,sample(a),sample(b)] for t,a,b in item['rows']] if item['mask'] else []
    return item


def challenges(binary,case):
    rows = []
    for bit in range(8):
        # Byte 0 XOR byte 1 is a power of two. K is divisible by eight.
        shape = (3,16,1,1) if bit==0 else (1,8*(1+(1<<bit)),1,1)
        shapes = (shape,*SHAPES[1:])
        source = workload(shapes)
        words = [pack(shape,i==len(shapes)-1) for i,shape in enumerate(shapes)]
        cfg = replace(TINY,words=8,sink_bits=8,keep_head=True,ready='1011',resets=(12,))
        item,good,bad = observe(source,words,cfg,binary)
        require(item['mask']==1<<bit and item['port'] is None and item['accepted']
                and differences(good,bad)==[(12,1<<bit)],'expected isolated data bit')
        item['shape']=shape
        if case and case==['bit','mux',str(bit)]:
            return dict(case=case,result=item,expected=good,observed=bad)
        rows.append(compact(item))
    if case:
        raise ValueError('expected bit mux 0 through 7')
    return rows


def collect(binaries,case=None):
    if case and case[0]=='bit':
        if case[1]!='mux':
            raise ValueError('bit cases require mux')
        return challenges(binaries['mux'],case)
    result = {}
    for group,shapes in SETS.items():
        source = workload(shapes)
        words = [pack(shape,i==len(shapes)-1) for i,shape in enumerate(shapes)]
        result[group] = {}
        for name,binary in binaries.items():
            if case and [group,name]!=case[:2]:
                continue
            base = replace(TINY,words=8,sink_bits=8,keep_head=name!='carry',ready='1011')
            length = len(measure(*source,base)['beats'])
            rows = []
            for t in range(length):
                if case and str(t)!=case[2]:
                    continue
                item,good,bad = observe(source,words,replace(base,resets=(t,)),binary)
                if case:
                    return dict(case=case,result=item,expected=good,observed=bad)
                rows.append(compact(item))
            result[group][name]=rows
            print(group,name,len(rows),sum(bool(r['mask']) for r in rows),
                  sum(r['port'] is not None for r in rows),sum(r['accepted'] for r in rows),flush=True)
    if case:
        raise ValueError('unknown group, mutation or edge')
    targets = {g:[r['mask'] for rows in data.values() for r in rows
                  if r['mask'] and r['port'] is None] for g,data in result.items()}
    targets['both']=targets['base']+targets['other']
    extra = challenges(binaries['mux'],None)
    targets['extended']=targets['both']+[r['mask'] for r in extra]
    plans = {g:minimum(masks) for g,masks in targets.items()}
    for group,answers in plans.items():
        print(group,len(targets[group]),answers,flush=True)
    return dict(wires=WIRES,runs=result,plans=plans,extra=extra)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group()
    action.add_argument('--case',nargs=3,metavar=('SET','FAULT','EDGE'))
    action.add_argument('--write',action='store_true')
    args = parser.parse_args()
    if args.case and (args.case[1] not in EDITS or args.case[0] not in (*SETS,'bit')):
        parser.error('unknown set or fault')
    with TemporaryDirectory() as folder:
        binaries = {k:build(folder,k) for k in EDITS if not args.case or k==args.case[1]}
        result = collect(binaries,args.case)
    if args.case:
        print(json.dumps(result))
        return
    js = 'const sinkProbes = '+json.dumps(result,separators=(',',':'))+';\n'
    if args.write:
        DATA.write_text(js)
    require(DATA.read_text()==js,'stale sink examples')


if __name__=='__main__':
    main()
