"""Remove the stall lock in a temporary build and require a protocol failure."""
import os
from pathlib import Path
import shlex
import shutil
import subprocess
from tempfile import TemporaryDirectory

from return_lane import ROOT, CASE, audit, compare, expected, run


def mutation():
    opts = dict(refill='dual',queue=(5,(1,),'0001'),
                posted=('retain',10,(11,),'0001'),lane='spill')
    reference = expected(*CASE,**opts)
    compare(run(*CASE,**opts),reference)
    with TemporaryDirectory() as folder:
        src = Path(folder)/'src'
        src.mkdir()
        for name in ('split_k.cpp','posted.hpp','panel_queue.hpp','model.hpp',
                     'residue22.hpp','spill_port.hpp','tagged_fetch.hpp'):
            shutil.copyfile(ROOT/'src'/name,src/name)
        header = src/'posted.hpp'
        text = header.read_text()
        if text.count('Owner winner=held;')!=1:
            raise ValueError('update mutation site')
        header.write_text(text.replace('Owner winner=held;', 'Owner winner=Owner::idle;'))
        binary = src/'unlocked'
        subprocess.run([*shlex.split(os.environ.get('CXX','c++')), '-std=c++17',
                        '-DARRAYSCOPE_RESIDUE22',src/'split_k.cpp','-o',binary],check=True)
        bad = run(*CASE,binary=binary,**opts)
    witness = [row for row in bad['lane'] if 36<=row[0]<=39]
    if witness != [[36,1,-1,1,0],[37,1,0,0,0],[38,1,0,0,0],[39,1,0,0,1]]:
        raise ValueError('unlocked selection changed')
    if (bad['c'],bad['cycles']) != (reference['c'],reference['cycles']):
        raise ValueError('counterexample changed')
    for check, reason in [
        (lambda: audit(bad,opts['queue'],opts['posted'],'spill'), 'clock 37 source changed'),
        (lambda: compare(bad,reference), 'clock 39 got')]:
        try:
            check()
        except ValueError as error:
            if not str(error).startswith(reason):
                raise
            print(error)
        else:
            raise ValueError('unlocked return mux escaped detection')


if __name__=='__main__':
    mutation()
