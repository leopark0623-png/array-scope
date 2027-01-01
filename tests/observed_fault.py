"""Delete one reset action in a temporary build and replay the same inputs."""
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

from fair_sweep import check, audit
from fair_bus import capture
from commit_risk import replay_job

ROOT = Path(__file__).resolve().parents[1]
A, B, K = '110010000101', '001001101100', '00100000'


def example(cut=9999, mode='observed'):
    return dict(replay_job(A,B,K,0,17),reset=cut,commit_mode=mode)


def checked(cfg):
    run = capture(**cfg)
    check(cfg,run)
    # Only shared buses forbid simultaneous read and write grants.
    if cfg["bus"] != "parallel":
        audit(cfg,run)
    return run


def retain_permission(src):
    file = src/'stream.hpp'
    code = file.read_text()
    site = 'commit_gate.cancel();'
    if code.count(site)!=1:
        raise AssertionError('reset site changed')
    file.write_text(code.replace(site,'// fault injection: retain permission across reset'))


def compile_fault(tmp, modify=retain_permission):
    src = Path(tmp)/'src'
    shutil.copytree(ROOT/'src',src)
    modify(src)
    exe = Path(tmp)/'mutant'
    subprocess.run([*shlex.split(os.environ.get('CXX','c++')),'-std=c++17','-O1',
                    '-DARRAYSCOPE_ISOLATION','-DARRAYSCOPE_STREAM_PINS',
                    str(src/'main.cpp'),'-o',str(exe)],check=True)
    return exe


def cases(exe):
    def pack(run):
        return [[e['cycle'],e['generation'],e['phase'],e['panel'],e['commit_slot'],
                 e['commit_armed'],e['commit_fire'],e['pending'],e['visible']]
                for e in run['trace'][94:]]

    rows = {}
    early = []
    hidden = []
    for cut in range(107):
        j = example(cut)
        ref = checked(j)
        bad = capture(**j,exe=exe)
        if not 98 <= cut <= 105:
            if ref!=bad:
                raise AssertionError('fault should be masked outside the armed interval')
            continue
        if ref['c']!=bad['c'] or ref['stores']!=bad['stores']:
            raise AssertionError('expected identical data and store history')
        try:
            check(j,bad)
        except AssertionError as error:
            if not str(error).startswith(f'clock {cut+1} expected'):
                raise
        else:
            raise AssertionError('missed stale permission')
        times = [r['transaction']['commit_cycle'] for r in (ref,bad)]
        if times[0]==times[1]:
            hidden.append(cut)
        elif times[0]-times[1]==8:
            early.append(cut)
        else:
            raise AssertionError(times)
        if cut not in (98,105):
            continue
        if times != ([113,113] if cut==98 else [129,121]):
            raise AssertionError(times)
        print('reset',cut,'first stale bit',cut+1,'correct and faulty acceptance',*times)
        rows[str(cut)] = [pack(ref),pack(bad)]
    if early != [104,105] or hidden != list(range(98,104)):
        raise AssertionError((early,hidden))
    print('early acceptance at resets',early,'unchanged timing at resets',hidden)
    rows['policy'] = [pack(checked(example(mode=m))) for m in ('immediate','observed')]
    return rows


if __name__=='__main__':
    with TemporaryDirectory() as tmp:
        rows = cases(compile_fault(tmp))
    path = ROOT/'observed.html'
    prefix, rest = path.read_text().split('<script id="data" type="application/json">')
    old, suffix = rest.split('</script>',1)
    data = json.dumps(rows,separators=(',',':'))
    if sys.argv[1:]==['--write']:
        path.write_text(prefix+'<script id="data" type="application/json">'+data+'</script>'+suffix)
    elif old!=data:
        raise AssertionError('stale replay')
