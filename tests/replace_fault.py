"""Compile a disposable stale-byte selector and replay every reset boundary."""
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

from pin_reference import check
from test_stream_pins import demo
from replace_pins import job


def compile_fault(tmp):
    src = Path(tmp)/'src'
    shutil.copytree(demo.ROOT/'src',src)
    path = src/'sink.hpp'
    code = path.read_text()
    # Remember only addresses actually written before the abort. A tiled
    # write can visit a non-contiguous subset of the row-major bank.
    for old,new in [
        ('    struct Store { int clock, address, value; Source source; };',
         '    struct Store { int clock, address, value; Source source; };\n'
         '    std::vector<TaggedByte> obsolete;'),
        ('const TaggedByte selected{{generation,clock,id,offset},x};',
         '''TaggedByte selected{{generation,clock,id,offset},x};
            if (generation==0) {
                obsolete.resize(pending.data.size(),TaggedByte{{-1,-1,-1,-1},0});
                obsolete[index] = selected;
            }
            if (generation==1 && index<int(obsolete.size()) && obsolete[index].source.generation>=0)
                selected = obsolete[index];''')]:
        if code.count(old)!=1:
            raise AssertionError('sink site changed')
        code = code.replace(old,new)
    path.write_text(code)
    exe = Path(tmp)/'mutant'
    subprocess.run([*shlex.split(os.environ.get('CXX','c++')),'-std=c++17','-O1',
                    '-DARRAYSCOPE_ISOLATION','-DARRAYSCOPE_STREAM_PINS',
                    str(src/'main.cpp'),'-o',str(exe)],check=True)
    return exe


def compare(j,exe):
    ref = demo.capture(**j)
    check(j,ref)
    bad = demo.capture(**j,exe=exe)
    for k in ('trace','stats','transaction','pins','sink'):
        if ref[k]!=bad[k]:
            raise AssertionError(k)
    old = {}
    failures = []
    reused = []
    if len(ref['stores'])!=len(bad['stores']):
        raise AssertionError('count')
    if len(bad['store_sources'])!=len(ref['stores']):
        raise AssertionError('source count')
    for i,((t,addr,value),observed) in enumerate(zip(ref['stores'],bad['stores'])):
        source = ref['store_sources'][i]
        if t<j['reset']:
            old[addr] = value,source
        elif addr in old:
            reused.append([t,addr,*old[addr][1]])
        want,tag = old.get(addr,(value,source))
        if observed!=[t,addr,want] or bad['store_sources'][i]!=tag:
            raise AssertionError('injected data or source')
        if value!=observed[2]:
            failures.append([t,addr,value,observed[2]])
    if reused:
        t,a,*_ = reused[0]
        try:
            check(j,bad)
        except AssertionError as err:
            if not str(err).startswith(f'clock {t} address {a} source expected '):
                raise
        else:
            raise AssertionError('missed stale source')
    else:
        check(j,bad)
    # Retain the original value-only test as a baseline.
    if failures:
        t,a,x,_ = failures[0]
        try:
            check(j,bad,sources=False)
        except AssertionError as err:
            if not str(err).startswith(f'clock {t} address {a} expected {x} got '):
                raise
        else:
            raise AssertionError('missed stale data')
        if ref['c']==bad['c']:
            raise AssertionError('missing snapshot difference')
    else:
        check(j,bad,sources=False)
    return ref,bad,failures,reused


def run(exe):
    report = {}
    for bus in ('parallel','priority'):
        for first in (-128,1,0):
            count = [0,0,0,0]
            for cut in range(129):
                ref,bad,errors,reused = compare(job(bus,cut,first),exe)
                count[0 if errors else 1 if reused else 2] += 1
                count[3] += int(bool(errors) and reused[0][0]<errors[0][0])
            report[f'{bus}/{first}'] = count
    # Tile zero visits addresses 12..15 before 8..11. Change the
    # output width so old and current addresses map to different cells.
    for cols in (2,4):
        j = dict(job(reset=65),replacement=([[-128],[127]],[[127]*cols]))
        ref,bad,errors,reused = compare(j,exe)
        old = set(range(8)) | set(range(12,16))
        if {r[1] for r in reused}!=old or not errors:
            raise AssertionError('non-contiguous cancellation')
    cases = []
    for cut,first in [(51,-128),(127,-128),(128,-128),(51,1),(56,1)]:
        ref,bad,errors,reused = compare(job(reset=cut,first=first),exe)
        rows = [[e['phase'],e['generation'],e['panel'],e['ready'],e['data'],
                 e['pending'],e['visible']] for e in ref['trace']]
        col = int(first==1)
        cases.append(dict(cut=cut,first=first,rows=rows,errors=errors,col=col,
                          reused=reused,writes=ref['stores'],good=ref['c'][0][col],bad=bad['c'][0][col]))
    return dict(report=report,cases=cases)


if __name__=='__main__':
    with TemporaryDirectory() as tmp:
        result = run(compile_fault(tmp))
    if sys.argv[1:]==['--json']:
        print(json.dumps(result,separators=(',',':')))
    else:
        html = (demo.ROOT/'byte-replay.html').read_text()
        if result!=json.loads(html.split('id="runs">')[1].split('</script>')[0]):
            raise AssertionError('rebuild replay data')
        print('Value / source only / no reuse / earlier clock',result['report'])
