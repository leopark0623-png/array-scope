"""Enumerate every next mask pair after legal short advancing prefixes."""
from itertools import product
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from verify import pins, replay
from verify.edges import require


def sweep(limit=4):
    accepted = rejected = 0
    for h,w in product((1,2),repeat=2):
        prefixes = set()
        # Every depth greater than the prefix length looks identical up
        # to that length. Include all 128 allowed depths for clarity.
        for k in range(1,129):
            n = min(limit+1,h+w+k-2)
            epoch = dict(a=[[0]*k]*h,b=[[0]*w]*k,enable='1'*n)
            wave = pins.vectors(dict(size=2,epochs=[epoch])).splitlines()[1:]
            prefixes.update(tuple(wave[:i]) for i in range(1,len(wave)+1))
        for past in sorted(prefixes):
            if len(past)>limit+1:
                continue
            for left,top in product(range(4),repeat=2):
                trial = (*past,f'0 1 {h} {w} {left} {top} 0 0')
                raw = str(len(trial))+'\n'+'\n'.join(trial)+'\n'
                valid = trial in prefixes
                try:
                    case = replay.decode(2,raw)
                except ValueError:
                    require(not valid,raw)
                else:
                    require(valid and pins.vectors(case)==raw,raw)
                proc = subprocess.run([ROOT/'build/replay','2'],input=raw,text=True,
                                      capture_output=True,timeout=10)
                if valid:
                    require(proc.returncode==0 and len(proc.stdout.splitlines())==1+4*len(trial),raw)
                    accepted += 1
                else:
                    require(proc.returncode==2 and not proc.stdout,raw)
                    rejected += 1
    return dict(accepted=accepted,rejected=rejected)


if __name__=='__main__':
    print(sweep())
