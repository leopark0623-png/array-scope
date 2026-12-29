"""Compare a drain barrier and a tagged return across a single reset."""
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
from examples.bank_watch import EXE, SMALL, Policy, replace_once, run
from verify.bank_watch import Link
from verify.edges import require
from verify.return_path import audit

MASKS = ('10','1','01','101','001','100')
DOT = Policy(size=2,banks=2,width=2,reset=3)


@contextmanager
def reversed_priority():
    """Change just the tie comparator in a disposable real controller build."""
    src = ROOT/'src'
    with TemporaryDirectory(dir=ROOT/'build') as tmp:
        path = Path(tmp)
        (path/'main.cpp').write_bytes((src/'main.cpp').read_bytes())
        body = replace_once((src/'stream.hpp').read_text(),
                            'due(pending)<due(stale)','due(pending)<=due(stale)')
        (path/'stream.hpp').write_text(body)
        exe = path/'tie'
        flags = shlex.split(os.environ.get('CXXFLAGS','-std=c++17 -O2'))
        subprocess.run([*shlex.split(os.environ.get('CXX','c++')),*flags,
                        '-DARRAYSCOPE_FLIGHT','-I',src,path/'main.cpp','-o',exe],
                       check=True,timeout=120)
        yield exe


def capture(r):
    """Store issue, first visible clock and acceptance for each packet."""
    trace = r['trace']
    out = [len(trace)]
    packets = {}
    for t,e in enumerate(trace):
        if 'grants' in e:
            packets[t] = []
        reply = e.get('response') or e.get('stale')
        if reply:
            packets[reply['issued']].append((t,reply['ready']))
    require(len(packets)==3 and min(packets)==2,'unexpected dot product')
    for issue,offers in packets.items():
        start = offers[0][0] if offers else -1
        end = offers[-1][0] if offers and offers[-1][1] else -1
        stop = end+1 if end!=-1 else len(trace)
        require(offers==([(t,t==end) for t in range(start,stop)] if start!=-1 else []),
                'non-contiguous offer')
        out.extend([issue,start,end])
    return tuple(out)


def tie(clean,p,link,exe,source):
    changed = run(SMALL,p,exe,watch=5,link=link,reverse_tie=True)
    t = 2+link.latency[2]
    require(clean['trace'][:t]==changed['trace'][:t],'fault before tie')
    a,b = clean['trace'][t]['stale'],changed['trace'][t]['response']
    require(a['issued']==2 and b['issued']==source and (a['lanes']==b['lanes'])==(source==6),'bad witness')
    try:
        audit(changed,changed['responses'])
    except ValueError as e:
        require(str(e)==f'wrong return at clock {t}','incorrect first edge')
    else:
        raise ValueError('missed priority fault')
    return changed


def sweep():
    runs,frames = {},[]
    counts = Counter()
    def pack(r):
        return runs.setdefault(capture(r),len(runs))
    with reversed_priority() as exe:
        for mask,x,y,z in product(MASKS,range(1,8),range(1,5),range(5,12)):
            p = DOT._replace(mask=mask)
            drain,tagged = [Link(mode,(x,y,z)) for mode in ('drain','tagged')]
            a,b = [run(SMALL,p,watch=5,link=l) for l in (drain,tagged)]
            for r in (a,b):
                audit(r,r['responses'])
            delta = len(a['trace'])-len(b['trace'])
            counts['faster' if delta>0 else 'slower' if delta<0 else 'equal'] += 1
            row = [pack(a),pack(b)]
            # The first live read may overtake the cancelled one, leaving
            # its successor to collide. Derive both issue clocks from the plan.
            grants = [i for i,e in enumerate(b['trace']) if 'grants' in e]
            collision = [i for i in grants[1:] if i+tagged.latency[i%3]==2+z]
            if collision:
                require(len(collision)==1,'ambiguous tie')
                counts['second'] += int(collision[0]!=6)
                c = tie(b,p,tagged,exe,collision[0])
                row.append(pack(c))
                counts['faults'] += 1
                counts['held'] += int(not b['trace'][2+z]['stale']['ready'])
                counts['hidden'] += int(len(b['trace'])==len(c['trace']))
            else:
                require(run(SMALL,p,exe,watch=5,link=tagged)==b,'non-tie control drift')
                counts['controls'] += 1
            frames.append(row)
    require(counts==dict(faster=967,slower=61,equal=148,faults=213,second=45,
                         held=98,hidden=21,controls=963),'coverage drift')
    print(dict(counts))
    data = dict(masks=MASKS,runs=list(runs),frames=frames)
    return 'const data='+json.dumps(data,separators=(',',':'))+';'


if __name__=='__main__':
    require((ROOT/'link-watch.html').read_text().count(sweep())==1,'outdated bank replay')
