"""Replay published wait witnesses and audit every packed decision."""
import argparse
import csv
from dataclasses import replace
import io
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0,str(ROOT))
from examples.launch_study import capture
from examples.preview_study import certificate,worlds,GRID,LEADS
from examples.rom_study import fixture,follow
from verify.edges import require
from verify.policy_rom import compile_rom

HEADER = ('family lead edges scan_bytes indexed_bytes directory_bits '
          'decisions scan_rows indexed_rows offsets scan_words indexed_words '
          'peak_scan_rows peak_indexed_rows peak_scan_words peak_indexed_words '
          'extra_word_decisions changed_scan_words changed_indexed_words').split()


def paths(edges):
    """Retain the union of every path ending in a wait."""
    table = {():None}
    keys = []
    needed = set()
    for line in edges:
        parent,slot,bits,act = line.split()
        path = keys[int(parent)-1] if int(parent) else ()
        path += ((int(slot),bits),)
        keys.append(path)
        table[path] = act
        if act=='W':
            needed.update(path[:k] for k in range(1,len(path)+1))
    return {key:table[key] for key in keys if key in needed}


def oracle(tree,job,lead,run,indexed):
    # Reconstruct breadth-first order from observation histories. Never
    # inspect the packed bytes or use the compiler's numeric node IDs.
    rows = list(tree)
    if indexed:
        for depth in range(1,max(map(len,tree),default=0)+1):
            current = [p for p in rows if len(p)==depth]
            if depth==1:
                order = current
            else:
                order.extend(sorted(current,key=lambda p:order.index(p[:-1])))
        rows = order if tree else []
    n = len(rows)
    width = n.bit_length()
    directory = max(0,n-1) if indexed else 0
    stride = lead+5+(0 if indexed else width)
    offers = {t:s for t,a,_,s,*_ in run['wire'] if a in ('hold','take')}
    history = ()
    accesses = []
    miss = -1
    for t,*_,event in run['issue_audit']:
        if t<job.begin:
            continue
        if miss>=0:
            accesses.append([0,0,0])
            continue
        words = set()
        offsets = probes = 0
        state = rows.index(history)+1 if history else 0
        for i in (state-1,state):
            if 0<=i<directory:
                words.update(b//32 for b in range(i*width,(i+1)*width))
                offsets += 1
        bits = ''.join(job.ready[u%64] for u in range(t,t+lead+1))
        target = history+((offers.get(t,-1),bits),)
        for i,path in enumerate(rows):
            if indexed and path[:-1]!=history:
                continue
            probes += 1
            start = directory*width+i*stride
            words.update(b//32 for b in range(start,start+stride))
            if path==target:
                break
        if target not in tree or (tree[target]=='B')!=(event not in ('issue','defer')):
            miss = t-job.begin
        accesses.append([probes,offsets,len(words)])
        history = target
    return miss,accesses


def profile(binary,job,cut,lead,blob):
    raw = fixture(job,cut,lead,blob)
    result = json.loads(subprocess.check_output([binary.with_name('preview'),'--profile'],
                                                 input=raw,text=True,timeout=15))
    return result.pop('fallback'),result.pop('accesses'),result


def measure(binary,index,lead,edges,jobs,runs,cut):
    tree = paths(edges)
    n = len(tree)
    images = [compile_rom(edges,lead,'pruned',indexed=flag)[0] for flag in (False,True)]
    bits = max(0,n-1)*n.bit_length()
    require(len(images[0])==4+(n*(lead+5+n.bit_length())+7)//8 and
            len(images[1])==4+(bits+n*(lead+5)+7)//8,'packed length')
    # Reuse the one-bit stress rule from the storage experiment.
    base = jobs[0]
    mask = list(base.ready)
    flip = base.begin+(2 if lead==63 else lead+2)
    mask[flip] = str(1-int(mask[flip]))
    changed = replace(base,ready=''.join(mask))
    scan,indexed = [],[]
    details = []
    for j,expected in zip([*jobs,changed],[*runs,None],strict=True):
        pair = []
        for k,blob in enumerate(images):
            miss,log,run = profile(binary,j,cut,lead,blob)
            if expected is None:
                _,waits = follow(j,lead,edges,run)
                expected = capture(binary,j.count,j.flight,j.ready,cut,j.guard,j.bits,j.rotate,waits)[2]
            require(run==expected,'packed replay diverged')
            require((miss,log)==oracle(tree,j,lead,run,k),'incorrect lookup accounting')
            pair.append(log)
        details.append(dict(begin=j.begin,miss=miss,scan=pair[0],indexed=pair[1]))
        if j is not changed:
            scan.extend(pair[0])
            indexed.extend(pair[1])
    def total(items,i):
        return sum(x[i] for x in items)
    def peak(items,i):
        return max(x[i] for x in items)
    row = [index,lead,n,len(images[0]),len(images[1]),bits,len(scan),
           total(scan,0),total(indexed,0),total(indexed,1),total(scan,2),total(indexed,2),
           peak(scan,0),peak(indexed,0),peak(scan,2),peak(indexed,2),
           sum(b[2]>a[2] for a,b in zip(scan,indexed,strict=True)),total(pair[0],2),total(pair[1],2)]
    return row,details


def records(page):
    return json.loads(page.split('id="records">')[1].split('</script>')[0])


def family(binary,data,index):
    jobs = worlds(index)
    cut = GRID[index][0][1]
    cache = {}
    row,detail = data[index]
    require(row[0]==index,'family mismatch')
    for lead,p in zip(LEADS,detail['policies'],strict=True):
        require(p['lead']==lead,'lead mismatch')
        runs = []
        for j,w,c in zip(jobs,p['waits'],p['cycles'],strict=True):
            key = j,tuple(w)
            if key not in cache:
                cache[key] = capture(binary,j.count,j.flight,j.ready,cut,j.guard,j.bits,j.rotate,w)[2]
            require(cache[key]['stats']['cycles']==c,'witness changed')
            runs.append(cache[key])
        edges = certificate(jobs,runs,lead)
        yield measure(binary,index,63 if lead is None else lead,edges,jobs,runs,cut)


def outputs(binary,page):
    data = records(page)
    buf = io.StringIO()
    writer = csv.writer(buf,lineterminator='\n')
    writer.writerow(HEADER)
    for i in range(len(GRID)):
        for row,_ in family(binary,data,i):
            writer.writerow(row)
    yield 'directory.csv',buf.getvalue()


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--check',action='store_true')
    group.add_argument('--capture',type=int,choices=range(len(GRID)),metavar='FAMILY')
    args = parser.parse_args()
    binary = ROOT/'build/arrayscope'
    page = (ROOT/'preview.html').read_text()
    if args.capture is not None:
        print(json.dumps([dict(summary=dict(zip(HEADER,row)),traces=detail)
                          for row,detail in family(binary,records(page),args.capture)]))
    else:
        for name,text in outputs(binary,page):
            if args.check:
                require((HERE/name).read_bytes()==text.encode(),name+' differs')
                print('Verified',name)
            else:
                (HERE/name).write_bytes(text.encode())
