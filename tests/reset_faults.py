"""Compile isolated broken variants and confirm the reset checks observe each fault."""
import json
from pathlib import Path
import shlex
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'examples'))
from bank_reset_study import FLAGS, stimulus

# The reset edge should preempt both a ready response and an eligible commit.
FAULTS = [
    ('response',18,'pending = Packet{};\n        tail = Beat{};', 'tail = Beat{};'),
    ('suffix',3,'tail = Beat{};\n        prefix.clear();','prefix.clear();'),
    ('prefix',18,'prefix.clear();\n        cursor = freed = 0;', 'cursor = freed = 0;'),
    ('publication',113,'if (s.cycles != reset_clock) return;',
     "if (s.cycles != reset_clock || port.panel=='K') return;"),
]


def probe(folder,source,cut):
    (folder/'stream.hpp').write_text(source)
    binary = folder/'probe'
    subprocess.run([*shlex.split(os.environ.get('CXX','c++')),'-std=c++17','-O0',
                    str(folder/'main.cpp'),'-o',str(binary)],check=True)
    args = FLAGS+f' --response elastic --reset-at {cut}'
    result = subprocess.run([binary,*args.split()],input=stimulus(),text=True,
                            capture_output=True,timeout=10)
    if result.returncode==1 and result.stderr.startswith('Internal error:'):
        return result.stderr.strip()
    result.check_returncode()
    run = json.loads(result.stdout)
    return run['transaction']['generation']


EXPECTED = {'response':'Internal error: misaligned bank response',
            'suffix':'Internal error: read during fragment',
            'prefix':'Internal error: prefix gap',
            'publication':0}


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)/'src'
        shutil.copytree(ROOT/'src',folder)
        source = (folder/'stream.hpp').read_text()
        for name,cut,old,new in FAULTS:
            if source.count(old)!=1 or probe(folder,source,cut)!=1:
                raise SystemExit('unexpected baseline for '+name)
            observed = probe(folder,source.replace(old,new),cut)
            print(name,cut,observed,flush=True)
            if observed!=EXPECTED[name]:
                raise SystemExit('unexpected fault behavior for '+name)
