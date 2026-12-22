"""Compare slot priority with an independent capacity bound after reset."""
import argparse
import csv
import io
from itertools import product
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0,str(ROOT))
from examples.guard_study import A,B,args
from verify import recycle, residency, stores, wire
from verify.edges import require
from verify.slot_bound import earliest, rotated

MASKS = ('1','10','11000','11100000')
DELAYS = (1,2,4)
CUTS = (0,22,25,26,28)
WINDOWS = (1,4,8,13,15,16,20,26,29,30,32)
FIELDS = ('mask','flight','reset','guard','bits','entries','floor','fixed','rotated',
          'fixed_bound','rotated_bound','fixed_prefix','rotated_prefix','first_shift')


def workload(cut):
    return ''.join('1 32 1\n'+' '.join(map(str,[A[0]+i,*A[1:]]))+'\n'+
                   '\n'.join(map(str,B))+'\n' for i in range(3 if cut else 2))


def decode(run,cut,latency,mask,bound,bits,rotate):
    require(run.get('rotate_slots',False) is rotate and
            run['guard']==dict(lifetime=bound,bits=bits) and
            run['return_path']['resets']==([0,cut] if cut else [0]) and
            run['return_path']['latency']==[latency] and run['responses']['mask']==mask,
            'wrong configuration')
    wire.check(run)
    log = run['wire']
    issues = [(t,s,q) for t,act,tag,s,q,_ in log if act=='issue']
    ends = [(t,s,q) for t,act,tag,s,q,_ in log if act in ('take','drop')]
    require([x[1:] for x in issues]==[x[1:] for x in ends], 'FIFO mismatch')
    timeline = [(i[0],t[0]) for i,t in zip(issues,ends)]
    old = [r for r in timeline if r[0]<cut]
    final = timeline[len(old):]
    require(len(final)==32 and final[-1][1]+3==run['stats']['cycles'],'bad final job')
    lower = earliest(cut+17,32,latency,mask,bound,bits,[t for _,t in old])
    require(all(i>=x and t>=y for (i,t),(x,y) in zip(final,lower)),'below capacity bound')
    if rotate:
        require((old,final)==rotated(cut,latency,mask,bound,bits),'wrong rotating calendar')
        require(all((s,q)==(j%2,(j//2)%(1<<bits)) for j,(_,s,q) in enumerate(issues)),
                'rotation broke across reset')
    return old,final,lower[-1][1]+3


def capture(binary,mask,latency,cut,bound,bits,rotate):
    require(isinstance(mask,str) and len(mask)<=64 and '1' in mask and set(mask)<=set('01')
            and all(type(x) is int for x in (latency,cut,bound,bits))
            and 1<=latency<=64 and (cut==0 or 18<=cut<=32) and 1<=bound<=64
            and bits in range(4) and type(rotate) is bool,'invalid capture parameters')
    flags = args(bound,bits,(latency,),mask)
    if cut:
        flags[flags.index('--reset-list')+1] = f'0,{cut}'
    raw = workload(cut)
    run = json.loads(subprocess.check_output(
        [binary,*flags,'--audit-issue','1','--rotate-slots',str(int(rotate))],
        input=raw,text=True,timeout=15))
    jobs = stores.jobs_from(raw,3 if cut else 2)
    recycle.check(run)
    require(not residency.check(run,jobs)['mismatches'],'operand mismatch')
    audit = stores.audit(run,jobs)
    require(not any(audit[k] for k in ('first_store','visible_errors','snapshot_drift')),
            'store mismatch')
    require(run['c']==[[-77568+127*(len(jobs)-1)]],'incorrect dot product')
    return decode(run,cut,latency,mask,bound,bits,rotate),run


def compare(binary,mask,latency,cut,bound,bits):
    fixed,turn = [capture(binary,mask,latency,cut,bound,bits,r)[0] for r in (False,True)]
    floor = earliest(cut+17,32,latency,mask,0,0)[-1][1]+3
    first = next((j for j,(a,b) in enumerate(zip(fixed[1],turn[1]),1) if a!=b),0)
    return [mask,latency,cut,bound,bits,2<<bits,floor,fixed[1][-1][1]+3,
            turn[1][-1][1]+3,fixed[2],turn[2],len(fixed[0]),len(turn[0]),first]


def sweep(binary):
    for case in product(MASKS,DELAYS,CUTS,WINDOWS,range(4)):
        yield compare(binary,*case)


def page(data):
    return (HERE/'rotation.template').read_text().replace('ROTATION_TABLE',data)


def outputs(binary):
    out = io.StringIO()
    writer = csv.writer(out,lineterminator='\n')
    writer.writerow(FIELDS)
    writer.writerows(sweep(binary))
    yield 'rotation.csv',out.getvalue()
    yield '../rotation.html',page(out.getvalue())


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--check',action='store_true')
    mode.add_argument('--capture',nargs=6,metavar=('MASK','FLIGHT','RESET','GUARD','BITS','POLICY'))
    opts = parser.parse_args()
    exe = ROOT/'build/arrayscope'
    if opts.capture:
        mask,latency,cut,bound,bits,policy = opts.capture
        try:
            require(policy in ('fixed','rotate'),'use fixed or rotate')
            print(json.dumps(capture(exe,mask,int(latency),int(cut),int(bound),
                                     int(bits),policy=='rotate')[1]))
        except ValueError as err:
            parser.error(str(err))
    else:
        for name,content in outputs(exe):
            path = HERE/name
            if opts.check:
                require(path.read_bytes()==content.encode(),f'{name} differs')
                print('Verified',name)
            else:
                path.write_bytes(content.encode())
