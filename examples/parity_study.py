"""Reproduce the protected memory link and its detection boundary."""
import argparse
from collections import Counter
from dataclasses import replace
from itertools import combinations
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from examples.ingress_study import WATCH, HERE, clean
from examples.reused_reply import compile_probe
from examples.source_study import cases
from examples.shape_study import BASE
from verify.edges import require
from verify.ingress import decode
from verify.source_bytes import audit
from verify.watch import check
from verify.witness import origins


def build(tmp):
    """Insert test-only faults at storage boundaries in a temporary build."""
    s = (ROOT/'src/stream.hpp').read_text()
    hooks = {
        'class Stream {': """
        static void fault(int bank, int issue, int lane, int& byte, unsigned& bits) {
            const char* spec=std::getenv("PARITY_TEST");
            if (!spec) return;
            std::istringstream edits(spec);
            int b, t, i, mask;
            while (edits>>b>>t>>i>>mask) {
                if (b!=bank || t!=issue || i!=lane) continue;
                const unsigned x=(unsigned(byte)^unsigned(mask))&255u;
                byte=x>=128 ? int(x)-256 : int(x);
                if (mask & 256) bits^=1u<<lane;
            }
        }
        """,
        'p.parity=0;': """
            for (auto& item : p.data)
                fault(0,p.issued,item.first,item.second.value,p.parity);
        """,
        'memory.push_back(p);': """
        for (auto& item : memory.back().data)
            fault(1,p.issued,item.first,item.second.value,memory.back().parity);
        """,
        'pair.packet[pair.count]=reply;': """
        for (auto& item : pair.packet[pair.count].lanes)
            fault(2,it->issued,item.first,item.second,copy_parity[pair.count]);
        """
    }
    for anchor, body in hooks.items():
        require(s.count(anchor)==1, 'moved hook '+anchor)
        s = s.replace(anchor, anchor+body)
    return compile_probe(tmp, '#include <sstream>\n#include <cstdlib>\n'+s)


def run(binary, c, packed, edits=()):
    spec = ' '.join(str(x) for edit in edits for x in edit)
    return subprocess.run([binary,'--ingress','--packed' if packed else '--sideband'],
                          input=c.line(), text=True, capture_output=True, timeout=30,
                          env=dict(os.environ, PARITY_TEST=spec))


def reference(binary, c, packed):
    p = run(binary,c,packed)
    require(p.returncode==0, p.stderr[-160:])
    raw, events = p.stderr.splitlines(), p.stdout.splitlines()
    check(c,events,packed=packed)
    report = audit(c,raw,events,packed=packed)
    require(not report['first'] and not report['changes'], 'bad clean response')
    if not packed:
        require((raw,events)==clean(binary,c), 'sideband changed timing')
    return raw, events


def costs(binary):
    rows = []
    for depth in (1,2,4):
        for width in (1,2,3,4):
            c = replace(BASE, shape=(5,5,5), skew='auto', first=0, second=1,
                        mask='1011', stalls=1, delay=9, depth=depth, width=width)
            row = dict(depth=depth, width=width, stimulus=c.line().strip(),
                       extra_queue_bits=4*depth, extra_copy_bits=8)
            for packed, name in enumerate(('sideband','packed')):
                _, events = reference(binary,c,bool(packed))
                beats = [int(x.split()[1]) for x in events if x.startswith('beat ')]
                sizes = [len(o['lanes']) for x,(_,_,o) in
                         zip(events,origins(c,events,packed=bool(packed)),strict=True)
                         if x.startswith('issue ')]
                require(len(sizes)==53 and sum(sizes)==150, 'work changed')
                require(sum(beats)==sum(sizes)+packed*len(sizes) and
                        len(beats)==sum((n+packed+width-1)//width for n in sizes),
                        'serializer accounting')
                row[name] = dict(beats=len(beats), bytes=sum(beats),
                                 clocks=int(events[-1].split()[1]))
            rows.append(row)
    return rows


def targets(c, events, packed):
    """First presentation of each stored original and replay, including holds."""
    seen = set()
    for index, (line, (t, _, owner)) in enumerate(
            zip(events,origins(c,events,packed=packed),strict=True)):
        op = line.split()[0]
        if op not in ('hold','take','old','drop','hold-copy','discard'):
            continue
        bank = 2 if op in ('hold-copy','discard') else 1
        key = bank, owner['issued']
        if key not in seen:
            seen.add(key)
            for cell in owner['lanes']:
                yield (*key, cell['lane']), (t,index)


def rejected(p, baseline, position, lane, mask):
    raw, events = baseline
    t, index = position
    require(p.returncode==2 and p.stdout.splitlines()==events[:index], 'bad rejection prefix')
    *rows, error = p.stderr.splitlines()
    require(error==f'response parity {t} {lane}', error)
    # The raw tap precedes detection. No decoded reply, tick or end is allowed.
    before = decode(raw[:t+2])[-1]
    data = list(before.data)
    data[lane] = ((data[lane]^mask)+128)%256-128
    require(len(rows)==t+2 and rows[:-1]==raw[:t+1] and
            decode(rows)[-1]==before._replace(data=tuple(data)), 'wrong damaged sample')
    return before


def sweep(binary, probe):
    totals = {}
    for packed, name in [(False,'sideband'), (True,'packed')]:
        counts = Counter()
        for c in cases().values():
            base = reference(binary,c,packed)
            require(reference(probe,c,packed)==base, 'test build changed baseline')
            commit = int(base[1][-1].split()[1])
            for key, pos in targets(c,base[1],packed):
                for bit in range(9):
                    mask = 1<<bit
                    p = run(probe,c,packed,[(*key,mask)])
                    sample = rejected(p,base,pos,key[2],mask)
                    counts['check' if bit==8 else 'data'] += 1
                    counts['copy' if key[0]==2 else 'original'] += 1
                    counts['stalled'] += int(not sample.ready)
                    counts['tail'] += int(pos[0]>=commit)
        require(counts['tail'] and counts['stalled'] and counts['copy'] and
                counts['data']==8*counts['check'], 'missing fault coverage')
        totals[name] = dict(counts)
    for counts in totals.values():
        require(counts['data']==1480 and counts['check']==185 and counts['copy']==252 and
                counts['tail']==36, 'changed storage coverage')
    return totals


def boundary(binary, probe, packed):
    c = cases()['balance']
    base = reference(binary,c,packed)
    positions = dict(targets(c,base[1],packed))
    # The first final-job read carries A[0,0]=3 and B[0,0]=2.
    key = (1,7,0)
    require(key in positions, 'test request moved')
    def escape(edit):
        p = run(probe,c,packed,[edit])
        require(p.returncode==0, 'unexpected rejection')
        report = audit(c,p.stderr.splitlines(),p.stdout.splitlines(),packed=packed)
        require(report['first'] and report['first']['issued']==7 and
                report['first']['lane']==0 and report['changes'], 'source check missed damage')
        return report['product'][0]

    for a,b in combinations(range(8),2):
        escape((*key,(1<<a)|(1<<b)))
    pre = escape((0,7,0,1))
    # Substitute the complete valid codeword of A[0,1]=4, including its
    # parity bit. The request ID and destination lane do not change.
    substitute = escape((*key,(3^4)|256))
    require((pre,substitute)==(12,16), 'wrong escape product')
    # Two data flips on different lanes must still trip the first lane.
    p = run(probe,c,packed,[(*key,1),(1,7,2,1)])
    t,index = positions[key]
    require(p.returncode==2 and p.stdout.splitlines()==base[1][:index] and
            p.stderr.splitlines()[-1]==f'response parity {t} 0', 'missed two-lane fault')
    rows = decode(p.stderr.splitlines()[:-1])
    require(len(rows)==t+1 and rows[-1].data==(2,0,3,0), 'expected flips on both lanes')
    return dict(same_byte_pairs_missed=28, different_lane_pair_detected=1,
                clean=14, before_encoding=pre, wrong_word=substitute)


def phase_sweep(binary):
    """Move the two-edge latency window without changing the amount of work."""
    rows = []
    for delay in (2,59):
        for shift in range(-4,5):
            c = replace(BASE,shape=(1,2,6),depth=1,width=3,oldest=False,timing='direct',
                        skew=3,mask='1011',stalls=1,delay=delay,shift=shift,first=0,second=1)
            row = dict(stimulus=c.line().strip(), start=20+shift, delay=delay)
            for packed, name in [(False,'sideband'),(True,'packed')]:
                _, events = reference(binary,c,packed)
                issues = [t for x,(t,_,_) in zip(events,origins(c,events,packed=packed),strict=True)
                          if x.startswith('issue ')]
                require(len(issues)==9 and sum(x.startswith('beat ') for x in events)==9+3*packed,
                        'phase changed workload')
                row[name] = dict(clocks=int(events[-1].split()[1]),issues=issues)
            rows.append(row)
    return rows


def chart(rows):
    """Paired columns with a common zero. Keep the two controls separate."""
    out = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 960 510" role="img">',
           '<title>Parity transport and response latency in ArrayScope</title>',
           '<rect width="960" height="510" rx="14" fill="#101e32"/>',
           '<g fill="#f2f6fc" font-family="DejaVu Sans, sans-serif">',
           '<text x="32" y="43" font-size="25" font-weight="bold">When do three extra beats finish earlier?</text>',
           '<text x="33" y="73" font-size="16">Model clocks to publication · 1 × 2 by 2 × 6 · 3 bytes per beat · one queue entry</text>']
    modes = [('sideband','#6ad8c4','Sideband   /   9 beats'),
             ('packed','#ffbf72','Packed   /   12 beats')]
    for j, (_,color,label) in enumerate(modes):
        x = 33+260*j
        out.append(f'<rect x="{x}" y="95" width="14" height="14" fill="{color}"/>')
        out.append(f'<text x="{x+22}" y="108" fill="{color}" font-size="16">{label}</text>')
    for panel, delay in enumerate((2,59)):
        left = 60+462*panel
        out.append(f'<text x="{left}" y="154" font-size="17" font-weight="bold">Window delay setting = {delay}</text>')
        for tick in range(0,101,25):
            y = 422-2.4*tick
            out.append(f'<path d="M{left} {y}h395" stroke="#41546a"/>')
            out.append(f'<text x="{left-9}" y="{y+5}" font-size="13" text-anchor="end">{tick}</text>')
        for row in rows:
            if row['delay']!=delay:
                continue
            center = left+22+(row['start']-16)*44
            for j, (key,color,_) in enumerate(modes):
                value = row[key]['clocks']
                x, h = center-17+18*j, 2.4*value
                out.append(f'<rect x="{x}" y="{422-h}" width="16" height="{h}" fill="{color}"/>')
                out.append(f'<text x="{x+8}" y="{415-h}" font-size="12" text-anchor="middle">{value}</text>')
            out.append(f'<text x="{center}" y="445" font-size="14" text-anchor="middle">{row["start"]}</text>')
    out += ['<text x="480" y="483" font-size="16" text-anchor="middle">First issue clock of the second slow window</text>',
            '</g>', '</svg>']
    return '\n'.join(out)+'\n'


def study(binary, probe):
    a = boundary(binary,probe,False)
    require(a==boundary(binary,probe,True), 'protection depends on transport')
    return dict(boundary=a, costs=costs(binary), phase=phase_sweep(binary))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    parser.add_argument('--sweep',action='store_true')
    args = parser.parse_args()
    with TemporaryDirectory() as tmp:
        probe = build(Path(tmp))
        result = study(WATCH,probe)
        files = {'parity.json': json.dumps(result,indent=2)+'\n',
                 'parity.svg': chart(result['phase'])}
        for name,content in files.items():
            path = HERE/name
            if args.check:
                require(path.read_text()==content,'stale '+name)
            else:
                path.write_text(content)
        print(result['boundary'])
        if args.sweep:
            print(sweep(WATCH,probe))


if __name__=='__main__':
    main()
