"""Collect equal-prefix C++ alternatives for the timing window viewer."""
from itertools import product
import json
from disturbance import ROOT, WAITS, capture, read


def collect(binary):
    rows = []
    for key in product(range(6),range(2),range(5)):
        clean = capture(binary,key)
        targets = [e['cycle'] for e in clean['trace'][:9] if read(e)]
        for tick in [None,*targets]:
            run = capture(binary,key,tick,repeat=6)
            reset = run['reset_at']
            samples = ''.join(str(int(read(e))) for e in run['trace'][:12])
            times = []
            for wait in range(3):
                other = capture(binary,key,tick,fixed=wait)
                if run['trace'][:reset+1]!=other['trace'][:reset+1]:
                    raise ValueError('unmatched prefixes')
                times.append(len(other['trace']))
            obs = run['observation']
            if obs['history']!=clean['observation']['history'] or len(run['trace'])!=times[WAITS[obs['index']]]:
                raise ValueError('incorrect reconstruction')
            rows.append(dict(key=key,tick=tick,samples=samples,reset=reset,times=times))
    return rows


def outputs(binary):
    yield 'windows.js','const windows = '+json.dumps(collect(binary),separators=(',',':'))+';\n'


if __name__=='__main__':
    for name,data in outputs(ROOT/'build/arrayscope'):
        (ROOT/'examples'/name).write_text(data)
