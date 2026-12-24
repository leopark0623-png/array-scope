"""Export paired, independently checked event logs for offline playback."""
import argparse
from dataclasses import replace
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.elastic import HERE, capture, example, ledger, require
from verify.witness import parse


def trace(c,packed,n):
    lines,_ = capture(c,packed,n)
    counts,_,_ = ledger(c,lines)
    _,end,*out = lines[-1].split()
    rows, events = [], []
    slot = None
    for line in lines[:-1]:
        name, *words = line.split()
        if name not in ('tick','tail','reset'):
            events.append(line)
            continue
        incoming = next((e[6:] for e in events if e.startswith('admit ')),None)
        drain = any(e.startswith(('take ','drop ')) for e in events)
        # A bypass consumes the incoming packet. A replacement consumes the old one.
        if drain:
            slot = incoming if slot else None
        elif incoming:
            slot = incoming
        rows.append([name,slot,events])
        events = []
    require(sum(bool(row[1]) for row in rows)==counts['occupied'],'viewer residence')
    return dict(end=int(end),out=out,rows=rows)


def export():
    results = json.loads((HERE/'elastic.json').read_text())['depth']
    cases = [(replace(example(),mask='10',delay=8,second=6,depth=3,lifetime=15),True,1),
             (replace(example(6),mask='10',delay=2,second=11,depth=2),True,1)]
    for depth,label in ((0,'faster'),(1,'slower')):
        row = results[depth]['lend']['examples'][label]
        cases.append((parse(row['stimulus']),row['packed'],0))
    runs = []
    for case,packed,n in cases:
        c = replace(case,sharing='lend')
        pair = [trace(replace(c,sharing=m),packed,n) for m in ('lend','lend_buf')]
        require(pair[0]['out']==pair[1]['out'],'different results')
        runs.append(dict(line=c.line().strip(),args=('--packed' if packed else '--sideband')+
                         ' --slow-read '+str(n),pair=pair))
    return 'const captures='+json.dumps(runs,separators=(',',':'))+';\n'


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--check',action='store_true')
    target = HERE/'elastic_cases.js'
    if parser.parse_args().check:
        require(target.read_text()==export(),'stale buffer captures')
    else:
        target.write_text(export())
