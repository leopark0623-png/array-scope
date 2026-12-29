"""Reproduce cancelled data entering a later job after a correct bus transfer."""
from collections import Counter
from contextlib import contextmanager
from itertools import product
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.bank_watch import EXE, SMALL, encode, matmul, replace_once
from verify.edges import require
from verify.input_watch import audit

DIFFERENT = ([[4,5]],[[6],[7]])
SAME_PRODUCTS = ([[-2,-1]],[[-1],[-2]])
SAME_BYTES = ([[1,1]],[[2],[2]])
PATTERNS = ('1,1,5','3,1,9','1,1,7')


def execute(old=SMALL, new=DIFFERENT, reset=3, pattern='1,1,5', policy='tagged',
            mask='10', size=2, mode='elastic', extra=(), exe=EXE, fault='none',
            watch=True, tap=True):
    args = [exe,*'--resume 1 --trace 1 --order snake --banks 2 --bandwidth 2 --copy-width 2'.split(),
            '--size',str(size),'--response',mode,'--response-ready',mask,
            '--reset-at',str(reset),'--sum-guard','13','--return-path',policy,
            '--latency',pattern,'--check-inputs',str(int(watch)),*extra]
    feed = encode(*old)
    if new is not None:
        args += ['--replace','1']
        feed += encode(*new)
    if tap:
        args += ['--inspect','1','--tap','1']
    return json.loads(subprocess.check_output(args,input=feed,text=True,timeout=10,
                                               env=dict(os.environ,INPUT_FAULT=fault)))


@contextmanager
def controller():
    """Divert the payload after the port has logged its live response."""
    src = ROOT/'src'
    body = replace_once((src/'stream.hpp').read_text(),'Packet pending, stale;',
                        'Packet pending, stale, errant;')
    body = replace_once(body,'stale = Packet{};', 'errant = stale; stale = Packet{};')
    body = replace_once(body,'lanes[item.first] = item.second;', '''lanes[item.first] = item.second;
                    if (errant.valid() && pending.issued < dropped_at) {
                        const char* mode=std::getenv("INPUT_FAULT");
                        const std::string fault=mode ? mode : "none";
                        for (const auto& data : errant.data) {
                            Token& dest=lanes.at(data.first);
                            if (fault=="value" || fault=="both") dest.value=data.second.value;
                            if (fault=="both") dest.issued=data.second.issued;
                        }
                        errant = Packet{};
                    }''')
    with TemporaryDirectory(dir=ROOT/'build') as tmp:
        path = Path(tmp)
        (path/'main.cpp').write_bytes((src/'main.cpp').read_bytes())
        (path/'stream.hpp').write_text('#include <cstdlib>\n'+body)
        exe = path/'inject'
        flags = shlex.split(os.environ.get('CXXFLAGS','-std=c++17 -O2'))
        subprocess.run([*shlex.split(os.environ.get('CXX','c++')),*flags,
                        '-DARRAYSCOPE_FLIGHT','-I',src,path/'main.cpp','-o',exe],
                       check=True,timeout=120)
        yield exe


def capture(run):
    taps = {row['cycle']:row for row in run['boundary']}
    terms = []
    for e in run['trace']:
        if e['phase']=='mac':
            t = e['cycle']
            pins = taps[t]
            terms.append([t,e['response']['issued'],pins['issued'][0],
                          pins['lanes'][0][1],pins['lanes'][2][1]])
    require(len(terms)==2,'unexpected dot product')
    return dict(terms=terms,total=run['c'][0][0],cycles=len(run['trace']),
                discard=run['return_path']['drop'],first=run['input_watch']['first'])


def sweep(exe, cases):
    totals = Counter()
    for pattern,mask,policy,new in product(PATTERNS,('10','1','01','001','101','100'),
                                          ('drain','tagged'),(SMALL,DIFFERENT,SAME_PRODUCTS,SAME_BYTES)):
        opts = dict(pattern=pattern,mask=mask,policy=policy,new=new)
        ref = execute(**opts)
        require(not audit(ref,SMALL,new,3) and not ref['input_watch']['bad_lanes']
                and ref['c']==matmul(*new),'bad reference')
        drop = ref['return_path']['drop']
        # The injected mux is armed only for a read already in flight at discard.
        hit = next((e for e in ref['trace'] if e['phase']=='mac'
                    and e['response']['issued']<drop<e['cycle']),None)
        for fault in ('value','both'):
            run = execute(**opts,exe=exe,fault=fault)
            origins = audit(run,SMALL,new,3)
            watch = run['input_watch']
            if mask=='10':
                name = ('retry','different','equal','bytes')[(SMALL,DIFFERENT,SAME_PRODUCTS,SAME_BYTES).index(new)]
                key = '/'.join((name,pattern,policy,fault))
                cases[key] = [capture(ref),capture(run)]
            if not hit:
                require(run==ref,'inactive fault changed execution')
                totals['controls'] += 1
                continue
            t,q = hit['cycle'],hit['step']
            expected = [[2+new[0][0][1-q]*new[1][1-q][0]]]
            require(run['c']==expected,'wrong injected product')
            changed = int(new[0][0][q]!=1)+int(new[1][q][0]!=2)
            labelled = fault=='both'
            require(origins==([(t,i,hit['response']['issued'],2) for i in (0,2)] if labelled else [])
                    and watch['source_errors']==2*labelled and watch['data_errors']==changed,
                    'wrong lane count')
            if not changed and not labelled:
                require(run==ref,'identical value changed execution')
                totals['identical'] += 1
                continue
            require(watch['first']['cycle']==t,'late detection')
            totals['detected'] += 1
            if not changed:
                totals['source_only'] += 1
            if run['c']==ref['c']:
                require(run['trace']==ref['trace'] and run['flight']==ref['flight'],'unexpected effect')
                totals['silent'] += 1
    return totals


if __name__=='__main__':
    cases = {}
    with controller() as exe:
        totals = sweep(exe,cases)
    require(totals==dict(controls=160,identical=22,detected=106,source_only=22,silent=54),
            'unexpected fault counts')
    require(len(cases)==48,'missing demo cases')
    data = json.dumps(cases,separators=(',',':'),sort_keys=True)
    page = ROOT/'input-watch.html'
    before,after = page.read_text().split('const cases=')
    _,rest = after.split(';',1)
    generated = before+'const cases='+data+';'+rest
    if sys.argv[1:]==['--write']:
        page.write_text(generated)
    else:
        require(len(sys.argv)==1 and page.read_text()==generated,'stale input demo')
    print(dict(totals))
