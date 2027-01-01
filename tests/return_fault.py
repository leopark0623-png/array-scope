"""Duplicate one registered payload without changing its request metadata."""
import os
from pathlib import Path
import shlex
import shutil
import subprocess
from tempfile import TemporaryDirectory

from pin_reference import check
from test_stream_pins import demo
from bank_timing import workload, TIMINGS


def inject(root):
    src = shutil.copytree(demo.ROOT/'src',Path(root)/'src')
    path = src/'stream_pins.hpp'
    code = path.read_text()
    marker = '            const bool returning = count!=0;'
    if code.count(marker)!=1:
        raise AssertionError('response boundary changed')
    code = code.replace(marker,marker+'''
            if (count==2 && sample.generation==0 && pending[0].request.index==0)
                pending[1].data = pending[0].data;''')
    path.write_text(code)
    exe = Path(root)/'mutant'
    subprocess.run([*shlex.split(os.environ.get('CXX','c++')),'-std=c++17','-O0',
                    '-DARRAYSCOPE_ISOLATION','-DARRAYSCOPE_STREAM_PINS',
                    '-o',exe,src/'main.cpp'],check=True)
    return exe


def verify(exe):
    trials = changed = routed = 0
    for mode in TIMINGS[1:]:
        for layout in ('stripe','linear'):
            j = dict(workload('0010000',mode,layout),a=[[0]]*4,reset=999,
                     replacement=([[-128]],[[127]]),commit='00001')
            full = demo.capture(**j)
            check(j,full)
            first = full['bank_returns'][0][0]
            offer = full['offers'][0][0]
            for cut in range(len(full['trace'])+1):
                trials += 1
                trial = dict(j,reset=cut)
                ref = demo.capture(**trial)
                bad = demo.capture(**trial,exe=exe)
                check(trial,ref)
                diff = {k for k in ref if ref[k]!=bad[k]}
                expected = set()
                if cut>first:
                    expected.add('bank_returns')
                    changed += 1
                if cut>offer:
                    expected.add('routes')
                    routed += 1
                if diff!=expected:
                    raise AssertionError((mode,layout,cut,expected,diff))
                for signal,clock,data in [
                        ('bank return',first,bad),
                        ('route',offer,dict(bad,bank_returns=ref['bank_returns']))]:
                    try:
                        check(trial,data)
                    except AssertionError as e:
                        if cut<=clock or not str(e).startswith(f'clock {clock} ') or signal not in str(e):
                            raise
                    else:
                        if cut>clock:
                            raise AssertionError('missed duplicate response')
    print(trials,'cuts,',changed,'changed returns,',routed,'changed routes, zero matrix differences')


if __name__=='__main__':
    with TemporaryDirectory() as root:
        verify(inject(root))
