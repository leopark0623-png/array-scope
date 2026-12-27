"""Sweep cancellation through an entire job and try to reuse its first staged word."""
import argparse
from dataclasses import replace
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.cell_trace import calendar, control, measure, reference, require, run, scenario
from examples.payload import experiment
from verify.cell_trace import diagnostic
from verify.generations import audit

PROBE = ROOT/'build/origins'
DATA = ROOT/'examples/generations-data.js'
CFG = replace(scenario(8),words=1,first=24)


def mutant(folder):
    """Keep the first C[0,0] across Restart in a disposable two-job model."""
    src = Path(folder)/'src'
    shutil.copytree(ROOT/'src',src)
    path = src/'split_k.cpp'
    old = 'if (last) output[j+i]=OutputWord{pair[i],clk.restarts,clk.cycle-1,j+i};'
    new = '''if (last) {
                    static OutputWord saved;
                    OutputWord fresh{pair[i],clk.restarts,clk.cycle-1,j+i};
                    if (j+i==0 && saved.edge<0) saved=fresh;
                    output[j+i]=(j+i==0 ? saved : fresh);
                }'''
    code = path.read_text()
    require(code.count(old)==1,'staging site changed')
    path.write_text(code.replace(old,new))
    binary = src/'fault'
    subprocess.run([*shlex.split(os.environ.get('CXX','c++')),'-std=c++17','-O2',
                    '-DARRAYSCOPE_COUPLED','-DARRAYSCOPE_RESIDUE22','-DARRAYSCOPE_CELL_TRACE',
                    '-DARRAYSCOPE_ORIGINS',str(path),'-o',str(binary)],check=True)
    return binary


def inputs(cut, paced, equal):
    edges = () if cut is None else (cut,)
    args,opts = experiment([(3,7,2,3)]*(1+len(edges)),edges,tags=(2,4,1))
    # (-A)(-B) equals AB. (-A)B gives a value-sensitive control.
    a,b,d,budget = args
    def negate(matrix):
        return [[-x for x in row] for row in matrix]
    args = negate(a), negate(b) if equal else b, d, budget
    opts['replace'] = ('overlap','00000001',*opts['replace'][2:])
    if paced:
        opts['masks'] = ('1','001','0001')
    return args,opts


def replay(cut, paced, equal, binary):
    args,opts = inputs(cut,paced,equal)
    baseline,_ = control(args,opts)
    clean = measure(args,opts,baseline,CFG,PROBE)
    ordinary = measure(args,opts,baseline,CFG)
    require({k:v for k,v in clean.items() if k not in ('updates','origins')}==ordinary,
            'probe changed model behavior')
    healthy = audit(clean,args,opts)
    require(not healthy['wrong'] and not healthy['misrouted'], 'clean model failed')
    bad = run(*args,**opts,observe='data',binary=binary,capture=CFG.prefix(),
              service=CFG.service,peer=CFG.peer,sink_bits=8)
    require(bad.keys()==clean.keys() and all(bad[k]==clean[k] for k in clean.keys()-{'c','origins'}),
            'fault changed upstream behavior')
    result = audit(bad,args,opts)
    old,new = result['jobs']
    exposed = old['first'] is not None
    require(result['misrouted']==([0] if exposed else []) and
            result['wrong']==([0] if exposed and not equal else []), 'unexpected stale word')
    require(old['cancel']==cut and new['products']==42 and new['staged']==6, 'missing work')

    beats = list(reference(args,opts,CFG))
    require(beats==clean['beats'], 'descriptor mismatch')
    # Drop only the final accepted byte in a copy of the observation.
    end = max(t for t,b in enumerate(beats) if b[2:] == [1,1])
    gap = beats.copy()
    gap[end] = [-1,0,0,0]
    require(diagnostic(beats,gap)==dict(first=end,status='mismatch') and
            diagnostic(beats,beats)['status']=='complete', 'observer mismatch')
    return dict(cut=cut, products=old['products'], merges=old['merges'], staged=old['staged'],
                old=old['first'][0] if exposed else None, install=new['install'],
                fresh=new['first'][0], publish=new['publish'], record=end,
                owner=bad['origins'][0][0], value=bad['c'][0], expected=clean['c'][0])


def sweep(binary, paced):
    args,opts = inputs(None,paced,True)
    events = calendar(*args,**opts)['events']
    first = next(t for t,e in enumerate(events) if e[0]=='I')+1
    rows = []
    for cut in range(first,len(events)):
        same = replay(cut,paced,True,binary)
        other = replay(cut,paced,False,binary)
        value = other.pop('value')
        require(other=={k:v for k,v in same.items() if k!='value'}, 'input-dependent timing')
        rows.append(dict(same,different=value))
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write',action='store_true')
    parser.add_argument('--cut',type=int)
    parser.add_argument('--paced',action='store_true')
    parser.add_argument('--different',action='store_true')
    opts = parser.parse_args()
    if opts.cut is not None:
        args,kw = inputs(None,opts.paced,True)
        if opts.write or not 6<=opts.cut<len(calendar(*args,**kw)['events']):
            parser.error('select a replacement after installation through the ready edge')
        with TemporaryDirectory() as folder:
            print(json.dumps(replay(opts.cut,opts.paced,not opts.different,mutant(folder)),indent=2))
        return
    if opts.paced or opts.different:
        parser.error('specify --cut for a single replay')
    with TemporaryDirectory() as folder:
        binary = mutant(folder)
        data = {name:sweep(binary,name=='paced') for name in ('full','paced')}
    js = 'const generationData = '+json.dumps(data,separators=(',',':'))+';\n'
    if opts.write:
        DATA.write_text(js)
    require(DATA.read_text()==js, 'stale replacement data')
    for name,rows in data.items():
        stale = [r['cut'] for r in rows if r['owner']==0]
        print(name,len(rows),'cuts per input, stale at',stale)


if __name__=='__main__':
    main()
