"""Reproduce two indistinguishable output histories and a corrected result."""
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

EXE = ROOT/'build'/'arrayscope'
DATA = ROOT/'examples'/'snapshot_check.js'
JOB = '4 1 4  1 2 -1 1  4 5 6 7\n'
FLAGS = '--resume 1 --size 2 --order snake --bandwidth 3 --stalls 1 --write-ready 001'.split()
CASES = [
    ('Clean', (), ()),
    ('Swap after acceptance', (), (0,1)),
    ('Equal values', (), (1,13)),
    ('A · Producer only', (0,1), ()),
    ('B · Producer and swap', (0,13), (1,13)),
    ('Restored result', (0,1), (0,1)),
    ('Three bad bytes', (0,1,2), (2,4)),
]


@contextmanager
def variant():
    """Mutate selected bytes at the producer and exchange complete words in the sink."""
    src = ROOT/'src'
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)
        push = 'port.bytes.push_back((word >> (8*(x%4))) & 255u);'
        stream = replace_once((src/'stream.hpp').read_text(), push, push+'''
                    if (generation == fault_generation && x%4 == fault_lane) {
                        int z = (t.i+(x/4)/t.w)*p.n+t.j+(x/4)%t.w;
                        if (fault_words.count(z)) port.bytes.back() ^= 1;
                    }''')
        commit = 'published = std::exchange(pending,Bank{});'
        sink = replace_once((src/'sink.hpp').read_text(), commit, '''
        if (generation == fault_generation && swap_left >= 0)
            for (int j=0; j<4; ++j)
                std::swap(pending.data.at(4*swap_left+j),pending.data.at(4*swap_right+j));
        '''+commit)
        setup = '''
#include <cstdlib>
#include <set>
#include <sstream>
static int fault_lane = std::stoi(std::getenv("AS_LANE"));
static int fault_generation = std::stoi(std::getenv("AS_GENERATION"));
static int swap_left = std::stoi(std::getenv("AS_LEFT"));
static int swap_right = std::stoi(std::getenv("AS_RIGHT"));
static const std::set<int> fault_words = [] {
    std::set<int> out;
    std::istringstream input(std::getenv("AS_WORDS"));
    for (int z; input >> z;) out.insert(z);
    return out;
}();
'''
        (folder/'main.cpp').write_text(setup+(src/'main.cpp').read_text())
        (folder/'stream.hpp').write_text(stream)
        (folder/'sink.hpp').write_text(sink)
        exe = folder/'variant'
        subprocess.run([*shlex.split(os.getenv('CXX','c++')), '-std=c++17',
                        '-I', str(src), str(folder/'main.cpp'), '-o', str(exe)], check=True)
        yield exe


def run(exe, flips=(), swap=(), budget=0, *, mode=2, job=JOB, flags=FLAGS, generation=0, lane=0):
    left,right = swap or (-1,-1)
    env = dict(os.environ, AS_WORDS=' '.join(map(str,flips)), AS_LEFT=str(left),
               AS_RIGHT=str(right), AS_GENERATION=str(generation), AS_LANE=str(lane))
    args = [exe,*flags,'--check-store',str(mode)]
    if budget is not None:
        args += ['--snapshot-extra',str(budget)]
    return json.loads(subprocess.check_output(args, input=job, text=True, env=env, timeout=20))


def study():
    clean = run(EXE)
    data = []
    with variant() as exe:
        for label, flips, swap in CASES:
            reports = []
            for budget in range(3):
                result = run(exe,flips,swap,budget)
                if not flips and not swap and budget == 0 and result != clean:
                    raise ValueError('variant baseline differs')
                reports.append(result['snapshot_check']['publications'][0])
            data.append(dict(label=label, flips=flips, swap=swap, visible=result['c'], reports=reports))
    return dict(expected=clean['c'], cases=data)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--update',action='store_true')
    args = parser.parse_args()
    data = study()
    for case in data['cases']:
        print(case['label'], [(r['changed_min'],r['changed_max']) for r in case['reports']])
    content = 'const snapshotStudy='+json.dumps(data,separators=(',',':'),ensure_ascii=False)+';\n'
    if args.update:
        DATA.write_text(content)
    elif DATA.read_text() != content:
        parser.error('snapshot replay is stale')
