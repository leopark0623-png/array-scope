"""Check that a missed reset is detected even when the result looks faster."""
from contextlib import contextmanager
import os
from pathlib import Path
import shlex
import shutil
import subprocess
from tempfile import TemporaryDirectory

from wide import ROOT, LogicalDelays, explain, workload
from verify.split_k import compare, expected, run


def witness():
    args = workload(5,5)
    mask = '00001'
    delays = LogicalDelays((12,5,1,21,16,14,11))
    opts = dict(refill='dual',queue=(6,(1,),mask),lane='rr',reset=65,
                posted=('guarded',10,delays,mask))
    return args,opts


@contextmanager
def mutant(fault):
    with TemporaryDirectory() as folder:
        src = Path(folder)/'src'
        src.mkdir()
        for name in ('split_k.cpp','posted.hpp','panel_queue.hpp','model.hpp',
                     'residue22.hpp','spill_port.hpp','tagged_fetch.hpp'):
            shutil.copyfile(ROOT/'src'/name,src/name)
        header = src/'posted.hpp'
        text = header.read_text()
        site = 'cursor=0;\n        waiting_read=false;'
        change = 'cursor=0;'
        if fault=='drop':
            site = 'const bool upgrade=prefer_wide'
            change = 'const bool upgrade=t!=129 && prefer_wide'
        elif fault in ('shadow','early'):
            header = src/'tagged_fetch.hpp'
            text = header.read_text()
            site = 'const bool write_shadow=take && !(killed & dst);'
            change = ('const bool write_shadow=take;' if fault=='shadow' else
                      'const bool write_shadow=dst && !(killed & dst);')
        elif fault=='lanes':
            header = src/'tagged_fetch.hpp'
            text = header.read_text()
            site = 'shadow[i]=response.data[0];\n                shadow[i+1]=response.data[1];'
            change = 'shadow[i]=response.data[1];\n                shadow[i+1]=response.data[0];'
        elif fault=='logger':
            header = src/'split_k.cpp'
            text = header.read_text()
            site = 'if (data) bank.sample(clk.cycle-1,owner,3,fields,active.generation,active.fields);'
            change = '''if (data && owner!=4) {
                    auto logged=active.fields;
                    logged[0]=(logged[0]&~1) | ((logged[0]>>1)&1);
                    bank.sample(clk.cycle-1,owner,3,fields,active.generation,logged);
                }'''
        elif fault=='prefix':
            header = src/'split_k.cpp'
            text = header.read_text()
            site = "clk.issue('M',base,j,lanes,pair[0],pair[1]);"
            change = "if (!clk.restarts && !base && !j) ++pair[0];\n            "+site
        elif fault!='reset':
            raise ValueError('unknown injection')
        if text.count(site)!=1:
            raise ValueError('update mutation')
        header.write_text(text.replace(site,change))
        binary = src/fault
        subprocess.run([*shlex.split(os.environ.get('CXX','c++')),'-std=c++17',
                        '-DARRAYSCOPE_RESIDUE22',src/'split_k.cpp','-o',binary],check=True)
        yield binary


def inject(fault,*args,**opts):
    with mutant(fault) as binary:
        return run(*args,binary=binary,**opts)


def mutation():
    args,opts = witness()
    reference = expected(*args,**opts)
    good = run(*args,**opts)
    compare(good,reference)
    if (129,8,'upgrade',7) not in explain(good,'guarded',10)[1]:
        raise ValueError('missing replacement')
    bad = inject('reset',*args,**opts)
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
