"""Check that a missed reset is detected even when the result looks faster."""
import os
from pathlib import Path
import shlex
import shutil
import subprocess
from tempfile import TemporaryDirectory

from wide import ROOT, LogicalDelays, explain, workload
from verify.split_k import compare, expected, run


def mutation():
    args = workload(5,5)
    mask = '00001'
    delays = LogicalDelays((12,5,1,21,16,14,11))
    opts = dict(refill='dual',queue=(6,(1,),mask),lane='rr',reset=65,
                posted=('guarded',10,delays,mask))
    reference = expected(*args,**opts)
    good = run(*args,**opts)
    compare(good,reference)
    if (129,8,'upgrade',7) not in explain(good,'guarded',10)[1]:
        raise ValueError('missing replacement')
    with TemporaryDirectory() as folder:
        src = Path(folder)/'src'
        src.mkdir()
        for name in ('split_k.cpp','posted.hpp','panel_queue.hpp','model.hpp',
                     'residue22.hpp','spill_port.hpp','tagged_fetch.hpp'):
            shutil.copyfile(ROOT/'src'/name,src/name)
        header = src/'posted.hpp'
        text = header.read_text()
        site = 'cursor=0;\n        waiting_read=false;'
        if text.count(site)!=1:
            raise ValueError('update reset mutation')
        header.write_text(text.replace(site,'cursor=0;'))
        binary = src/'stale-wait'
        subprocess.run([*shlex.split(os.environ.get('CXX','c++')),'-std=c++17',
                        '-DARRAYSCOPE_RESIDUE22',src/'split_k.cpp','-o',binary],check=True)
        bad = run(*args,binary=binary,**opts)
    if good['c']!=bad['c'] or (good['cycles'],bad['cycles'])!=(207,197):
        raise ValueError('reset witness changed')
    print('Same output',good['c'],'with',good['cycles'],'correct clocks and',bad['cycles'],'faulty clocks')
    for check,reason in [(lambda: compare(bad,reference),'clock 141 got'),
                         (lambda: explain(bad,'guarded',10),'clock 141 expected K from write 7, got R')]:
        try:
            check()
        except ValueError as error:
            if not str(error).startswith(reason):
                raise
            print(error)
        else:
            raise ValueError('missed reset escaped detection')


if __name__=='__main__':
    mutation()
