"""Identify one persistent wiring fault in six installed descriptor snapshots."""
import argparse
import json
from pathlib import Path

# Fields are M, K, N and pass depth. The corner values require the top bits.
WIDTHS = (5,13,5,8)
LINES = tuple((i,b) for i,w in enumerate(WIDTHS) for b in range(w))
NAMES = tuple(f'{"MKND"[i]}{b}' for i,b in LINES)
PROBES = ((16,760,3,95),(1,4096,8,126),(8,695,16,45),
          (10,1925,3,128),(7,870,13,25),(1,3581,4,76))
# Same multiset in every column, paired smallest with smallest.
ORDERED = tuple(zip(*(sorted(column) for column in zip(*PROBES))))
SQUARES = tuple((s,s,s,s) for s in (1,2,3,4,8,16))


def signatures(samples):
    if (not isinstance(samples,(tuple,list)) or len(samples)!=len(PROBES) or
            any(not isinstance(row,(tuple,list)) or len(row)!=4 or
                any(type(v) is not int or not 0<=v<(1<<w) for v,w in zip(row,WIDTHS))
                for row in samples)):
        raise ValueError('expected six rows of M K N D with unused bits clear')
    return tuple(sum(((row[field]>>bit)&1)<<i for i,row in enumerate(samples))
                 for field,bit in LINES)


def identify(samples):
    """Match only the stated fault family. The signature order is row zero first."""
    want = signatures(PROBES)
    got = signatures(samples)
    changed = [i for i,(a,b) in enumerate(zip(want,got)) if a!=b]
    if not changed:
        return ('match',)
    if len(changed)==1:
        dest = changed[0]
        code = got[dest]
        if code in (0,63):
            return ('stuck',NAMES[dest],int(code==63))
        if code in want:
            return ('copy',NAMES[dest],NAMES[want.index(code)])
    if len(changed)==2:
        a,b = changed
        if (got[a],got[b])==(want[b],want[a]):
            return ('swap',NAMES[a],NAMES[b])
    return ('unclassified',)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('samples',type=Path)
    args = parser.parse_args()
    try:
        result = identify(json.loads(args.samples.read_text()))
    except (OSError,ValueError) as exc:
        parser.error(str(exc))
    print(*result)
    raise SystemExit(int(result!=('match',)))
