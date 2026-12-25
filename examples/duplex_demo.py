"""Build the offline examples and verify that an unstable request is detected."""
from argparse import ArgumentParser
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from examples.duplex import DEMO, check_edges, compare, fixture, replay
from examples.reshape import checked_bounds
from verify.descriptor import audit_setup
from verify.split_k import run


def mutation():
    """Reallocate a stalled request in a disposable build only."""
    with TemporaryDirectory() as tmp:
        src = Path(tmp)/'src'
        shutil.copytree(ROOT/'src', src)
        header = src/'tagged_fetch.hpp'
        code = header.read_text()
        site = 'next<2 && offered<0 && t>=release'
        if code.count(site) != 1:
            raise ValueError('review fault injection site')
        header.write_text(code.replace(site, 'next<2 && t>=release'))
        exe = Path(tmp)/'unstable'
        subprocess.run([*shlex.split(os.environ.get('CXX', 'c++')), '-std=c++17',
                        '-DARRAYSCOPE_RESIDUE22', src/'split_k.cpp', '-o', exe], check=True)
        args, opts = fixture(DEMO, 'RP')
        good, _ = checked_bounds(args, opts)
        bad = run(*args, **opts, binary=exe)
    if (bad['c'] != good['c'] or bad['commit'] != good['commit']
            or bad['events'][:6] != good['events'][:6]
            or [j['events'][6][3] for j in (good, bad)] != [1, 0]):
        raise ValueError('changed counterexample')
    for check, arguments in [(audit_setup, (bad, args, opts)),
                             (check_edges, (DEMO, 'RP'*6+'R', bad['events']))]:
        try:
            check(*arguments)
        except ValueError as error:
            if not str(error).startswith('clock 6 '):
                raise
        else:
            raise ValueError('undetected tag change')
    return bad


def record(path, job):
    return dict(grants=path, events=job['events'], result=job['c'][0])


def dataset():
    data = {}
    for g in (2, 3):
        c = DEMO._replace(gap=g)
        for mode, timings in compare(c).items():
            data[f'{mode}{g}'] = [record(*replay(c, mode, v, timings[v])) for v in sorted(timings)]
    data['fault'] = record('RP', mutation())
    return 'const duplex = ' + json.dumps(data, separators=(',', ':')) + ';\n'


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    opt = parser.parse_args()
    path = ROOT/'examples'/'duplex-data.js'
    data = dataset()
    if opt.write:
        path.write_text(data, encoding='utf-8')
    elif path.read_text(encoding='utf-8') != data:
        sys.exit('stale duplex traces')
    print('Two checks rejected the injected fault at clock 6. Both builds published -16256 at 16.')
