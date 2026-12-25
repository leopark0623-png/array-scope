"""Observe a reset landing on either side of a result handshake."""
from pathlib import Path
import sys
import json

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.wide import workload
from verify.diagnose import diagnose, require
from verify.handoff import make_plan
from verify.posted import LogicalDelays
from verify.publication import publication
from verify.split_k import compare, expected, run


def scenario(mode,second=151):
    args = workload(5,5)
    a,b,d,_ = workload(3,5)
    small = ([[1,-2,3],[4,5,-6]],[[2,-3],[1,4],[-5,6]])
    opts = dict(refill='dual',queue=(6,(1,),'00001'),lane='rr',reset=(65,second),
                posted=('guarded',10,LogicalDelays((12,5,1,21,16,14,11)),'00001'),
                replace=(mode,'00000001',[(a,b),small],[d,1]))
    return args,opts


def emit(filename,data,write):
    path = ROOT/'examples'/filename
    if write:
        path.write_text(data)
    require(path.read_text()==data,'stale '+filename)


def record(name,obj,write):
    emit('handoff-'+name+'.json',json.dumps(obj,separators=(',',':'))+'\n',write)


def inject_cases(write):
    from wide_mutation import mutant
    args,opts = scenario('overlap')
    plan = make_plan(args,opts)
    record('plan',plan,write)
    good = run(*args,**opts,observe=True)
    require(good['commit']==[2,199] and good['discarded_bytes']==12,'boundary changed')
    require([r[0] for r in good['returns'] if r[2]=='R' and r[4]]==[99],'missing stale read')
    record('control',good,write)
    for fault in ('reset','prefix'):
        with mutant(fault) as exe:
            bad = run(*args,binary=exe,observe=True,**opts)
        # An output-only consumer accepts both of these defects.
        publication(bad,[args[:2],*opts['replace'][2]],opts['reset'],plan['ready'])
        require((bad['commit'],bad['c'])==(good['commit'],good['c']),'visible output changed')
        if fault=='reset':
            require(all(good[k]==v for k,v in bad.items() if k!='probes'),'expected masked fault')
            require(diagnose(bad,10,'both',plan)['status']=='unexplained','accepted single fault')
            for signal in ('reset','both'):
                fit = diagnose(bad,10,signal,plan,persistent=True)
                require(fit['candidates']==['never-clear-on-reset'],'lost persistent fault')
            print('Wait bit after each reset', [p[:2] for p in bad['probes'] if p[0] in opts['reset']])
        else:
            try:
                diagnose(bad,10,'bus',plan)
            except ValueError as error:
                if str(error)!='clock 31 job 0 M expected [-36, -47], got [-35, -47]':
                    raise
                print(error)
            else:
                raise ValueError('corrupt cancelled prefix escaped')
        record(fault,bad,write)


def sweep(write):
    rows = []
    different = []
    for second in range(66,161):
        row = []
        for mode in ('overlap','drain'):
            args,opts = scenario(mode,second)
            plan = make_plan(args,opts)
            job = run(*args,**opts,observe=True)
            compare(job,expected(*args,**opts))
            require(diagnose(job,10,'both',plan)['candidates']==['healthy'],'control mismatch')
            generation,clock = job['commit']
            require(generation==(2 if second<=(151 if mode=='overlap' else 159) else 1),
                    f'wrong winner at {second}')
            waits = [t for t,e in enumerate(job['events']) if e[:2]==['V',1] and not e[4]]
            row.append([generation,clock,job['discarded_bytes'],len(waits)])
        if row[0][0]!=row[1][0]:
            different.append(second)
        rows.append([second,*row])
    require(different==list(range(152,160)),'unexpected switch window')
    emit('handoff.js','const handoffs = [\n'+',\n'.join(map(json.dumps,rows))+'\n];\n',write)
    print('190 schedules checked. Different winners on reset clocks',different)


if __name__=='__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write',action='store_true')
    options = parser.parse_args()
    inject_cases(options.write)
    sweep(options.write)
