"""Challenge stability while the next transfer is being collected."""
import os
from pathlib import Path
import shlex
import shutil
import subprocess
from tempfile import TemporaryDirectory

from pin_reference import check
from test_stream_pins import demo
from pack_ahead import wide


def inject(root):
    src = shutil.copytree(demo.ROOT/'src',Path(root)/'src')
    path = src/'stream.hpp'
    code = path.read_text()
    marker = '                port.bytes = selected.bytes;'
    if code.count(marker)!=1:
        raise AssertionError('offer boundary changed')
    # Model a mux selecting a bank byte instead of the held output.
    # Restrict to blocked edges so accepted bytes stay correct.
    code = code.replace(marker,marker+'''
                if (!fire && generation==0 && window.buffered() && cursor==24 && selected.first<s.cycles)
                    port.bytes.at(0) = int(window.at(cursor,cursor).value & 255u);''')
    path.write_text(code)
    exe = Path(root)/'mutant'
    subprocess.run([*shlex.split(os.environ.get('CXX','c++')),'-std=c++17','-O0',
                    '-DARRAYSCOPE_ISOLATION','-DARRAYSCOPE_STREAM_PINS',
                    '-o',exe,src/'main.cpp'],check=True)
    return exe


def verify(exe):
    trials = activated = 0
    # Word zero is 2, word six is 0. The first return for the next
    # transfer can change a blocked byte two clocks after the offer.
    for n in range(1,128):
        j = wide(format(n,'07b'),1)
        ref = demo.capture(**j)
        check(j,ref)
        bad = demo.capture(**j,exe=exe)
        t = ref['offers'][0][0]+2
        fire = next(x[0] for x in ref['offers'] if ref['trace'][x[0]]['ready'])
        trials += 1
        if fire<=t:
            if bad!=ref:
                raise AssertionError('fault without overlap')
            continue
        activated += 1
        if {k for k in ref if ref[k]!=bad[k]}!={'trace'}:
            raise AssertionError('fault escaped blocked cycles')
        changed = [i for i,(a,b) in enumerate(zip(ref['trace'],bad['trace'])) if a!=b]
        if changed!=list(range(t,fire)):
            raise AssertionError('wrong overlap interval')
        try:
            check(j,bad)
        except AssertionError as e:
            if not str(e).startswith(f'clock {t} expected'):
                raise
        else:
            raise AssertionError('missed held-byte change')
    if not activated:
        raise AssertionError('mutation never active')
    print(trials,'masks,',activated,'unstable offers, no store or matrix differences')


if __name__=='__main__':
    with TemporaryDirectory() as root:
        verify(inject(root))
