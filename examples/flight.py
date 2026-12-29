"""Compile a temporary faulty stream and verify the original execution on every sample."""
import argparse
from contextlib import contextmanager
from copy import deepcopy
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT),str(ROOT/'tests')]
from pin_study import record, capture, JOBS, policies, replace_once, MASKS
from verify import flight, pins
from verify.edges import require


@contextmanager
def injected():
    # Two different experiments. Change a real sum between MACs, or perturb
    # only a copy at the observation point to sweep first/last/held samples.
    with TemporaryDirectory(dir=ROOT/'build') as folder:
        tmp = Path(folder)
        for path in [ROOT/'src/main.cpp',*sorted((ROOT/'src').glob('*.hpp'))]:
            data = path.read_text()
            if path.name=='model.hpp':
                data = replace_once(data,'    void clear()', '''    void perturb(int delta) { grid[0].sum += delta; }
    void clear()''')
            if path.name=='stream.hpp':
                data = '#include <cstdlib>\n'+data
                # Test-only control fault. The same enable feeds the mesh and recorder.
                data = replace_once(data,'cfg.stalls && step%5 == 2',
                    'cfg.stalls && step%5 == (std::getenv("TEST_SHIFT_HOLD") ? 1 : 2)')
                anchor = 'mesh.tick_cached(p.k,t,step,inputs);'
                data = replace_once(data,anchor,anchor+'''
                if (generation==2 && id==2 && step<2) {
                    const int delta = std::atoi(std::getenv("TEST_DELTA"));
                    mesh.perturb(step==0 ? delta : -delta);
                }''')
                data = replace_once(data,'void observe(const Mesh& mesh,','void observe(Mesh mesh,')
                anchor = '        flight.sample('
                data = replace_once(data,anchor,'''        if (s.cycles==std::atoi(std::getenv("TEST_EDGE")))
            mesh.perturb(1);
'''+anchor)
            (tmp/path.name).write_text(data)
        flags = shlex.split(os.environ.get('CXXFLAGS','-std=c++17 -O2'))
        compiler = shlex.split(os.environ.get('CXX','c++'))
        exe = tmp/'fault'
        subprocess.run([*compiler,*flags,'-DARRAYSCOPE_FLIGHT',tmp/'main.cpp','-o',exe],
                       check=True,timeout=150)
        yield exe


def run(exe,delta=0,edge=-1,full=False,guard=None):
    with patch.dict(os.environ,TEST_DELTA=str(delta),TEST_EDGE=str(edge)):
        os.environ.pop('TEST_SHIFT_HOLD',None)
        return capture(exe,(0,0,0),tap=full,guard=guard,repeat=6,prepare=True,dual=True,priority=True,
                       masks=MASKS[:6]+("01",)+MASKS[7:],caps=policies()['pair'][1])


def study():
    base = record(ROOT/'build/arrayscope')
    frames = base['inspection']
    trace = base['trace']
    require((len(trace),len(frames),base['size'])==(485,52,2),'workload changed')
    require(any(e['valid'] and e['panel']=='C' and not e['ready'] for e in trace),
            'missing write backpressure')
    clean = run(ROOT/'build/flight')
    require(not flight.check(base,clean,JOBS),'unexpected trigger')
    require('inspection' not in clean and 'boundary' not in clean,'full capture enabled')
    with injected() as exe:
        for f in frames:
            t = f['cycle']
            glitch = run(exe,edge=t,full=True)
            require(flight.check(base,glitch,JOBS)==[t],'observation fault missed')
            expected = deepcopy(frames)
            expected[frames.index(f)]['cells'][0][4] += 1
            require(expected==glitch['inspection'],'wrong observation perturbation')
        print('Checked all',len(frames),'single-sample windows including',
              sum(s[3]==0 for s in clean['flight']['samples']),'holds')
        two = run(exe,delta=1,edge=442,full=True)
        require(flight.check(base,two,JOBS)==[368,442],'later fault overwrote first window')
        cases = []
        for delta in (0,1,257):
            short = run(exe,delta)
            full = run(exe,delta,full=True)
            require(short['flight']==full['flight'] and 'inspection' not in short,
                    'flight depends on inspection')
            require(all(x['c']==base['c'] for x in (short,full,clean)),'output changed')
            if not delta:
                require(short==clean,'temporary control differs')
            for x in (short,full):
                require(flight.check(base,x,JOBS)==([368] if delta==1 else []),'trigger drift')
            audit,_,_ = pins.replay(full,JOBS)
            require(audit['mismatches']==int(delta!=0),'wrong full mismatch count')
            if delta:
                issue = audit['stream']['issue']
                require(issue['cycle']==368 and issue['expected'][4]==6059 and
                        issue['observed'][4]==6059+delta,'fault moved')
            data = short['flight']
            cases.append(dict(delta=delta,trigger=data['trigger'],window=data['window'],
                              words=[s[4] for s in data['samples']],
                              sums=[f['cells'][0][4] for f in full['inspection']]))
            print('delta',delta,'trigger',data['trigger'],'window',[f['cycle'] for f in data['window']])
    return 'const flightData='+json.dumps(dict(cases=cases,reset=base['reset_at'],cycles=len(trace),
        tags=[s[:4] for s in clean['flight']['samples']]),separators=(',',':'))+';\n'


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--page',type=Path)
    args = parser.parse_args()
    result = study()
    require((ROOT/'examples/flight-data.js').read_bytes()==result.encode(),'stale experiment')
    if args.page:
        html = replace_once((ROOT/'flight.html').read_text(),
            '<script src="examples/flight-data.js"></script>','<script>\n'+result+'</script>')
        with args.page.open('x',encoding='utf8') as f:
            f.write(html)
