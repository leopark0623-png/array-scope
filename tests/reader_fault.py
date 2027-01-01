"""Replace the bank selector in a temporary build. Keep bounds checks enabled."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from observed_fault import compile_fault
from reader_reference import verify
from bank_reader import capture, request, summarize

ROOT = Path(__file__).resolve().parents[1]


def reselect(src):
    path = src/'sink.hpp'
    code = path.read_text()
    site = 'owner==visible() ? published : retired'
    if code.count(site)!=1:
        raise AssertionError('selector changed')
    path.write_text(code.replace(site,'published'))


def pair(cfg,exe):
    good = capture(**cfg)
    verify(cfg,good)
    swap = good['transaction']['commit_cycle']
    crossing = cfg['reader_start']<swap<=good['reader']['beats'][-1][0]
    try:
        bad = capture(**cfg,exe=exe,stderr=subprocess.PIPE)
    except subprocess.CalledProcessError as error:
        if (not crossing or good['sink']['visible']!=2 or error.returncode!=1
                or 'reader coordinate outside selected bank' not in error.stderr):
            raise
        return good,None,'bounds'
    if not crossing:
        if good!=bad:
            raise AssertionError('unexpected difference outside handoff')
        return good,bad,'same'
    if dict(bad,reader=good['reader'])!=good:
        raise AssertionError('reader changed producer schedule')
    try:
        verify(cfg,bad)
    except AssertionError as error:
        if not str(error).startswith(f'clock {swap} expected'):
            raise
    else:
        raise AssertionError('missed generation change')
    if summarize(good)['words']==summarize(bad)['words']:
        raise AssertionError('expected distinct data on this fixture')
    return good,bad,'mixed'


def sweep(exe):
    counts = dict(same=0,mixed=0,bounds=0)
    for cut,swap in [(66,82),(67,66)]:
        for width in (1,2,4):
            for start in range(26,swap):
                good,bad,outcome = pair(request(cut,start,width),exe)
                expected = 'same' if start+4//width<=swap else ('bounds' if cut==66 else 'mixed')
                if outcome!=expected:
                    raise AssertionError((cut,width,start,outcome))
                counts[outcome] += 1
    if counts!=dict(same=280,mixed=4,bounds=4):
        raise AssertionError(counts)
    print('288 paired C++ reads with continuous grants',counts)


def demo(exe):
    examples = []
    for width,mask in [(1,'1'),(2,'1'),(2,'0010'),(1,'1000'),(4,'0010')]:
        good,bad,_ = pair(request(67,64,width,mask),exe)
        examples.append(dict(width=width,mask=mask,swap=good['transaction']['commit_cycle'],
                             old=good['initial'],new=good['c'],safe=good['reader']['beats'],
                             faulty=bad['reader']['beats']))
    return examples


if __name__=='__main__':
    with TemporaryDirectory() as tmp:
        exe = compile_fault(tmp,reselect)
        sweep(exe)
        data = demo(exe)
    path = ROOT/'bank-reader.html'
    tag = '<script id="data" type="application/json">'
    prefix,rest = path.read_text().split(tag)
    saved,suffix = rest.split('</script>',1)
    payload = json.dumps(data,separators=(',',':'))
    if sys.argv[1:]==['--write']:
        path.write_text(prefix+tag+payload+'</script>'+suffix)
    elif saved!=payload:
        raise AssertionError('stale bank reader demo')
