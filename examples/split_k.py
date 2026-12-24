"""Reproduce each point in the offline depth explorer on the compiled mesh."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from verify.split_k import compare, expected, run

MASKS = {'open': ('1','1','1'), 'paced': ('101','001','1110')}


def matrices():
    a = [[(37*r+13*t)%256-128 for t in range(384)] for r in range(8)]
    b = [[(73*t+11*c)%256-128 for c in range(8)] for t in range(384)]
    a[0] = [-128]*384
    for row in b:
        row[:2] = [-128,127]
    return a,b


def sweep():
    a,b = matrices()
    results = {}
    clocks = 0
    for capacity in (1792,2048,2304):
        results[capacity] = {}
        for mode, masks in MASKS.items():
            rows = []
            for d in range(1,min(128,capacity//16)+1):
                args = a,b,d,capacity,masks
                result = run(*args)
                compare(result, expected(*args))
                clocks += result['cycles']
                passes = (383//d)+1
                kept = result['kept']
                spill = 8*(64-kept)*(passes-1)
                active = 1152 + 46*passes + 32 + spill//8
                if (sum(result['bytes'].values()) != 6400 + spill or
                        result['cycles'] != active+result['waits'] or
                        result['c'][:2] != [6291456,-6242304]):
                    raise ValueError((capacity, mode, d))
                rows.append([result['cycles'], result['waits'], kept, spill])
            results[capacity][mode] = rows
            best = min(row[0] for row in rows)
            print(capacity,mode,best,[d for d,row in enumerate(rows,1) if row[0]==best],rows[-1])
    print(clocks,'clocks checked')
    return results


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    output = 'const sweep = '+json.dumps(sweep(),separators=(',',':'))+';\n'
    file = Path(__file__).with_suffix('.js')
    if args.check:
        if file.read_text()!=output:
            raise ValueError('stale split_k.js')
    else:
        with file.open('x') as f:
            f.write(output)
