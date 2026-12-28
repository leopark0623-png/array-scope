"""Run the controller with one shifted hold and sample independent activity."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from examples.masked import ARGS, HERE
from examples.mesh_phase_study import jobs, stream
from examples.mutations import replace_once
from verify import edges, mesh_phase, pins, replay, tap
from verify.edges import require
from verify.phase_evidence import diagnose, predict

MODES = ('ingress', 'corner', 'either')


@contextmanager
def instrument():
    # Private build of the unbanked, non-recycling path for this fixture only.
    # Sample state after each observed edge, without reading the enable.
    src = ROOT/'src'
    body = (src/'stream.hpp').read_text()
    body = replace_once(body, '#include <algorithm>', '''#include <algorithm>
#include <cstdlib>
#include <iostream>
#include "mesh_phase.hpp"''')
    body = replace_once(body, 'if (!cfg.inspect) return;\n        if ((captures.size()',
                        '''if (!cfg.inspect) return;
        const auto& corner = mesh.cells()[(t.h-1)*cfg.size+t.w-1];
        std::cerr << s.cycles << ' ' << mesh_phase(mesh,t,cfg.size)
                  << ' ' << (corner.count & 1) << '\\n';
        if ((captures.size()''')
    original = '''if (cfg.stalls && step%5 == 2) {
                    edge();
                    lookahead(id);
                    observe(mesh,t,id,resident,false);
                    read(staged,"stall",id,step);
                    if (cfg.recycle) account(resident,staged.size());
                }'''
    # A hold may move beyond the final advance but must still precede retirement.
    loop = 'for (int step=0;step<p.k+t.h+t.w-2;++step) {'
    body = replace_once(body, loop, '''const int target = std::atoi(std::getenv("TEST_TILE"));
            const int old_step = std::atoi(std::getenv("TEST_HOLD"));
            const int moved = old_step + std::atoi(std::getenv("TEST_DELTA"));
            auto pause_mesh = [&](int step) {
                edge();
                lookahead(id);
                observe(mesh,t,id,resident,false);
                read(staged,"stall",id,step);
                if (cfg.recycle) account(resident,staged.size());
            };
            ''' + loop)
    body = replace_once(body, original, '''if ((step%5 == 2 && !(id==target && step==old_step))
                    || (id==target && step==moved)) pause_mesh(step);''')
    end = 'mesh.retire(t,sums,p.k);'
    body = replace_once(body, end, '''if (id==target && moved==p.k+t.h+t.w-2) pause_mesh(moved);
            ''' + end)
    with TemporaryDirectory() as folder:
        tmp = Path(folder)
        (tmp/'stream.hpp').write_text(body)
        (tmp/'main.cpp').write_bytes((src/'main.cpp').read_bytes())
        exe = tmp/'controller'
        subprocess.run([*shlex.split(os.environ.get('CXX','c++')), '-std=c++17', '-I', str(src),
                        str(tmp/'main.cpp'), '-o', str(exe)], check=True, timeout=90)
        yield exe


def capture(exe, a, b, target=-1, step=0, delta=0):
    rows = [[len(a),len(b),len(b[0])], *a, *b]
    data = ''.join(' '.join(map(str,row))+'\n' for row in rows)
    env = dict(os.environ, TEST_TILE=str(target), TEST_HOLD=str(step), TEST_DELTA=str(delta))
    proc = subprocess.run([exe,*ARGS], input=data, text=True, env=env, capture_output=True, timeout=30)
    require(proc.returncode == 0, proc.stderr)
    return json.loads(proc.stdout), proc.stderr.splitlines()


def port(run):
    fields = ('valid','ready','panel','target','offset','data')
    return [tuple(e[key] for key in fields) for e in run['trace']]


def samples(run, records, case, mapping):
    # The normal residency audit requires the original stall schedule. Check
    # the changed run against explicit controls and the original panel map.
    source = pins.vectors(case)
    csv = replay.drive(case['size'], source)
    report = edges.compare(case, csv)
    require(not report['first'] and csv == edges.drive(case), 'packed replay drift')
    report['stream'] = mapping
    audit, actual = tap.audit(run, report)
    require(not audit['input_errors'] and not audit['latch_errors'] and actual == source,
            'boundary disagreement')
    phase, ingress, corner = [], [], []
    cursor = 0
    require(len(records) == len(run['inspection']) == len(run['boundary']), 'capture length')
    for i, (tile, control, count, grid, _) in enumerate(report['frames']):
        bus = mapping['absolute'][i]
        if control == 'R':
            require(bus is None, 'reset has a bus clock')
            previous = '0'
            phase.append('0')
            ingress.append('0')
            corner.append('0')
            continue
        clock, bit, lsb = records[cursor].split()
        f = run['inspection'][cursor]
        event = run['trace'][bus]
        require(int(clock) == bus == f['cycle'] == event['cycle'] and f['tile'] == tile and
                f['cells'] == grid and event['phase'] == ('mac' if control=='1' else 'stall')
                and event['step'] == count - int(control=='1'), 'stream disagreement')
        require(lsb in ('0','1'), 'invalid corner bit')
        phase.append(bit)
        corner.append(str(int(previous != lsb)))
        previous = lsb
        ingress.append(str(int(any(q >= 0 for q, _ in run['boundary'][cursor]['lanes']))))
        cursor += 1
    values = dict(ingress=''.join(ingress), corner=''.join(corner),
                  either=''.join(max(x,y) for x,y in zip(ingress,corner)))
    bits = ''.join(phase)
    require(bits+'\n' == mesh_phase.drive(case['size'], source), 'phase disagreement')
    packed = subprocess.check_output([ROOT/'build/replay',str(case['size']),'--activity'],
                                     input=source,text=True,timeout=30)
    require(packed == values['either']+'\n','packed activity drift')
    for mode in MODES:
        require((bits, values[mode]) == predict(case, mode)[:2], 'activity disagreement')
    return bits, values


def experiment(exe, a, b, fixtures):
    clean, records = capture(exe, a, b)
    require(clean == stream(a,b), 'instrumentation changed baseline')
    expected = [[sum(x*y for x,y in zip(row,col)) for col in zip(*b)] for row in a]
    require(clean['c'] == expected, 'reference product')
    base, source, _ = pins.replay(clean, [(a,b)])
    case, mapping = base['case'], base['stream']
    bits, activity = samples(clean, records, case, mapping)
    trials = []
    for t in range(len(bits)-1):
        tile, left, count, _, _ = base['frames'][t]
        right = base['frames'][t+1][1]
        if left+right not in ('10','01'):
            continue
        bus = mapping['absolute'][t]
        require(mapping['absolute'][t+1] == bus+1, 'nonadjacent clocks')
        run, records = capture(exe, a, b, tile, count, 1 if left=='0' else -1)
        require(run['c'] == expected and port(run) == port(clean), 'output or memory changed')
        changed = dict(size=case['size'], epochs=case['epochs'].copy())
        epoch = case['epochs'][tile]
        mask = epoch['enable']
        i = t-1-sum(1+len(e['enable']) for e in case['epochs'][:tile])
        changed['epochs'][tile] = dict(epoch, enable=mask[:i]+right+left+mask[i+2:])
        observed, shifted = samples(run, records, changed, mapping)
        damaged = bits[:t]+str(1-int(bits[t]))+bits[t+1:]
        require(observed == damaged, 'phase signatures differ')
        row = dict(tile=tile, clock=bus, replay=t, control=left+right, phase=observed[t:t+2],
                   memory=[str(int(v))+str(int(r)) for v,r,*_ in port(run)[bus:bus+2]])
        for mode in MODES:
            pair = [activity[mode], shifted[mode]]
            for sample, cause in zip(pair, ('bit','shift')):
                result = diagnose(case, observed, sample, mode)
                verdict = 'ambiguous' if pair[0]==pair[1] else cause
                require(result['verdict']==verdict and result['clock']==t, 'misdiagnosed')
            row[mode] = [x[t:t+2] for x in pair]
        if bus==29 and not any(map(any,a)) and not any(map(any,b)):
            require(source == (HERE/'phase-request.txt').read_text(), 'wrong baseline pins')
            require(pins.vectors(changed) == (HERE/'phase-early.txt').read_text(), 'wrong early pins')
            fixtures.update({'phase-observed.txt':observed+'\n',
                             'activity-bit.txt':activity['either']+'\n',
                             'activity-shift.txt':shifted['either']+'\n'})
        trials.append(row)
    return trials


def shallow(exe):
    """K=1 leaves a gap between the last input and the first corner product."""
    a,b = [[1],[2],[3]], [[4,-5,6]]
    clean = stream(a,b)
    base, _, _ = pins.replay(clean, [(a,b)])
    mapping = base['stream']
    pair = []
    for delta, mask in [(1,'111011'), (2,'111101')]:
        run, records = capture(exe,a,b,0,2,delta)
        require(clean['c']==run['c'] and port(clean)==port(run), 'shallow result drift')
        case = dict(size=3, epochs=[dict(a=a,b=b,enable=mask)])
        bits, signals = samples(run, records, case, mapping)
        pair.append((case,bits,signals))
    (request, original, before), (_, observed, after) = pair
    require(before==after and observed==original[:4]+'0'+original[5:], 'lost shallow ambiguity')
    require(diagnose(request, observed, after['either'])['verdict']=='ambiguous', 'gap missed')
    return dict(tile=0, clock=mapping['absolute'][4], replay=4, control='01', phase=observed[4:6],
                memory=[str(int(v))+str(int(r)) for v,r,*_ in port(clean)[mapping['absolute'][4]:][:2]],
                **{name:[before[name][4:6],after[name][4:6]] for name in MODES})


def study():
    fixtures = {}
    with instrument() as exe:
        series = [experiment(exe,a,b,fixtures) for _,a,b in jobs()]
        blind = shallow(exe)
    rows = series[-1]
    require(len(series)==4 and len(rows)==18 and all(r==rows for r in series),
            'unexpected dependence on operand values')
    scores = [sum(r[mode][0]!=r[mode][1] for r in rows) for mode in MODES]
    require(scores==[16,11,18], 'timing coverage drift')
    print('Four operand sets, 18 exchanges each. Distinct port traces 0, ingress, corner, either', scores)
    print('Shallow ambiguous pair at stream clock', blind['clock'])
    require(len(fixtures)==3,'missing clock 29')
    fixtures['evidence-data.js'] = 'const evidenceStudy='+json.dumps(rows+[blind], separators=(',',':'))+';\n'
    return fixtures


if __name__=='__main__':
    for name, text in study().items():
        require(text.encode()==(HERE/name).read_bytes(),'stale '+name)
