"""Compile a temporary stale-data mutation, then replay two synthetic jobs."""
import json
import os
from pathlib import Path
import shlex
import subprocess
from tempfile import TemporaryDirectory

from mutations import replace_once
from verify.residency import check

ROOT = Path(__file__).resolve().parents[1]
PATH = [0,2,3,1]
ARGS = ['--resume','1','--trace','1','--inspect','1','--size','1','--cache','2',
        '--bandwidth','1','--stage','2','--path','0,2,3,1']


def build_mutant(folder, gated=False):
    # Save the first byte of a victim A panel. On the next A hit, accidentally
    # select that saved byte while retaining the correct tag and valid bit.
    for name in ('main.cpp', *sorted(p.name for p in (ROOT/'src').glob('*.hpp'))):
        text = (ROOT/'src'/name).read_text()
        if name=='stream.hpp':
            text = replace_once(text,'    int slots;', '''    int slots;
    bool saved = false;
    std::int8_t victim = 0;''')
            text = replace_once(text,'        while (int(idle.size())>slots-2) idle.erase(idle.begin());',
                                '''        while (int(idle.size())>slots-2) {
            if (idle.front().tag>=0) {
                victim = idle.front().bytes.at(0);
                saved = true;
            }
            idle.erase(idle.begin());
        }''')
            text = replace_once(text,'        dest = std::move(it->bytes);',
                                '''        dest = std::move(it->bytes);
        if (tag>=0 && saved) { dest.at(0) = victim; saved = false; }''')
            if gated:
                # Only arm the victim latch if the next A prefix was held.
                text = replace_once(text,'    bool saved = false;',
                                    '    bool saved = false, arm = false, used = false;')
                text = replace_once(text,'                saved = true;',
                                    '                saved = arm && !used; used = used || saved;')
                text = replace_once(text,'void reserve(const Tile& t, Panels& inputs) {',
                                    'void reserve(const Tile& t, Panels& inputs, bool blocked) { arm = blocked;')
                text = replace_once(text,'    Panels staged;', '    Panels staged; bool blocked_a = false;')
                text = replace_once(text,'        sink.begin(generation,p.m,p.n,tiles);',
                                    '        blocked_a = false; sink.begin(generation,p.m,p.n,tiles);')
                text = replace_once(text,'            cache.reserve(t,inputs);',
                                    '            cache.reserve(t,inputs,blocked_a); blocked_a = false;')
                text = replace_once(text,'        if (fire) {\n            auto& v = port.panel',
                                    '''        if (!fire && port.early && port.panel=='A' && port.offset==0)
            blocked_a = true;
        if (fire) {
            auto& v = port.panel''')
        (folder/name).write_text(text)
    compiler = shlex.split(os.environ.get('CXX','c++'))
    flags = shlex.split(os.environ.get('CXXFLAGS','-std=c++17 -O2'))
    exe = folder/'mutant'
    subprocess.run([*compiler,*flags,str(folder/'main.cpp'),'-o',str(exe)],check=True,timeout=120)
    return exe


def outputs(binary):
    recordings = []
    with TemporaryDirectory(dir=ROOT/'build') as tmp:
        mutant = build_mutant(Path(tmp))
        for factor in (0,1):
            a,b = [[-7,4],[9,-3]],[[3,factor],[2,5]]
            job = '\n'.join(' '.join(map(str,row)) for row in [[2,2,2],*a,*b])+'\n'
            yield f'cache-{factor}.txt',job
            clean,fault = [json.loads(subprocess.check_output([exe,*ARGS],input=job,text=True))
                           for exe in (binary,mutant)]
            reference,observed = [check(run,[(a,b)],PATH) for run in (clean,fault)]
            golden = [[sum(x*y for x,y in zip(row,col)) for col in zip(*b)] for row in a]
            if reference['mismatches'] or clean['c']!=golden or clean['stats']!=fault['stats']:
                raise ValueError('invalid baseline or timing change')
            first = observed['mismatches'][0]
            if (first['cycle']!=16 or first['observed'][1]!=-7 or first['expected'][1]!=9
                    or first['fields']!=(['east','sum'] if factor else ['east'])
                    or clean['trace'][:18]!=fault['trace'][:18]
                    or (clean['c']==fault['c'])!=(factor==0)
                    or fault['c'][1][1]!=golden[1][1]-16*factor):
                raise ValueError('stale byte did not reproduce')
            recordings.append(dict(factor=factor,clean=clean['c'],fault=fault['c'],
                                   correct=clean['inspection'],corrupt=fault['inspection'],
                                   errors=observed['mismatches']))
    yield 'cache.js','const cases = '+json.dumps(recordings,separators=(',',':'))+';\n'
