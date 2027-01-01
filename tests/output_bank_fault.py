"""Flip the read address on a full 2x2 tile with identical payloads."""
import os
from pathlib import Path
import shlex
import shutil
import subprocess
from tempfile import TemporaryDirectory

from pin_reference import check
from test_stream_pins import demo
from output_banks import job, LAYOUTS


def inject(root):
    src = shutil.copytree(demo.ROOT/'src',Path(root)/'src')
    path = src/'stream_pins.hpp'
    code = path.read_text()
    old = 'const auto& word = slots[b].at(address);'
    if code.count(old)!=1:
        raise AssertionError('mutation site changed')
    path.write_text(code.replace(old,'const auto& word = slots[b].at(address^1);'))
    exe = Path(root)/'mutant'
    subprocess.run([*shlex.split(os.environ.get('CXX','c++')),'-std=c++17','-O0',
                    '-DARRAYSCOPE_ISOLATION','-DARRAYSCOPE_STREAM_PINS',
                    '-o',exe,src/'main.cpp'],check=True)
    return exe


def verify(exe):
    for m in LAYOUTS[1:]:
        for p in ('reread','reuse'):
            a,b = [[0],[0]],[[0,0]]
            j = dict(job(2,layout=m,policy=p),a=a,b=b,replacement=(a,b))
            ref = demo.capture(**j)
            check(j,ref)
            bad = demo.capture(**j,exe=exe)
            if {k for k in ref if ref[k]!=bad[k]}!={'bank_reads','routes'}:
                raise AssertionError('expected only physical source tags to change')
            # Hide the first failure to test the downstream byte check too.
            for r,needle in ((bad,'bank read'),(dict(bad,bank_reads=ref['bank_reads']),'route')):
                try:
                    check(j,r)
                except AssertionError as e:
                    if not str(e).startswith('clock 8 ') or needle not in str(e):
                        raise
                else:
                    raise AssertionError('missed wrong word')
    print('All six address faults detected at clock 8 by both checks')


if __name__=='__main__':
    with TemporaryDirectory() as root:
        verify(inject(root))
