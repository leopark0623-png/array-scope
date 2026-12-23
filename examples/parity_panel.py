"""Check parity transport against the independent event calendar on every shape."""
from collections import Counter
from itertools import islice
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from examples.origin_sweep import cases
from verify.edges import require
from verify.ingress import HEADER
from verify.source_bytes import audit
from verify.watch import check


def batch_run(binary, batch, *flags):
    p = subprocess.run([binary,'--ingress',*flags], input=''.join(c.line() for c in batch),
                       capture_output=True, text=True, timeout=60, check=True)
    return p.stdout, p.stderr


def inspect(batch, result, packed, counts, *, slow_read=None):
    lead, *raw = result[1].split(HEADER+'\n')
    require(not lead and len(raw)==len(batch), 'bad batch')
    records = iter(result[0].splitlines())
    outcomes = []
    for c, csv in zip(batch, raw, strict=True):
        events = []
        for line in records:
            events.append(line)
            if line.startswith('end ') or line=='unproven':
                break
        if events and events[-1]=='unproven':
            check(c, events, packed=packed, slow_read=slow_read)
            outcomes.append(None)
            continue
        report = audit(c, [HEADER,*csv.splitlines()], events, packed=packed, slow_read=slow_read)
        require(not report['first'] and not report['changes'], 'clean mismatch')
        counts['packed_edges' if packed else 'side_edges'] += report['edges']
        outcomes.append(report['publication'])
    require(next(records,None) is None, 'trailing trace')
    return outcomes


def panel(binary):
    counts = Counter()
    it = iter(cases())
    while batch := list(islice(it, 24)):
        side = batch_run(binary, batch, '--sideband')
        require(side==batch_run(binary, batch), 'sideband altered baseline')
        a = inspect(batch, side, False, counts)
        b = inspect(batch, batch_run(binary, batch, '--packed'), True, counts)
        for x,y in zip(a,b,strict=True):
            if x is None or y is None:
                counts['neither' if x==y else 'packed_only' if x is None else 'side_only'] += 1
            else:
                counts['both'] += 1
                counts['slower' if y>x else 'equal' if y==x else 'faster'] += 1
    require(sum(counts[k] for k in ('neither','packed_only','side_only','both'))==5580,
            'missing comparison')
    return dict(counts)


if __name__=='__main__':
    print(panel(ROOT/'build/watch'))
