"""Compare complete C++ traces to Python and independently check held replies."""
from collections import Counter
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from examples.origin_sweep import cases, capture
from verify.edges import require
from verify.hold import audit


def sweep(binary):
    totals = Counter()
    for c, commit, clocks, lines in capture(binary, cases()):
        if commit is None:
            require(lines[-1] == 'unproven', 'unexpected rejection')
            totals['unproven'] += 1
            continue
        result = audit(lines)
        issue = result.pop('first')
        require(not issue, f'{c.line()} {issue}')
        require(result['edges'] == clocks and result['stalls'] == result['checks'],
                'lost edge or unresolved stall')
        totals.update(result)
        totals['completed'] += 1
    require(totals['completed']+totals['unproven'] == 5580, 'incomplete sweep')
    return dict(totals)


if __name__ == '__main__':
    print(sweep(ROOT/'build/watch'))
