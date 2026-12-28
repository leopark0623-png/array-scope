"""Rebuild the split-word replay from production and temporary fault-injected C++ runs."""
import argparse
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
from examples.mutations import replace_once
from verify.port_capture import A, B, C, Job, audit, require

EXE = ROOT/'build'/'arrayscope'
DATA = ROOT/'examples'/'store_reference.js'
INPUT = '14 4 11 ' + ' '.join(str(x) for row in A+B for x in row)


@contextmanager
def mutant():
    """Change the producer only. Leave its comparisons and sink intact."""
    src = ROOT/'src'
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)
        source = (src/'stream.hpp').read_text()
        push = 'port.bytes.push_back((word >> (8*(x%4))) & 255u);'
        # A stable fault changes the byte as the offer is created. Its
        # selection is by stream position, independent of matrix coordinates.
        source = replace_once(source, push, push+'''
                    if (generation==0 && s.write_bytes+x-start == std::stoi(std::getenv("AS_TEST_BYTE")))
                        port.bytes.back() ^= 1;''')
        # A separate transient toggles twice, after each of two refusals.
        anchor = 'if (loaded) input = Beat{};'
        source = replace_once(source, anchor, anchor+'''
            if (!fire && generation==0 && id==0 && sent==3 &&
                std::string(std::getenv("AS_TEST_PULSE"))=="1") port.bytes.at(1) ^= 1;''')
        (folder/'stream.hpp').write_text('#include <cstdlib>\n'+source)
        (folder/'main.cpp').write_text((src/'main.cpp').read_text())
        exe = folder/'mutant'
        subprocess.run([*shlex.split(os.environ.get('CXX', 'c++')), '-std=c++17',
                        '-I', str(src), str(folder/'main.cpp'), '-o', str(exe)], check=True)
        yield exe


def execute(job, mode, *, exe=EXE, index=-1, pulse=False, trace=False):
    args = [exe,'--resume','1','--size','4','--bandwidth',str(job.width),
            '--stage',str(job.stage),'--stalls','1','--read-ready',job.read,
            '--write-ready',job.write,'--watch-store','1','--check-store',str(mode),
            '--trace',str(int(trace)),'--inspect',str(int(trace))]
    if job.reset >= 0:
        args += ['--reset-at',str(job.reset)]
    env = dict(os.environ, AS_TEST_BYTE=str(index), AS_TEST_PULSE=str(int(pulse)))
    return json.loads(subprocess.check_output(args, input=INPUT, text=True, env=env, timeout=15))


def study():
    costs = []
    for width in range(1, 17):
        job = Job(width)
        base = execute(job, 0, trace=True)
        audit(job, base)
        dots = []
        for mode in (1, 2):
            live = execute(job, mode)
            result = live['store_reference']
            require(not live['trace'] and live['c'] == C and live['stats'] == base['stats']
                    and result['first'] is None, 'observer changed result')
            dots.append(result['dot_products'])
        costs.append([width,base['stats']['cycles'],*dots,result['peak_suffix_bytes']])

    samples = []
    with mutant() as exe:
        for label, index, pulse, reset in [('Clean',-1,False,-1),('Stable error',4,False,-1),
                                          ('Transient',-1,True,-1),('Reset at 35',4,False,35),
                                          ('Reset at 36',4,False,36)]:
            job = Job(3, reset=reset)
            run = execute(job, 2, exe=exe, index=index, pulse=pulse, trace=True)
            check = run['store_reference']
            watch = run['store_watch']
            rows = [[p['cycle'],p['phase'],p['offset'],p['data'],p['ready']]
                    for p in run['trace'][30:38]]
            samples.append(dict(label=label, rows=rows, stable=watch['first'],
                                error=check['first'], final=check['final_job_first'],
                                discarded=check['discarded_prefix_bytes'], result=run['c'][0][1]))
    return dict(costs=costs, samples=samples)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--update', action='store_true')
    args = parser.parse_args()
    result = study()
    for s in result['samples']:
        print(s['label'], s['stable'], s['error'], s['result'])
    content = 'const storeStudy='+json.dumps(result, separators=(',', ':'))+';\n'
    if args.update:
        DATA.write_text(content)
    elif DATA.read_text() != content:
        parser.error('stale store example')
