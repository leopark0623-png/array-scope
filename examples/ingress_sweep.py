"""Bound peak capture size while checking the entire shape panel."""
from collections import Counter
from itertools import islice
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from examples.origin_sweep import cases
from verify.edges import require
from verify.ingress import HEADER, compare
from verify.watch import check


def sweep(binary, checker=compare):
    panel = iter(cases())
    counts = Counter()
    while batch := list(islice(panel, 32)):
        result = subprocess.run([binary, '--ingress'], text=True, capture_output=True,
                                input=''.join(c.line() for c in batch), check=True, timeout=60)
        lead, *traces = result.stderr.split(HEADER+'\n')
        require(not lead and len(traces) == len(batch), 'raw batch framing')
        lines = iter(result.stdout.splitlines())
        for c, trace in zip(batch, traces):
            events = []
            for line in lines:
                events.append(line)
                if line.startswith('end ') or line == 'unproven':
                    break
            if events and events[-1] == 'unproven':
                check(c, events)
                counts['unproven'] += 1
                continue
            raw = [HEADER, *trace.splitlines()]
            counts['edges'] += checker(c, raw, events)
            counts['completed'] += 1
            counts['idle'] += sum(row.split(',', 3)[1:3] == ['0', '0'] for row in raw[1:])
            counts['tail'] += sum(line.startswith('tail ') for line in events)
        require(next(lines, None) is None, 'extra decoded trace')
    require(counts['completed']+counts['unproven'] == 5580, 'incomplete panel')
    return dict(counts)


if __name__ == '__main__':
    print(sweep(ROOT/'build/watch'))
