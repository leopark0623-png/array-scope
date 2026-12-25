"""Check independent trace reads, including returns after the end marker."""
import argparse
from collections import Counter
from itertools import product
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.capture_fifo import source, MASKS
from verify.trace_reader import Case, BINARY, batch, delivery
from verify.diagnose import require

MODES = ('blind','reserve','serial')


def inputs(log,delays,retry):
    return tuple((t,tuple(fields),delays[i%len(delays)],retry)
                 for i,(t,fields) in enumerate(log))


def examples(log):
    records = inputs(log,(23,2,7),1)
    burst = inputs(log,(8,10,1),1)
    minimal = ((0,(1,1,1,1),3,1),(1,(1,1,1,1),1,1))
    setups = [(burst,2,'1'*12+'0'*12+'1'*4,()),
              (burst,2,'0'*12+'1'*16,()),
              (records,3,MASKS[1],(60,)),
              (minimal,1,'1',())]
    for rows,depth,ready,resets in setups:
        for mode in MODES:
            yield Case(rows,depth,mode,ready,resets)


def sweep(log,binary):
    # Keep one synthetic workload fixed across policies.
    counts = Counter()
    grid = list(product([(23,2,7),(8,1),(12,11),(2,8)],(2,3),('1',MASKS[1]),
                        (1,12,24),range(6,75)))
    for start in range(0,len(grid),64):
        cases = [Case(inputs(log,ds,retry),d,m,mask,(reset,))
                 for ds,d,mask,retry,reset in grid[start:start+64] for m in MODES]
        traces = batch(cases,binary)
        for _ in range(0,len(cases),3):
            b,r,s = next(traces),next(traces),next(traces)
            counts['comparisons'] += 1
            counts['blind failures'] += int(bool(b[-1][-1]))
            counts['earlier' if delivery(r)<delivery(s) else
                   'tie' if delivery(r)==delivery(s) else 'later'] += 1
            counts['tail'] += int(delivery(r)<len(r))
            counts['edges'] += len(b)+len(r)+len(s)
            counts['reserved clocks'] += delivery(r)
            counts['serial clocks'] += delivery(s)
    print(dict(counts))
    return counts


def main(write,binary):
    _,log = source()
    cases = list(examples(log))
    traces = list(batch(cases,binary))
    report = [(delivery(t),len(t)) for t in traces]
    print('marker and quiescence, or first overflow',report)
    require(report[:3]==[(None,23),(66,66),(81,81)],'changed overflow example')
    require(report[7]==(66,80),'changed late reply')
    require(report[9]==(None,4),'changed short witness')
    def save(name,text):
        path = ROOT/'examples'/name
        if write:
            path.write_text(text)
        require(path.read_text()==text,'stale '+name)
    save('reader.txt',''.join(c.encode()+'\n' for c in cases))
    save('reader-data.js','const readerData = '+json.dumps(
        [dict(depth=c.depth,mode=c.mode,ready=c.ready,trace=t)
         for c,t in zip(cases,traces,strict=True)],separators=(',',':'))+';\n')
    counts = sweep(log,binary)
    require(counts == Counter({'comparisons':3312, 'blind failures':627, 'earlier':2861,
                              'tail':84, 'edges':793074, 'reserved clocks':251408,
                              'serial clocks':319230, 'tie':451}), 'changed comparison grid')


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write',action='store_true')
    parser.add_argument('--binary',type=Path,default=BINARY)
    args = parser.parse_args()
    main(args.write,args.binary)
