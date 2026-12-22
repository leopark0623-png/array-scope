"""Measure serialized policy size and check packed execution against original paths."""
from dataclasses import replace
import json
import subprocess

from examples.launch_study import capture
from verify.edges import require
from verify.policy_rom import MODES,compile_rom

FIELDS = ['family','lead']+[f'{mode}_{k}' for mode in MODES for k in ('states','edges','bytes')]
FIELDS += ['flip_clock','first_miss','changed_cycles','immediate_cycles']


def fixture(job,cut,lead,blob):
    header = [job.count,cut,job.guard,job.bits,int(job.rotate),lead,len(blob)]
    return '\n'.join([' '.join(map(str,header)),blob.hex(),job.ready,
                      ' '.join(map(str,job.flight))])+'\n'


def execute(exe,job,cut,lead,blob):
    raw = fixture(job,cut,lead,blob)
    run = json.loads(subprocess.check_output([exe,'--rom'],input=raw,text=True,timeout=15))
    return run.pop('fallback'),run


def follow(job,lead,edges,run):
    """Walk the original certificate until an unknown observation, then never wait."""
    paths = {}
    for child,line in enumerate(edges,1):
        parent,slot,bits,action = line.split()
        paths[int(parent),int(slot),bits] = child,action
    offers = {t:s for t,a,_,s,*_ in run['wire'] if a in ('hold','take')}
    waits = []
    state = 0
    for t,*_,event in run['issue_audit']:
        if t<job.begin:
            continue
        mask = ''.join(job.ready[i%64] for i in range(t,t+lead+1))
        step = paths.get((state,offers.get(t,-1),mask))
        if step is None or (event in ('issue','defer'))!=(step[1]!='B'):
            return t-job.begin,tuple(waits)
        state,action = step
        if action=='W':
            waits.append(t)
    return -1,tuple(waits)


def measure(binary,index,jobs,cut,lead,edges,runs):
    exe = binary.with_name('preview')
    lead = 63 if lead is None else lead
    row = [index,lead]
    # Perturb one bit of RX 1 while retaining memory A and the reset prefix.
    base = jobs[0]
    flip = base.begin+(2 if lead==63 else lead+2)
    mask = list(base.ready)
    mask[flip] = '0' if mask[flip]=='1' else '1'
    changed = replace(base,ready=''.join(mask))
    require(changed not in jobs,'perturbation in training set')
    args = (changed.count,changed.flight,changed.ready,cut,changed.guard,changed.bits,changed.rotate)
    reference = None
    for mode in MODES:
        blob,stats = compile_rom(edges,lead,mode)
        row.extend(stats)
        for job,expected in zip(jobs,runs,strict=True):
            miss,observed = execute(exe,job,cut,lead,blob)
            require(observed==expected and (miss==-1 or mode in ('trim','pruned')),'training divergence')
        offset,actual = execute(exe,changed,cut,lead,blob)
        if reference is None:
            first,waits = follow(changed,lead,edges,actual)
            reference = capture(binary,*args,waits)[2]
            immediate = capture(binary,*args)[2] if waits else reference
        require(actual==reference and (mode in ('trim','pruned') or first==offset),'fallback divergence')
    return row+[flip,first+base.begin if first>=0 else -1,
                reference['stats']['cycles'],immediate['stats']['cycles']]
