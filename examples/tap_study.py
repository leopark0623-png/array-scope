"""Distinguish two software faults with identical post-edge observations."""
import argparse
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from cache_study import PATH, ARGS
from mutations import replace_once
from verify import pins, tap, edges, replay as raw
from verify.edges import require


def inject(folder):
    # Only this temporary executable has fault controls.
    for name in ('main.cpp', *sorted(p.name for p in (ROOT/'src').glob('*.hpp'))):
        src = (ROOT/'src'/name).read_text()
        if name=='model.hpp':
            src = replace_once(src,'namespace arrayscope {','''#include <cstdlib>
namespace arrayscope {
inline bool mux_fault = std::getenv("TEST_PREFETCH") != nullptr;
inline bool latch_fault = std::getenv("TEST_LATCH") != nullptr;''')
            anchor = '                pe.east = west;'
            # Toggle the upper nibble of an INT8, then decode the signed value.
            src = replace_once(src,anchor,anchor+'''
                if (latch_fault && t.i==1 && t.j==1 && t.a_hit && step==0 && !r && !c) {
                    int bits = (pe.east.value & 255) ^ 240;
                    pe.east.value = bits >= 128 ? bits-256 : bits;
                }''')
        if name=='stream.hpp':
            anchor = '                mesh.tick_cached(p.k,t,step,inputs);'
            src = replace_once(src,anchor,'''                if (mux_fault && t.a_hit && !step && port.early && port.panel=='A') {
                    Panels wrong = inputs;
                    wrong.a.at(0) = std::int8_t(port.bytes.at(0));
                    mesh.tick_cached(p.k,t,step,wrong);
                } else {
                    mesh.tick_cached(p.k,t,step,inputs);
                }''')
        (folder/name).write_text(src)
    compiler = shlex.split(os.environ.get('CXX','c++'))
    flags = shlex.split(os.environ.get('CXXFLAGS','-std=c++17 -O2'))
    exe = folder/'fault'
    subprocess.run([*compiler,*flags,folder/'main.cpp','-o',exe],check=True,timeout=120)
    return exe


def capture(exe,factor,mode):
    env = os.environ.copy()
    for bit,name in enumerate(('TEST_PREFETCH','TEST_LATCH')):
        env.pop(name,None)
        if mode & (1<<bit):
            env[name] = '1'
    job = (ROOT/'examples'/f'cache-{factor}.txt').read_text()
    return json.loads(subprocess.check_output([exe,*ARGS,'--tap','1'],input=job,text=True,
                                              env=env,timeout=15))


def study(binary, out=None):
    records = []
    with TemporaryDirectory(dir=ROOT/'build') as folder:
        mutant = inject(Path(folder))
        for factor in (0,1):
            jobs = [([[-7,4],[9,-3]],[[3,factor],[2,5]])]
            base = capture(binary,factor,0)
            require(base==capture(mutant,factor,0),'mutant control changed')
            runs = [base]
            for mode,name in enumerate(('clean','prefetch','latch','both')):
                if mode:
                    runs.append(capture(mutant,factor,mode))
                run = runs[mode]
                replay,expected,csv = pins.replay(run,jobs,PATH)
                report,actual = tap.audit(run,replay)
                bad_input,bad_latch = bool(mode&1),bool(mode&2)
                # Replay only the captured lanes in a clean process. Compare to
                # both the planned operands and the observed registers.
                recreated = raw.drive(run['size'],actual)
                case = raw.decode(run['size'],actual)
                require(edges.compare(case,recreated)['first'] is None,'raw replay failed')
                planned = edges.compare(replay['case'],recreated)
                recorded = edges.compare(case,csv)
                for result,fault in ((planned,bad_input),(recorded,bad_latch)):
                    require(result['mismatches']==int(fault)*(1+factor),'wrong replay count')
                    if fault:
                        first = result['first']
                        require(first['clock']==7 and first['fields']==
                                (['east','sum'] if factor else ['east']),'wrong replay edge')
                different = bad_input!=bad_latch
                require((report['input_errors'],report['latch_errors'])==(bad_input,bad_latch)
                        and (expected!=actual)==bad_input,'wrong classification')
                require((run['c']!=base['c'])==(different and factor==1)
                        and bool(replay['first'])==different,'wrong masking outcome')
                for first in (report['first_input'],report['first_latch']):
                    if first:
                        require((first['cycle'],first['side'],first['lane'])==(16,'west',0),
                                'fault moved')
                if bad_input:
                    src = report['first_input']['source']
                    require((src['accepted'],src['byte'],src['fill_tile'])==(4,9,1),'bad source')
                event = run['trace'][16]
                require(event['ready'] and event['early'] and event['panel']=='A' and
                        event['target']==3 and event['data']=='f9','prefetch moved')
                idx = next(i for i,x in enumerate(run['boundary']) if x['cycle']==16)
                records.append(dict(factor=factor,mode=name,
                                    west=run['boundary'][idx]['lanes'][0][1],
                                    east=run['inspection'][idx]['cells'][0][1],
                                    result=run['c'][1][1],input_errors=report['input_errors'],
                                    latch_errors=report['latch_errors']))
                if out:
                    prefix = out/f'{factor}-{name}'
                    prefix.with_suffix('.json').write_text(json.dumps(run)+'\n')
                    prefix.with_suffix('.txt').write_text(actual)
                    prefix.with_suffix('.csv').write_text(csv)
                    prefix.with_suffix('.replayed.csv').write_text(recreated)
                    if mode==0:
                        (out/f'{factor}-case.json').write_text(json.dumps(replay['case'])+'\n')
            # Even the complete bus, all registers and all output bytes are ambiguous.
            for i,j in ((0,3),(1,2)):
                require({k:v for k,v in runs[i].items() if k!='boundary'}==
                        {k:v for k,v in runs[j].items() if k!='boundary'},'unexpected difference')
    return records


def outputs(binary):
    with TemporaryDirectory(dir=ROOT/'build') as folder:
        out = Path(folder)
        yield 'tap.js','window.tapRows='+json.dumps(study(binary,out),indent=2)+';\n'
        for suffix in ('txt','csv'):
            yield 'cancel.'+suffix,(out/('1-both.'+suffix)).read_text()


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,help='new directory for raw records, vectors and CSV')
    args = parser.parse_args()
    if args.out:
        args.out.mkdir()
    for row in study(ROOT/'build/arrayscope',args.out):
        print(json.dumps(row))
