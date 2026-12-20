"""Compare reset edges for three jobs sharing two output banks."""
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from verify.retention import check
from test_model import encode

JOBS = [([[1,-2],[3,4]],[[5,6,7],[8,9,10]]),
        ([[1,2,3],[4,5,6],[7,8,9]],[[-1,2,-3,4],[5,6,7,8],[9,10,11,12]]),
        ([[-128,127],[2,3],[4,5],[6,7]],[[1,2],[3,-4]])]
OPTS = (2,'snake',3,3,6,0,'01','01','001')


def flags(opts,reset):
    keys = ('size','order','cache','bandwidth','stage','stalls','read-ready','write-ready','commit-ready')
    args = '--resume 1 --replace 1 --trace 1 --retain 1 --audit-output 1'.split()
    for key,value in zip(keys,opts):
        args.extend(['--'+key,str(value)])
    return args+['--reset-at',str(reset)]


def inputs(jobs):
    return ''.join(encode(*job) for job in jobs)


def capture(binary,jobs,opts,reset,limit=None):
    args = flags(opts,reset)
    if limit is not None:
        args += ['--capacity',str(limit)]
    run = json.loads(subprocess.check_output([binary,*args],input=inputs(jobs),text=True,timeout=15))
    check(run,jobs,opts,reset)
    return run


def outputs(binary):
    yield 'retain.txt',inputs(JOBS)
    cases = []
    for t in (33,70,92,93):
        r = capture(binary,JOBS,OPTS,t,96)
        fields = ('phase','generation','visible_bytes','pending','cache_bytes','fill','reserved_bytes')
        cases.append(dict(reset=t,capacity=r['footprint']['capacity'],
                          steps=[[e[k] for k in fields] for e in r['trace']]))
    yield 'retain.js','const retained = '+json.dumps(cases,separators=(',',':'))+';\n'


if __name__=='__main__':
    for name,body in outputs(ROOT/'build'/'arrayscope'):
        print(name,body[:100])
