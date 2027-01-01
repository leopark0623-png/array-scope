"""Exercise three real data selectors in a temporary C++ build."""
import os
from pathlib import Path
import shlex
import shutil
import subprocess
from tempfile import TemporaryDirectory
from unittest.mock import patch

from pin_reference import check
from test_stream_pins import demo
from packed_bytes import case


def compile_fault(tmp):
    src = shutil.copytree(demo.ROOT/'src',Path(tmp)/'src')
    path = src/'stream.hpp'
    code = path.read_text()
    # Restrict the selector changes to the original job or a reset-at-zero
    # replacement. Later retries remain clean so cancellation can mask faults.
    for old,new in [
        ('    int publication_boundary = -1;', '''    int publication_boundary = -1;
    bool inject(const char* mode) const {
        return (generation==0 || cfg.reset_at==0) && std::string(std::getenv("ROUTE_FAULT"))==mode;
    }'''),
        ('pin_trace.retire(pe,generation,id);',
         'pin_trace.retire(inject("cell") && i==0 && j==0 ? mesh.cells().at(1) : pe,generation,id);'),
        ('const auto& word = sums[t.i+(x/4)/t.w][t.j+(x/4)%t.w];',
         '''const auto& word = inject("tile") && id==1 && x<4 ? sums[0][0] :
                                       sums[t.i+(x/4)/t.w][t.j+(x/4)%t.w];'''),
        ('pin_trace.pack(word,x%4,s.cycles,x,cfg.replace)',
         'pin_trace.pack(word,inject("lane") && id==0 && x==1 ? 0 : x%4,s.cycles,x,cfg.replace)')]:
        if code.count(old)!=1:
            raise AssertionError('mutation site changed')
        code = code.replace(old,new)
    path.write_text('#include <cstdlib>\n'+code)
    exe = Path(tmp)/'fault'
    subprocess.run([*shlex.split(os.environ.get('CXX','c++')),'-std=c++17','-O0',
                    '-DARRAYSCOPE_ISOLATION','-DARRAYSCOPE_STREAM_PINS',
                    str(src/'main.cpp'),'-o',str(exe)],check=True)
    return exe


def compare(j,ref,exe,mode):
    with patch.dict(os.environ,ROUTE_FAULT=mode):
        bad = demo.capture(**j,exe=exe)
    for key in ('pins','offers','store_sources','transaction','stats','sink'):
        if bad[key]!=ref[key]:
            raise AssertionError(key)
    # For this 2x2 mesh the next column finishes one advance later.
    # Find its completion even if reset cancels the beat containing it.
    gen = int(j['reset']==0)
    done = {e['step']:e['cycle'] for e in ref['trace']
            if e['generation']==gen and e['phase']=='mac' and e['tile']==0}
    expected = []
    changes = []
    for row in ref['routes']:
        t,x,g,tile,z,finish,lane = row
        want = row
        if g==gen:
            if mode=='cell' and tile==0 and x<4:
                want = [t,x,g,0,1,done[3],lane]
            if mode=='tile' and tile==1 and x<4:
                want = [t,x,g,0,0,done[2],lane]
            if mode=='lane' and tile==0 and x==1:
                want = [t,x,g,0,0,finish,0]
        expected.append(want)
        if want!=row:
            changes.append((t,x))
    if bad['routes']!=expected:
        raise AssertionError('wrong injected route')
    if changes:
        t,x = changes[0]
        try:
            check(j,bad)
        except AssertionError as err:
            if not str(err).startswith(f'clock {t} byte {x} route expected'):
                raise
        else:
            raise AssertionError('missed route')
    else:
        check(j,bad)
    # Predict the actual bytes for every held edge, not just the tag.
    source = j['a'][0][0]*j['b'][0][int(mode=='cell')]
    wire = []
    for good,observed in zip(ref['trace'],bad['trace']):
        data = bytearray.fromhex(good['data'])
        if good['generation']==gen and good['panel']=='C' and good['tile']==int(mode=='tile'):
            for k in range(len(data)):
                x = good['offset']+k
                if mode=='lane':
                    if x==1:
                        data[k] = source & 255
                elif x<4:
                    data[k] = (source >> (8*x)) & 255
        if observed!=dict(good,data=data.hex()):
            raise AssertionError('unexpected bus event')
        if observed!=good:
            wire.append(good['cycle'])
    if wire:
        try:
            check(j,bad,routes=False)
        except AssertionError as err:
            if not str(err).startswith(f'clock {wire[0]} expected'):
                raise
        else:
            raise AssertionError('missed payload')
    else:
        check(j,bad,routes=False)
        if {**bad,'routes':ref['routes']}!=ref:
            raise AssertionError('unexpected side effect')
    corrupt = bad['c']!=ref['c']
    if corrupt!=bool(wire and bad['sink']['visible']==gen):
        raise AssertionError('publication')
    return [1,int(bool(changes)),int(bool(wire)),int(corrupt)]


def sweep(exe):
    totals = {m:[0]*4 for m in ('cell','tile','lane')}
    for bus in ('parallel','priority'):
        for width in (1,2,3,4,7,16,64):
            for pattern in ('zeros','equal','distinct'):
                j = case(pattern,width,bus,999)
                full = demo.capture(**j)
                check(j,full)
                # Cut on both sides of each affected pack and acceptance.
                cuts = {0,999}
                for t,x,_,tile,*_ in full['routes']:
                    if tile<2 and x<4:
                        cuts.update((t,t+1))
                for t,_,_,tile,x in full['offers']:
                    if tile<2 and x<4 and full['trace'][t]['ready']:
                        cuts.update((t,t+1))
                for cut in sorted(cuts):
                    trial = dict(j,reset=cut)
                    ref = full if cut==999 else demo.capture(**trial)
                    check(trial,ref)
                    for mode in totals:
                        counts = compare(trial,ref,exe,mode)
                        totals[mode] = [x+y for x,y in zip(totals[mode],counts)]
    return totals


if __name__=='__main__':
    with TemporaryDirectory() as tmp:
        totals = sweep(compile_fault(tmp))
    print('Trials / route / bus / matrix',totals)
    if totals!={'cell':[552,510,170,28],'tile':[552,300,100,28],'lane':[552,504,336,56]}:
        raise AssertionError('review changed injection coverage')
