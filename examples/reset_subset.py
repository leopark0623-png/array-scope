"""Minimize an observed joint slowdown relative to eager trace issue."""
import argparse
from dataclasses import asdict
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from examples.retry_guard import replay
from verify.reset_subset import Trial, reduce_trial

DEMO = Trial(79, 77, '0000001', (19, 67, 136, 143), 4, 'spare')
DATA = ROOT / 'examples' / 'reset_subset-data.js'


def report(trial):
    inputs = dict(asdict(trial), resets=list(trial.resets))
    return dict(inputs=inputs, **reduce_trial(trial, replay))


def encode(data):
    return json.dumps(data, sort_keys=True, separators=(',', ':'), allow_nan=False)


def unique(pairs):
    if len(dict(pairs)) != len(pairs):
        raise ValueError("duplicate JSON field")
    return dict(pairs)


def check(text):
    # Reconstruct only the inputs. Never use the claimed winner or timings
    # to decide which schedules to execute.
    data = json.loads(text, object_pairs_hook=unique)
    try:
        inputs = data['inputs'].copy()
        if not isinstance(inputs['resets'], list):
            raise ValueError("expected an array of reset edges")
        inputs['resets'] = tuple(inputs['resets'])
        trial = Trial(**inputs)
    except (AttributeError, KeyError, TypeError) as exc:
        raise ValueError("invalid report inputs") from exc
    if encode(report(trial)) != encode(data):
        raise ValueError("report does not match replay")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest='mode', required=True)
    run = modes.add_parser('reduce', help='print a reproducible JSON report')
    run.add_argument('policy', choices=['head', 'spare'])
    run.add_argument('ids', type=int)
    run.add_argument('first', type=int)
    run.add_argument('retry', type=int)
    run.add_argument('ready')
    run.add_argument('resets', type=int, nargs='+')
    modes.add_parser('check').add_argument('report', type=Path)
    modes.add_parser('demo').add_argument('--write', action='store_true')
    args = parser.parse_args()
    try:
        if args.mode == 'reduce':
            case = Trial(args.first, args.retry, args.ready, tuple(args.resets),
                         args.ids, args.policy)
            print(encode(report(case)))
        elif args.mode == 'check':
            check(args.report.read_text())
            print("Verified all reset subsets against the model and reference checks")
        else:
            data = report(DEMO)
            script = 'const resetStudy = ' + encode(data) + ';\n'
            if args.write:
                DATA.write_text(script)
            if DATA.read_text() != script:
                raise ValueError("stale reset subset data")
            print(len(data['rows']), "subsets, greedy", data['greedy'],
                  "shortest", data['shortest'])
    except (ValueError, OSError) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    main()
