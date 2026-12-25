"""Reproduce identical external captures from two different C++ defects."""
import argparse
from collections import Counter
import json

from wide import designs, LogicalDelays, workload
from wide_mutation import ROOT, compare, expected, explain, mutant, run, witness
from verify.diagnose import SIGNALS, diagnose, require


def external(job):
    return {k:v for k,v in job.items() if k!='probes'}


def bit_only(job):
    return dict(external(job),probes=[[t,w] for t,w,_ in job['probes'] if job['events'][t][0]=='X'])


def emit(name,data,write):
    path = ROOT/'examples'/name
    if write:
        path.write_text(data)
    require(path.read_text()==data,'stale '+name)


def demo(write,reset_binary):
    args,opts = witness()
    with mutant('drop') as drop_binary:
        good = run(*args,observe=True,**opts)
        reset = run(*args,observe=True,binary=reset_binary,**opts)
        drop = run(*args,observe=True,binary=drop_binary,**opts)
        for binary,job in [(reset_binary,reset),(drop_binary,drop)]:
            compact = run(*args,observe='reset',binary=binary,**opts)
            require(compact==bit_only(job),'compact capture differs')
    compare(good,expected(*args,**opts))
    require(external(good)==run(*args,**opts),'observation changed behavior')
    require(external(reset)==external(drop) and reset['c']==good['c'],'witness changed')
    require(bit_only(reset)['probes']==[[65,1]] and bit_only(drop)['probes']==[[65,0]],
            'reset sample changed')
    data = {}
    for name,job in [('good',good),('reset',reset),('drop',drop)]:
        row = {s:diagnose(job,10,s) for s in SIGNALS}
        require(diagnose(external(job),10)==row['bus'] and
                diagnose(bit_only(job),10,'reset')==row['reset'],'hidden signal dependency')
        data[name] = dict(row,cycles=job['cycles'],value=job['c'],
                          bit=bit_only(job)['probes'][0][1])
        emit('diagnose-'+name+'.json',json.dumps(job,separators=(',',':'))+'\n',write)
    emit('diagnose.js','const diagnosis = '+json.dumps(data,indent=2)+';\n',write)
    print('Verified two identical external traces and one distinguishing reset bit.')


def sweep(binary):
    args,opts = witness()
    opts['reset'] = -1
    baseline = run(*args,**opts)
    total = baseline['cycles']
    counts = Counter()
    for t in range(total):
        opts['reset'] = t
        good = run(*args,observe=True,**opts)
        bad = run(*args,observe=True,binary=binary,**opts)
        compare(good,expected(*args,**opts))
        explain(good,'guarded',10)
        require(diagnose(good,10,'both')['candidates']==['healthy'],f'false alarm at {t}')
        # A reset at t preempts this edge's work, including a read completion.
        activated = baseline['events'][t][0]=='J'
        require(bit_only(bad)['probes']==[[t,int(activated)]],f'unexpected wait bit at {t}')
        truth = f'miss-reset@{t}' if activated else 'healthy'
        for mode in SIGNALS:
            result = diagnose(bad,10,mode)
            fits = result['candidates']
            require(truth in fits,f'lost {truth} with {mode}')
            if mode=='both':
                require(fits==[truth],f'not isolated at {t}')
            if activated:
                counts[mode+' '+result['status']] += 1
        if not activated:
            require(good==bad,f'unexpected change at {t}')
        else:
            counts['active'] += 1
            counts['external change'] += int(external(good)!=external(bad))
    require((total,counts['active'],counts['external change'],counts['bus ambiguous'],
             counts['slot ambiguous'],counts['reset isolated'])==(127,46,46,46,46,46),
            'reset sweep changed')
    print(total,'single reset placements, healthy and mutant each',dict(sorted(counts.items())))


def mixed():
    counts = Counter()
    for i,(mask,cols,inner,ds) in enumerate(designs(True)):
        slots = 1+i%13
        a,b,d,budget = workload(cols,inner)
        # Leave no local partials as we vary the number of eight-byte slots.
        args = (a,b,d,budget+8*(slots-10))
        for delays in (ds,LogicalDelays(ds)):
            opts = dict(refill='dual',queue=(6,(1,),mask),lane='rr',
                        posted=('guarded',slots,delays,mask),masks=('101','011','110'),
                        reset=(i%137,i%137+1) if i%3 else -1)
            job = run(*args,**opts,observe=True)
            compare(job,expected(*args,**opts))
            require(diagnose(job,slots,'both')['candidates']==['healthy'],'unexpected probe mismatch')
            report = diagnose(job,slots)
            require('healthy' in report['candidates'],'unexpected source mismatch')
            counts[report['status']] += 1
            counts['clocks'] += job['cycles']
    require(counts==dict(consistent=816,ambiguous=176,clocks=220404),'mixed sweep changed')
    print('Mixed controls',dict(sorted(counts.items())))


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write',action='store_true')
    parser.add_argument('--sweep',action='store_true')
    options = parser.parse_args()
    with mutant('reset') as binary:
        demo(options.write,binary)
        if options.sweep:
            sweep(binary)
            mixed()
