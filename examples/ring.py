"""Replay finite trace storage and count ambiguous returns separately from bad words."""
import argparse
from collections import Counter
from itertools import product
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.trace_reader import inputs, source, MASKS
from verify.trace_reader import BINARY, RingCase, batch, delivery, pack
from verify.diagnose import require

POLICIES = ('pin','commit','early')


def scenarios(log):
    same = [(i,(1,1,1,1)) for i in range(3)]
    yield inputs(same,(20,1,1),1),1,'1',(1,)
    yield inputs(same[:2]+[(5,same[2][1])],(2,1,1),1),1,'1',()
    yield inputs(same[:2],(1,1),1),1,'00001',(2,)
    yield inputs(log,(23,2,7),1),2,MASKS[1],(6,)


def score(case,trace):
    words = [pack(fields,i==len(case.records)-1)
             for i,(_,fields,_,_) in enumerate(case.records)]
    accepted = [r[7] for r in trace if r[6]>=0 and r[8]>r[6]]
    require(len(accepted)==len(words),'missing delivery')
    return {
        'live alias': any(r[16] for r in trace),
        'equal alias': any(r[16] and r[15]==words[r[3]] for r in trace),
        'changed stream': accepted!=words,
        'false marker': any(x>=2**31 for x in accepted[:-1]),
        'stale reuse': any(r[5] and r[14]!=r[3] for r in trace)
    }


def sweep(log,binary):
    counts = Counter()
    grid = list(product((1,2,3,8),((23,2,7),(8,1),(12,11)),('1',MASKS[1]),
                        (1,12),range(6,65)))
    for start in range(0,len(grid),40):
        cases = [RingCase(inputs(log,ds,retry),ready=mask,resets=(rst,),capacity=cap,policy=p)
                 for cap,ds,mask,retry,rst in grid[start:start+40] for p in POLICIES]
        traces = list(batch(cases,binary))
        for i in range(0,len(cases),3):
            pin,commit,early = traces[i:i+3]
            counts['pairs'] += 1
            counts['edges'] += len(pin)+len(commit)+len(early)
            for j,t in enumerate((pin,commit)):
                c = cases[i+j]
                result = score(c,t)
                require(not result['live alias'] and not result['changed stream'],'unsafe stream')
                counts[c.policy+' clocks'] += delivery(t)
                counts[c.policy+' blocked'] += sum(r[17]!=0 for r in t)
                counts[c.policy+' stale reuse'] += result['stale reuse']
            counts['faster' if delivery(commit)<delivery(pin) else
                   'slower' if delivery(commit)>delivery(pin) else 'tie'] += 1
            counts.update(score(cases[i+2],early))
    return counts


def main(write,binary):
    _,log = source()
    cases = [RingCase(rows,capacity=cap,ready=mask,resets=rst,policy=p)
             for rows,cap,mask,rst in scenarios(log) for p in POLICIES]
    traces = list(batch(cases,binary))
    data = [dict(capacity=c.capacity,policy=c.policy,trace=t,ready=c.ready,
                 words=[pack(r[1],i==len(c.records)-1) for i,r in enumerate(c.records)])
            for c,t in zip(cases,traces,strict=True)]
    for name,content in [('ring.txt',''.join(c.encode()+'\n' for c in cases)),
                         ('ring-data.js','const ringData = '+json.dumps(data,separators=(',',':'))+';\n')]:
        path = ROOT/'examples'/name
        if write:
            path.write_text(content)
        require(path.read_text()==content,'stale '+name)
    print('Policy, first accepted marker, drain clocks, flags')
    for c,t in zip(cases,traces,strict=True):
        print(c.policy,delivery(t),len(t),[k for k,v in score(c,t).items() if v])
    counts = sweep(log,binary)
    print(dict(counts))
    require(counts == Counter(pairs=2832,edges=668131,faster=167,tie=2665,**{
        "pin clocks":228773,"pin blocked":71278,"commit clocks":227511,
        "commit blocked":68844,"commit stale reuse":311,"live alias":1504,
        "changed stream":1504,"false marker":1164,"stale reuse":939}), "grid changed")


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write',action='store_true')
    parser.add_argument('--binary',type=Path,default=BINARY)
    args = parser.parse_args()
    main(args.write,args.binary)
