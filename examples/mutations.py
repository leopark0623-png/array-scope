"""Compile deliberately faulty temporary C++ copies and archive actual observations."""
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from verify.edges import compare, drive, witness

# Each mutation is applied in isolation. Refuse to proceed after source drift.
FAULTS = [
    ('sign', 'pe.east.value * pe.south.value', '(pe.east.value & 255) * pe.south.value'),
    ('hold', '            snapshot();\n        }',
     '            else mesh.lose_sum();\n            snapshot();\n        }'),
    ('reset', 'std::fill(grid.begin(), grid.end(), PE{});',
     'for (auto& pe : grid) { int old = pe.sum; pe = PE{}; pe.sum = old; }'),
]


def replace_once(text, old, new):
    if text.count(old) != 1:
        raise ValueError('review mutation target '+old)
    return text.replace(old, new)


def outputs():
    case = json.loads((ROOT/'examples'/'edges.json').read_text())
    baseline = compare(case, drive(case))
    if baseline['first']:
        raise ValueError('clean probe diverged')
    recordings = []
    for (label, old, new), location in zip(FAULTS, [(2,0,1),(3,0,1),(10,0,0)]):
        model = (ROOT/'src'/'model.hpp').read_text()
        probe = (ROOT/'src'/'probe.cpp').read_text()
        if label == 'hold':
            probe = replace_once(probe, old, new)
            model = replace_once(model, '    void clear()', '    void lose_sum() { '
                                 'for (auto& pe : grid) pe.sum = 0; }\n    void clear()')
        else:
            model = replace_once(model, old, new)
        with TemporaryDirectory(dir=ROOT/'build') as folder:
            tmp = Path(folder)
            (tmp/'model.hpp').write_text(model)
            (tmp/'probe.cpp').write_text(probe)
            flags = shlex.split(os.environ.get('CXXFLAGS', '-std=c++17 -O2'))
            compiler = shlex.split(os.environ.get('CXX', 'c++'))
            exe = tmp/'probe'
            subprocess.run([*compiler, *flags, str(tmp/'probe.cpp'), '-o', str(exe)],
                           check=True, timeout=90)
            result = compare(case, drive(case, exe))
            first = result['first']
            if not first or tuple(first[k] for k in ('clock','row','col')) != location:
                raise ValueError(f'{label} escaped or moved: {first}')
            if label == 'sign' and result['frames'][9][4]:
                raise ValueError('sign error should cancel before reset')
            short = witness(result)
            replay = compare(short['case'], drive(short['case'], exe))
            if witness(replay) != short:
                raise ValueError('prefix failed to reproduce '+label)
            if label == 'sign':
                yield 'sign-prefix.json', json.dumps(short, indent=2)+'\n'
                yield 'sign.csv', drive(case, exe)
            recordings.append(dict(result, label=label))
    recordings.append(dict(baseline, label='clean'))
    yield 'faults.js', 'window.captures='+json.dumps(recordings, separators=(',', ':'))+';\n'
