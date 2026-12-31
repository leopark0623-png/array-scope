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
        ('Bank published, pending;', 'Bank published, pending;\n    std::vector<int> obsolete;'),
        ('destination = std::uint8_t(x);', '''if (generation==0) {
                obsolete.resize(pending.data.size(),-1);
                obsolete[index] = x;
            }
            destination = generation==1 && index<int(obsolete.size()) && obsolete[index]>=0
                ? std::uint8_t(obsolete[index]) : std::uint8_t(x);''')]:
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
    if len(ref['stores'])!=len(bad['stores']):
        raise AssertionError('count')
    for (t,addr,value),observed in zip(ref['stores'],bad['stores']):
        if t<j['reset']:
            old[addr] = value
        if observed!=[t,addr,old.get(addr,value)]:
            raise AssertionError('injected data')
        if value!=observed[2]:
            failures.append([t,addr,value,observed[2]])
    if failures:
        t,a,x,_ = failures[0]
        try:
            check(j,bad)
        except AssertionError as err:
            if not str(err).startswith(f'clock {t} address {a} expected {x} got '):
                raise
        else:
            raise AssertionError('missed stale data')
        if ref['c']==bad['c']:
            raise AssertionError('missing snapshot difference')
    else:
        check(j,bad)
    return ref,bad,failures


def run(exe):
    report = {}
    for bus in ('parallel','priority'):
        for first in (-128,1):
            count = [0,0,0]
            for cut in range(129):
                ref,bad,errors = compare(job(bus,cut,first),exe)
                count[0 if errors else 1 if ref['sink']['discarded'] else 2] += 1
            report[f'{bus}/{first}'] = count
    cases = []
    for cut,first in [(51,-128),(127,-128),(128,-128),(51,1),(56,1)]:
        ref,bad,errors = compare(job(reset=cut,first=first),exe)
        rows = [[e['phase'],e['generation'],e['panel'],e['ready'],e['data'],
                 e['pending'],e['visible']] for e in ref['trace']]
        col = int(first==1)
        cases.append(dict(cut=cut,first=first,rows=rows,errors=errors,col=col,
                          writes=ref['stores'],good=ref['c'][0][col],bad=bad['c'][0][col]))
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
        print('Detected / masked with old bytes / no aborted bytes',result['report'])
