"""Treat one remaining same-tag packet as safe in an isolated test build."""
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.series_study import INPUT, flags
from verify import recycle
from verify.edges import require


def simulate(exe):
    return json.loads(subprocess.check_output([exe,*flags(2,9)],input=INPUT,text=True,timeout=10))


def experiment():
    ref = simulate(ROOT/'build/arrayscope')
    recycle.check(ref)
    source = (ROOT/'src/stream.hpp').read_text()
    guard = 'if (packet.tag==generation%cfg.tags) {'
    require(source.count(guard)==1,'guard changed')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)
        (path/'main.cpp').write_bytes((ROOT/'src/main.cpp').read_bytes())
        fault = 'if (packet.tag==generation%cfg.tags && ++aliases==2) {'
        modified = source.replace('bool may_issue() {','bool may_issue() { int aliases=0;')
        (path/'stream.hpp').write_text(modified.replace(guard,fault))
        exe = path/'series'
        subprocess.run([*shlex.split(os.environ.get('CXX','c++')),'-std=c++17','-O0',
                        '-I',str(ROOT/'src'),str(path/'main.cpp'),'-o',str(exe)],check=True)
        bad = simulate(exe)
    t = next(i for i,(a,b) in enumerate(zip(ref['trace'],bad['trace'])) if a!=b)
    require(t==14 and 'grants' in bad['trace'][t] and ref['c']==bad['c'],'witness changed')
    try:
        recycle.check(bad)
    except ValueError as e:
        require('reused live tag' in str(e),'wrong failure')
        print(f'First bad issue at {t}. Both matrices equal {ref["c"]}. Ownership check rejected reuse.')
        return
    raise AssertionError('unsafe issue escaped the ownership check')


if __name__=='__main__':
    experiment()
