"""Rebuild the offline port timeline from the production C++ executable."""
import argparse
from collections import Counter
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from verify.port_capture import A, B, Job, audit, replay

CASES = (Job(), Job(9), Job(9, 9), Job(write='1'), Job(8, 32, '10000', '1000'),
         Job(8, 32, '10000', '1000', 113))
DATA = ROOT/'examples'/'port_capture.js'


def run(job, exe=ROOT/'build'/'arrayscope', *, watch=False, trace=True):
    args = [exe, '--resume', '1', '--size', '4', '--bandwidth', str(job.width),
            '--stage', str(job.stage), '--stalls', '1', '--read-ready', job.read,
            '--write-ready', job.write, '--trace', str(int(trace)), '--inspect', str(int(trace))]
    if watch:
        args.extend(['--watch-store', str(int(watch))])
    if job.reset >= 0:
        args.extend(['--reset-at', str(job.reset)])
    payload = '14 4 11 ' + ' '.join(str(x) for row in A+B for x in row)
    return json.loads(subprocess.check_output(args, input=payload, text=True, timeout=15))


def demo(job, trace, data, beats):
    samples = {t: value for t, _, value in replay(job, data)}
    # Keep the self-contained HTML dataset small. A port payload is shared
    # by all consecutive denials and its eventual acceptance.
    rows = []
    for p in trace['trace']:
        t = p['cycle']
        key = (p['panel'], p['target'], p['offset'], p['data'])
        ref = beats.setdefault(key, len(beats)+1) if p['valid'] else 0
        rows.append([p['phase'][0] if p['phase'] != 'stall' else 'h', p['tile'], p['step'],
                     ref if p['ready'] else -ref, p['fill'], samples.get(t, -1)])
    return dict(job=vars(job), stats=trace['stats'], length=len(data),
                phases=Counter(p['phase'] for p in trace['trace']), rows=rows)


def figure(results):
    """Zoom the first tile transition. Letters keep the plot readable without color."""
    palette = {'s': ('Store', '#344e60'), 'l': ('Load', '#265ea4'),
               'm': ('MAC', '#076458'), 'h': ('Hold', '#8a5400')}
    lines = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 324" '
             'font-family="sans-serif" fill="#183747" font-size="16">',
             '<rect width="900" height="324" rx="14" fill="#eef4f3"/>',
             '<text x="28" y="40" font-size="24" font-weight="bold">A wider port can delay the next tile</text>',
             '<text x="28" y="68">ArrayScope  /  Synthetic C++ replay  ·  Read 101  ·  Write 001  ·  First tile transition</text>',
             '<g text-anchor="middle" font-weight="bold"><text x="101" y="111">Port / Stage</text>',
             '<text x="818" y="111">Job clocks</text>']
    for col, t in enumerate(range(41, 49)):
        lines.append(f'<text x="{212+69*col}" y="111">{t}</text>')
    for i, r in enumerate(results[:3]):
        y = 148+50*i
        w, s = r['job']['width'], r['job']['stage']
        lines.append(f'<text x="101" y="{y}">{w} B / {s} B</text>')
        for col, row in enumerate(r['rows'][41:49]):
            x = 212+69*col
            label, color = palette[row[0]]
            lines.append(f'<rect x="{x-33}" y="{y-24}" width="66" height="37" rx="5" fill="{color}"/>')
            lines.append(f'<text x="{x}" y="{y}" fill="white">{label}</text>')
        total = r['stats']['cycles']
        lines.append(f'<text x="818" y="{y}" font-size="21">{total}</text>')
    lines.append('</g><text x="28" y="299">At clock 43, only the middle run is still loading tile 1. Its first nine-byte beat did not fit ahead.</text></svg>')
    return '\n'.join(lines)+'\n'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--update', action='store_true', help='regenerate the page data')
    parser.add_argument('--case', type=int, choices=range(len(CASES)), default=0)
    files = parser.add_mutually_exclusive_group()
    files.add_argument('--save', type=Path, help='save a new binary mesh recording')
    files.add_argument('--audit', type=Path, help='check a full C++ JSON log for this case')
    files.add_argument('--replay', type=Path, help='check a recording against the specified case')
    args = parser.parse_args()
    if args.audit:
        try:
            data = audit(CASES[args.case], json.loads(args.audit.read_text()))
        except (KeyError, TypeError, IndexError, ValueError) as error:
            parser.error(str(error))
        print(f'checked full trace and {len(data)} record bytes')
        return
    if args.replay:
        try:
            samples = replay(CASES[args.case], args.replay.read_bytes())
        except ValueError as error:
            parser.error(str(error))
        print(f'checked {len(samples)} timed mesh samples')
        return
    results, beats = [], {}
    for i, job in enumerate(CASES):
        trace = run(job)
        data = audit(job, trace)
        if args.save and i == args.case:
            with args.save.open('xb') as out:
                out.write(data)
        results.append(demo(job, trace, data, beats))
        print(i, job, trace['stats']['cycles'], 'clocks,', len(data), 'record bytes')
    dataset = dict(runs=results, beats=[None, *beats])
    source = 'const portData='+json.dumps(dataset, separators=(',', ':'))+';\n'
    chart = DATA.with_suffix('.svg')
    if args.update:
        DATA.write_text(source)
        chart.write_text(figure(results))
    elif DATA.read_text() != source or chart.read_text() != figure(results):
        parser.error('stale demo data')


if __name__ == '__main__':
    main()
