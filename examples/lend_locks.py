"""Check the remaining delayed second replies against raw port samples."""
from collections import Counter
from dataclasses import replace
from itertools import islice
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.parity_panel import cases
from examples.read_delay import capture
from examples.replay_size import FLAGS,WATCH
from examples.rolling_panel import records,times
from verify.edges import require
from verify.ingress import decode


def classify(n,packed):
    flag = FLAGS[packed]
    counts = Counter()
    it = (replace(c,first=0,second=1,mask='1011') for c in cases())
    while batch := list(islice(it,48)):
        def run(mode):
            data = ''.join(replace(c,sharing=mode).line() for c in batch)
            out = subprocess.check_output([WATCH,flag,'--slow-read',str(n)],
                                          input=data,text=True,timeout=60)
            return records(out)
        for c,base,new in zip(batch,run('greedy'),run('lend'),strict=True):
            # Both policies have no prior duplicate before the first original.
            # Greedy cannot offer a duplicate before the second original.
            a,b = times(base)[0]
            (x,y),offers,done = times(new)
            require(a==x and b<=y,'invalid reference')
            if y==b:
                continue
            ev,raw = capture(replace(c,sharing='lend'),packed,n)
            require(ev==new,'observer effect')
            samples = decode(raw)
            require(offers[0]==b-1 and done[0]==b and y==b+1 and
                    samples[b-1].valid and not samples[b-1].ready and
                    samples[b].valid and samples[b].ready and
                    samples[b-1].packet()==samples[b].packet()==samples[a].packet(),
                    'not a locked copy')
            counts['locked'] += 1
    return counts['locked']


if __name__=='__main__':
    for n in (0,1):
        locked = [classify(n,p) for p in (False,True)]
        require(locked==([27,27] if n==0 else [18,17]),'changed lock population')
        print(n,locked,flush=True)
