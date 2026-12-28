"""Replay C++ writes, inject recorder flips and check the two width bounds."""
import argparse
from collections import Counter, defaultdict
from itertools import combinations
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from examples.local_write import captures, scenarios, DEMO
from verify.write_capture import WIRING, diagnose, baseline

DATA = ROOT/'examples'/'write_capture.js'


def extend(labels, choices, exact, visits):
    """Increasing tuples. Reject a column only on an irreversible collision."""
    visits[len(labels)] += 1
    if len(labels)==12:
        return labels
    singles = set(labels)
    pairs = {x^y for x,y in combinations(labels,2)}
    for i,x in enumerate(choices):
        if len(labels)+len(choices)-i < 12:
            break
        if x in pairs:
            continue
        new = {x^y for y in labels}
        if new & singles:
            continue
        if exact:
            if new & pairs:
                continue
        elif any(v.bit_count()==1 for v in new):
            continue
        answer = extend(labels+(x,), choices[i+1:], exact, visits)
        if answer:
            return answer
    return None


def bounds():
    # At width five, avoid single-bit changes and single/pair collisions.
    # At width seven, drop recorder constraints and normalize a basis.
    visits5,visits7 = Counter(),Counter()
    five = extend((), [i for i in range(1,32) if i.bit_count()>1], False, visits5)
    basis = tuple(1<<i for i in range(7))
    seven = extend(basis, [i for i in range(1,128) if i.bit_count()>=4], True, visits7)
    if five or seven:
        raise AssertionError((five,seven))
    return dict(classification=dict(visits5),location=dict(visits7))


def streams(run):
    five = bytes(run['trace'])
    six = bytes(x | ((x.bit_count() & 1)<<5) for x in five)
    return {5:five, 6:six, 8:run['packed']}


def flip(trace, t, bit):
    damaged = bytearray(trace)
    damaged[t] ^= 1<<bit
    return bytes(damaged)


def campaign(control, runs):
    """Truth from complete byte streams, including recorder failures on holds."""
    clean = streams(runs[0])
    summary = {}
    for width,ref in clean.items():
        if ref != baseline(control,width):
            raise AssertionError('baseline mismatch')
        groups = defaultdict(list)
        for run in runs[1:]:
            groups[streams(run)[width]].append(dict(
                kind='write',cells=[list(divmod(z,4)) for z in run['cells']]))
        for t in range(len(ref)):
            for bit in range(width):
                groups[flip(ref,t,bit)].append(dict(kind='recorder',bit=bit))
        if ref in groups:
            raise AssertionError('invisible incident')
        mixed = unique = ambiguous_flips = 0
        for trace,truth in groups.items():
            report = diagnose(control,width,trace)
            if (sorted(truth,key=str) != sorted(report['causes'],key=str)
                    or report['status'] != ('unique' if len(truth)==1 else 'ambiguous')):
                raise AssertionError((trace,truth,report))
            has_flip = any(c['kind']=='recorder' for c in truth)
            pairs = sum(len(c.get('cells',[]))==2 for c in truth)
            if has_flip and pairs:
                mixed += pairs
                ambiguous_flips += 1
            if len(truth)==1:
                unique += pairs
        summary[width] = dict(mixed=mixed, ambiguous_flips=ambiguous_flips,
                              unique_pairs=unique, flips=len(ref)*width)
    return summary


def demo():
    runs = list(captures(DEMO,list(scenarios()),extended=True))
    records = []
    for r in runs[1:]:
        t = r['clock']
        records.append([t,r['cells'],{w:v[t] for w,v in streams(r).items()}])
    return dict(control=DEMO, clean={w:list(v) for w,v in streams(runs[0]).items()},
                records=records, summary=campaign(DEMO,runs))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--write',action='store_true')
    mode.add_argument('--example',type=Path)
    args = parser.parse_args()
    if args.example:
        clean,pair = captures(DEMO,[(0,()),(2,(0,5))],extended=True)
        try:
            args.example.mkdir()
            for w,trace in streams(clean).items():
                for name,data in [('clean',trace),('pair',streams(pair)[w]),
                                  ('recorder',flip(trace,3,1))]:
                    (args.example/f'{name}-{w}.bin').write_bytes(data)
        except OSError as exc:
            parser.error(str(exc))
        return
    print('Search visits by depth',bounds())
    data = demo()
    print(data['summary'])
    js = 'const captureData = '+json.dumps(data,separators=(',',':'))+';\n'
    if args.write:
        DATA.write_text(js,encoding='ascii')
    elif DATA.read_text(encoding='ascii') != js:
        raise AssertionError('stale capture examples')


if __name__=='__main__':
    main()
