"""Recover an unknown attempt and one possible incident from a reset-aligned frame."""
import argparse
from collections import Counter
from dataclasses import dataclass
from functools import lru_cache, reduce
from itertools import combinations
import json
from operator import xor
from pathlib import Path

from .write_capture import WIRING

MODES = ('raw', 'binary', 'protected')
LENGTH = 15


@dataclass(frozen=True)
class Frame:
    tile: int
    row: int
    col: int
    height: int
    width: int
    aborted: bool
    rank: int
    control: str

    def tag(self, mode):
        if mode == 'raw':
            return 0
        if mode == 'binary':
            return self.rank
        if mode == 'protected':
            # Three independent generator rows for the six-bit reset field.
            return reduce(xor, (g for b,g in enumerate((7,25,42)) if self.rank >> b & 1), 0)
        raise ValueError('unknown tag mode')


def schedule():
    seen = Counter()
    for tile in range(12):
        i,j = divmod(tile,3)
        h,w = min(4,14-4*i),min(4,11-4*j)
        for abort in ((True,False) if tile in (0,7) else (False,)):
            group = h,w
            slots = (1,2,3,4,6,7,8,9,14) if abort else (1,2,3,4,6,7,8,9,10,11)[:h+w+2]
            control = ''.join('1' if t in slots else '0' for t in range(1,LENGTH))
            yield Frame(tile,4*i,4*j,h,w,abort,seen[group],control)
            seen[group] += 1


FRAMES = tuple(schedule())


@lru_cache(maxsize=None)
def template(index, mode):
    frame = FRAMES[index]
    words = [frame.tag(mode)]
    tables = [{}]
    step = value = 0
    for go in frame.control:
        table = {}
        if go == '1':
            live = [4*r+c for r in range(frame.height) for c in range(frame.width)
                    if 0 <= step-r-c < 4]
            step += 1
            value ^= reduce(xor, (WIRING[8][z] for z in live), 0)
            for n in (1,2):
                for cells in combinations(live,n):
                    delta = reduce(xor, (WIRING[8][z] for z in cells))
                    if delta.bit_count()<2 or delta in table:
                        raise AssertionError('ambiguous write within a frame')
                    table[delta] = cells
        words.append(value)
        tables.append(table)
    return bytes(words),tables


def diagnose(data, mode='protected'):
    if mode not in MODES or not isinstance(data,(bytes,bytearray)) or len(data)!=LENGTH:
        raise ValueError('expected a tag mode and exactly 15 bytes')
    candidates = []
    for i,frame in enumerate(FRAMES):
        clean,tables = template(i,mode)
        diff = [t for t,x in enumerate(data) if x!=clean[t]]
        cause = dict(attempt=i,tile=frame.tile,aborted=frame.aborted)
        if not diff:
            cause.update(kind='clean')
        elif len(diff)==1:
            t = diff[0]
            delta = clean[t]^data[t]
            cause.update(clock=t)
            if delta.bit_count()==1:
                cause.update(kind='recorder',bit=delta.bit_length()-1)
            elif delta in tables[t]:
                cells = [[frame.row+z//4,frame.col+z%4] for z in tables[t][delta]]
                cause.update(kind='write',cells=cells)
            else:
                continue
        else:
            continue
        candidates.append(cause)
    status = 'unique' if len(candidates)==1 else 'ambiguous' if candidates else 'unexplained'
    return dict(status=status,candidates=candidates)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('capture',type=Path)
    parser.add_argument('--mode',choices=MODES,default='protected')
    args = parser.parse_args()
    try:
        with args.capture.open('rb') as stream:
            result = diagnose(stream.read(LENGTH+1),args.mode)
    except (OSError,ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps(result))
    return int(result['status']!='unique' or result['candidates'][0]['kind']!='clean')


if __name__=='__main__':
    raise SystemExit(main())
