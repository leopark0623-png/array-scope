"""Reproduce persistent address errors with one comparison per accepted beat."""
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
sys.path.insert(0,str(ROOT))
from examples.mutations import replace_once

DATA = ROOT/'examples'/'lane_rotation.js'
EXE = ROOT/'build'/'arrayscope'
JOB = '8 1 8  1 2 -1 1 3 -4 1 2  4 5 6 7 8 9 10 11\n'
CASES = [(8,'1',-1),(8,'0001',-1),(8,'00000001',-1),(8,'0001',11),(5,'001',-1)]
MODES = (2,4,5,6)


@contextmanager
def variant():
    """Flip address bit 0 every time a selected tile-local byte is written."""
    src = ROOT/'src'
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)
        sink = replace_once((src/'sink.hpp').read_text(),'pending.data.at(index)',
                            'pending.data.at(offset == fault_offset ? (index ^ 1) : index)')
        setup = '''#include <cstdlib>
#include <string>
static const int fault_offset = std::stoi(std::getenv("AS_OFFSET"));
'''
        (folder/'sink.hpp').write_text(sink)
        (folder/'stream.hpp').write_text((src/'stream.hpp').read_text())
        (folder/'main.cpp').write_text(setup+(src/'main.cpp').read_text())
        exe = folder/'variant'
        subprocess.run([*shlex.split(os.environ.get('CXX','c++')),'-std=c++17',
                        '-I',str(src),str(folder/'main.cpp'),'-o',str(exe)], check=True)
        yield exe


def options(width,mask,reset):
    args = ['--resume','1','--size','2','--order','snake','--bandwidth',str(width),
            '--stalls','1','--write-ready',mask]
    if reset>=0:
        args += ['--reset-at',str(reset)]
    return args


def run(exe, flags, mode, target=-1, job=JOB):
    args = [exe,*flags,'--watch-address',str(mode)]
    return json.loads(subprocess.check_output(args, input=job, text=True, timeout=20,
                                              env=dict(os.environ,AS_OFFSET=str(target))))


def study():
    runs = []
    with variant() as exe:
        for width,mask,reset in CASES:
            flags = options(width,mask,reset)
            clean = run(EXE,flags+['--trace','1'],0)
            beats = [[e['cycle'],e['tile'],e['offset'],len(e['data'])//2]
                     for e in clean['trace'] if e['panel']=='C' and e['ready']]
            by_clock = {b[0]:i for i,b in enumerate(beats,1)}
            if len(by_clock)!=len(beats):
                raise ValueError('multiple accepted stores per clock')
            reports = []
            for mode in MODES:
                base = run(EXE,flags,mode)
                if base != run(exe,flags,mode) or base['c']!=clean['c']:
                    raise ValueError('clean variant differs')
                first = []
                for target in range(16):
                    result = run(exe,flags,mode,target)
                    watch = result['address_watch']
                    if (result['trace'] or result['stats']!=clean['stats'] or
                            watch['compared']!=len(beats)):
                        raise ValueError('comparison budget or timing changed')
                    f = watch['first']
                    number = by_clock[f['clock']] if f else 0
                    if f and (f['offset']!=target or f['actual']!=f['expected']^1):
                        raise ValueError('incorrect witness')
                    if mode>=4 and watch['first_beat']!=number:
                        raise ValueError('incorrect transfer index')
                    first.append(number)
                reports.append(first)
            runs.append(dict(width=width,mask=mask,reset=reset,beats=beats,first=reports,
                             cycles=clean['stats']['cycles']))
    return runs


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--update',action='store_true')
    args = parser.parse_args()
    results = study()
    for r in results:
        print(r['width'],r['mask'],r['reset'],len(r['beats']),r['cycles'],
              [(sum(bool(n) for n in row),max(row),r['beats'][max(row)-1][0]) for row in r['first']])
    content = 'const rotationStudy='+json.dumps(results,separators=(',',':'))+';\n'
    if args.update:
        DATA.write_text(content)
    elif DATA.read_text()!=content:
        parser.error('stale lane replay')
