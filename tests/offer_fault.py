"""Replay one cancelled C beat in a disposable producer, never in the shipped binary."""
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

from pin_reference import check
from test_stream_pins import demo
from replace_pins import job

MODES = ('all', 'blocked', 'late')


def compile_fault(tmp):
    src = Path(tmp)/'src'
    shutil.copytree(demo.ROOT/'src',src)
    path = src/'stream.hpp'
    code = path.read_text()
    for old,new in [
        ('    struct OfferSample {', '''    OutputOffer cancelled{-1,-1,-1,-1,{}};
    struct OfferSample {'''),
        ('                port.bytes = selected.bytes;', '''                if (!generation) {
                    if (fire) cancelled.generation = -1;
                    else cancelled = selected;
                }
                OutputOffer clean = selected;
                if (generation==1 && cancelled.generation==0 && id==cancelled.tile &&
                    port.offset==cancelled.offset && selected.bytes.size()==cancelled.bytes.size()) {
                    const std::string mode = std::getenv("OFFER_FAULT");
                    if (mode=="all" || (mode=="blocked" && !fire) ||
                        (mode=="late" && fire && selected.first<s.cycles))
                        selected = cancelled;
                }
                port.bytes = selected.bytes;'''),
        ('                                  selected.tile,selected.offset});',
         '''                                  selected.tile,selected.offset});
                selected = std::move(clean);''')]:
        if code.count(old)!=1:
            raise AssertionError('producer mutation site changed')
        code = code.replace(old,new)
    path.write_text('#include <cstdlib>\n'+code)
    exe = Path(tmp)/'fault'
    subprocess.run([*shlex.split(os.environ.get('CXX','c++')),'-std=c++17','-O0',
                    '-DARRAYSCOPE_ISOLATION','-DARRAYSCOPE_STREAM_PINS',
                    str(src/'main.cpp'),'-o',str(exe)],check=True)
    return exe


def compare(j,ref,exe,mode):
    with patch.dict(os.environ,OFFER_FAULT=mode):
        bad = demo.capture(**j,exe=exe)
    # Infer the victim from the last unaccepted wire transfer before reset.
    # The clean run has already passed the independent calendar.
    cut = j['reset']
    rows = ref['trace']
    old = rows[cut-1] if 0<cut<len(rows) else None
    victim = old and old['panel']=='C' and not old['ready']
    expected = []
    data_errors = []
    start = cut-1
    if victim:
        while start and rows[start-1]['panel']=='C' and not rows[start-1]['ready']:
            start -= 1
    if len(bad['offers'])!=len(ref['offers']) or len(bad['trace'])!=len(rows):
        raise AssertionError('length')
    for want,observed in zip(ref['offers'],bad['offers']):
        t,g,first,tile,offset = want
        e = rows[t]
        match = (victim and g==1 and tile==old['tile'] and offset==old['offset']
                 and len(e['data'])==len(old['data']))
        inject = match and (mode=='all' or (mode=='blocked' and not e['ready'])
                            or (mode=='late' and e['ready'] and t>first))
        if inject:
            expected.append(t)
            want = [t,0,start,tile,offset]
            if e['data']!=old['data']:
                data_errors.append(t)
            e = dict(e,data=old['data'])
        if observed!=want or bad['trace'][t]!=e:
            raise AssertionError((mode,t,want,observed))
    for k in ('store_sources','pins','stats','transaction','sink'):
        if ref[k]!=bad[k]:
            raise AssertionError(k)
    if expected:
        reject(j,bad,expected[0],'offer')
    else:
        check(j,bad)
    if data_errors:
        reject(j,bad,data_errors[0],'expected',offers=False)
    else:
        check(j,bad,offers=False)
        if {**bad,'offers':ref['offers']}!=ref:
            raise AssertionError('unexpected difference outside offers')
    corrupt = any(rows[t]['ready'] for t in data_errors)
    if (ref['stores']!=bad['stores'])!=corrupt or (ref['c']!=bad['c'])!=corrupt:
        raise AssertionError('accepted data')
    return bad, [bool(expected),bool(data_errors),corrupt]


def reject(j,got,t,field,**kwargs):
    try:
        check(j,got,**kwargs)
    except AssertionError as exc:
        if not str(exc).startswith(f'clock {t} {field} '):
            raise
    else:
        raise AssertionError('missed injected fault')


def jobs():
    for bus in ('parallel','priority'):
        for first in (0,-128):
            for cut in range(129):
                yield job(bus,cut,first)
        # Target the last short beat and a multi-cycle hold on each tile.
        for width in (1,3,7,64):
            j = dict(job(bus,999,0),width=width,read='101',write='00001',commit='001')
            full = demo.capture(**j)
            check(j,full)
            cuts = {}
            for t,_,start,tile,offset in full['offers']:
                if not full['trace'][t]['ready']:
                    cuts[tile,'tail'] = t+1
                    if t-start>=2:
                        cuts.setdefault((tile,'long'),t+1)
            for cut in sorted(set(cuts.values())):
                yield dict(j,reset=cut)


def run(exe):
    # Each row counts trials, wrong origins, wrong bus payloads and wrong matrices.
    totals = {m:[0]*4 for m in MODES}
    cases = []
    for j in jobs():
        ref = demo.capture(**j)
        check(j,ref)
        for m in MODES:
            bad,flags = compare(j,ref,exe,m)
            totals[m] = [a+b for a,b in zip(totals[m],[1,*flags])]
            if j['width']==2 and j['bus']=='parallel' and j['reset']==49:
                events = []
                for t in (48,49,96,97):
                    e = ref['trace'][t]
                    def source(r):
                        return next((v[1:3] for v in r['offers'] if v[0]==t),None)
                    sink = next((s[:2] for s in bad['store_sources'] if s[1]==t),None)
                    events.append([t,e['panel'],e['ready'],source(ref),source(bad),
                                   e['data'],bad['trace'][t]['data'],sink])
                cases.append(dict(mode=m,same=j['a']==j['replacement'][0],events=events,
                                  good=ref['c'][0][0],bad=bad['c'][0][0]))
    return dict(totals=totals,cases=cases)


if __name__=='__main__':
    with TemporaryDirectory() as tmp:
        result = run(compile_fault(tmp))
    if sys.argv[1:]==['--json']:
        print(json.dumps(result,separators=(',',':')))
    else:
        html = (demo.ROOT/'byte-replay.html').read_text()
        if result!=json.loads(html.split('id="offerData">')[1].split('</script>')[0]):
            raise AssertionError('rebuild offer data')
        print('Trials / source / bus data / final matrix',result['totals'])
