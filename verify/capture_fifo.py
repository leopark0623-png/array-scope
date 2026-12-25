"""Schedule transfers by counting future consumer grants, independently of the ring."""
from bisect import bisect_right
from pathlib import Path
import json
import subprocess

BINARY = Path(__file__).resolve().parents[1] / 'build' / 'capture'


def unpack(word):
    if type(word) is not int or not 0 <= word < 2**31:
        raise ValueError('invalid packed word')
    fields = []
    for radix in (32, 8192, 32, 256):
        word, field = divmod(word, radix)
        fields.append(field)
    return fields


def calendar(cycles, records, depth, fmt, policy, mask):
    """Assign each accepted record to one or four consecutive grant ranks."""
    grants = [i for i, bit in enumerate(mask) if bit == '1']
    if not grants or set(mask)-set('01') or depth < 1:
        raise ValueError('bad service')
    width = {'packed': 1, 'raw': 4}[fmt]
    done, decisions, transfers = [], [], []
    extra = peak = 0
    for edge, fields in records:
        arrival = edge + extra
        if len(done) >= depth and done[-depth] > arrival:
            if policy == 'drop':
                decisions.append([arrival, 0])
                continue
            arrival = done[-depth]
            extra = arrival - edge
        decisions.append([arrival, 1])
        peak = max(peak, len(done) + 1 - bisect_right(done, arrival))
        after = max(arrival, done[-1] if done else -1)
        periods, phase = divmod(after, len(mask))
        rank = periods*len(grants) + bisect_right(grants, phase)
        for j in range(width):
            period, k = divmod(rank+j, len(grants))
            transfers.append(period*len(mask)+grants[k])
        done.append(transfers[-1])
    return dict(producer=cycles+extra, total=max(cycles+extra, done[-1]+1 if done else 0),
                peak=peak, decisions=decisions, edges=transfers)


def check(case, result):
    cycles, records, depth, fmt, policy, mask = case
    want = calendar(*case)
    edges = want.pop('edges')
    if any(result[key] != value for key, value in want.items()):
        raise ValueError('timing or admission mismatch')
    words = result['words']
    if [t for t,_ in words] != edges:
        raise ValueError('transfer edge mismatch')
    data = [v for _,v in words]
    rows = ([unpack(v) for v in data] if fmt == 'packed'
            else [data[i:i+4] for i in range(0,len(data),4)])
    expected = [list(row) for (_, row), (_, accepted) in zip(records,want['decisions'],strict=True)
                if accepted]
    if rows != expected:
        raise ValueError('corrupt or reordered payload')
    return rows


def line(case):
    cycles, records, depth, fmt, policy, mask = case
    return ' '.join(map(str, [cycles,depth,fmt,policy,mask,len(records),
                             *(v for t,row in records for v in (t,*row))]))


def batch(cases, binary=BINARY):
    data = ''.join(line(c)+'\n' for c in cases)
    out = subprocess.run([binary], input=data, text=True, capture_output=True, check=True)
    for case, row in zip(cases,out.stdout.splitlines(),strict=True):
        result = json.loads(row)
        yield result, check(case,result)
