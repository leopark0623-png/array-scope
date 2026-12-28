"""Reproduce bank address faults in a temporary C++ sink and compare tap policies."""
import argparse
from contextlib import contextmanager
from itertools import combinations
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
from examples.snapshot_check import EXE, FLAGS, JOB

DATA = ROOT/'examples'/'address_watch.js'


@contextmanager
def variant(domain=False):
    """Change the selected destination or exchange words after the last write."""
    src = ROOT/'src'
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)
        setup = '''
#include <cstdlib>
#include <string>
static const int target = std::stoi(std::getenv("AS_GENERATION"));
static int first_slot = std::stoi(std::getenv("AS_FIRST"));
static int second_slot = std::stoi(std::getenv("AS_SECOND"));
static const int span = std::stoi(std::getenv("AS_SPAN"));
static const bool late = std::stoi(std::getenv("AS_LATE"));
static int redirect_slot(int index, int generation) {
    if (late || generation != target) return index;
    const int slot = index / span;
    if (slot == first_slot) return span*second_slot + index%span;
    if (slot == second_slot) return span*first_slot + index%span;
    return index;
}
'''
        sink = replace_once((src/'sink.hpp').read_text(),'pending.data.at(index)',
                            'pending.data.at(redirect_slot(index,generation))')
        commit = 'published = std::exchange(pending,Bank{});'
        sink = replace_once(sink,commit,'''
        if (late && generation == target && first_slot >= 0)
            for (int i=0; i<span; ++i)
                std::swap(pending.data.at(first_slot*span+i),pending.data.at(second_slot*span+i));
        '''+commit)
        (folder/'sink.hpp').write_text(sink)
        (folder/'stream.hpp').write_text((src/'stream.hpp').read_text())
        driver = ROOT/'tests'/'address_domain.cpp' if domain else src/'main.cpp'
        (folder/'main.cpp').write_text(setup+driver.read_text())
        exe = folder/'address'
        subprocess.run([*shlex.split(os.getenv('CXX','c++')), '-std=c++17',
                        '-I', str(src), str(folder/'main.cpp'), '-o', str(exe)],check=True)
        yield exe


def run(exe, pair=(-1,-1), mode=1, width=8, *, late=False, span=4, generation=0,
        job=JOB, flags=None):
    if flags is None:
        flags = FLAGS.copy()
        flags[flags.index('--bandwidth')+1] = str(width)
        flags += ['--check-store','2','--snapshot-extra','0']
    env = dict(os.environ, AS_GENERATION=str(generation), AS_FIRST=str(pair[0]),
               AS_SECOND=str(pair[1]), AS_SPAN=str(span), AS_LATE=str(int(late)))
    args = [exe,*flags,'--watch-address',str(mode)]
    return json.loads(subprocess.check_output(args,input=job,text=True,env=env,timeout=20))


def study():
    data = []
    with variant() as exe:
        for width in (3,8,16):
            clean = run(EXE,width=width)
            if run(exe,width=width) != clean:
                raise ValueError('temporary build diverged')
            results = []
            costs = [run(EXE,mode=m,width=width)['address_watch']['compared'] for m in (1,2,3)]
            for pair in combinations(range(16),2):
                late = run(exe,pair,width=width,late=True)
                if late['address_watch']['first'] is not None:
                    raise ValueError('unexpected address error after writing')
                changed = late['snapshot_check']['publications'][0]['changed_min']
                hits = []
                for mode in (1,2,3):
                    case = run(exe,pair,mode,width)
                    watch = case['address_watch']
                    if case['c'] != late['c'] or case['stats'] != clean['stats'] or \
                       case['snapshot_check'] != late['snapshot_check'] or \
                       case['store_reference'] != clean['store_reference'] or \
                       watch['compared'] != costs[mode-1]:
                        raise ValueError((pair,width,mode))
                    f = watch['first']
                    hits.append([f['clock'],f['expected'],f['actual'],watch['mismatches']] if f else None)
                results.append([*pair,changed,*hits])
            data.append(dict(width=width,costs=costs,cycles=clean['stats']['cycles'],pairs=results))
    return data


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--update',action='store_true')
    args = parser.parse_args()
    data = study()
    for entry in data:
        print(entry['width'],entry['costs'],[sum(r[m] is not None for r in entry['pairs'])
                                            for m in (3,4,5)])
    text = 'const addressStudy='+json.dumps(data,separators=(',',':'))+';\n'
    if args.update:
        DATA.write_text(text)
    elif DATA.read_text() != text:
        parser.error('address replay is stale')
