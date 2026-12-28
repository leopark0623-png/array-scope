"""Regenerate the C++ buffer example, then corrupt the recorder output only."""
import argparse
from collections import Counter
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from examples.peer_audit import REFILL, workload, measure, export
from verify.sample_gap import COLUMNS, candidates, count, reference

DATA = ROOT / 'examples' / 'sample_gap.js'


def capture(cfg=REFILL):
    source = workload()
    job = measure(*source, cfg, binary=ROOT/'build'/'sink-probe')
    samples = job.pop('sink_probe')
    if job != measure(*source, cfg):
        raise AssertionError('instrumentation changed the model')
    text = export(job, cfg, workload=source[:2], record_reset=True)
    if list(map(tuple, samples)) != reference(text, 2):
        raise AssertionError('C++ probe disagrees with AS2 ledger')
    return text, samples


def project(samples, bits):
    # The XOR of the two Gray bits toggles on every source edge.
    if bits == 0:
        return [(v,r,w) for v,r,w,g in samples]
    if bits == 1:
        return [(v,r,w,(g & 1) ^ (g >> 1)) for v,r,w,g in samples]
    if bits == 2:
        return list(map(tuple, samples))
    raise ValueError('invalid marker width')


def inject(x, drop=None, repeat=None):
    for i in (drop, repeat):
        if i is not None and (type(i) is not int or i not in range(len(x))):
            raise ValueError('source index out of range')
    if drop is not None and drop == repeat:
        raise ValueError('cannot repeat the missing row')
    return [row for i,row in enumerate(x) if i != drop for _ in range(1+(i == repeat))]


def csv(bits, rows):
    return COLUMNS[bits]+'\n'+''.join(','.join(map(str,row))+'\n' for row in rows)


def sweep(x):
    bins = Counter()
    for i in range(len(x)):
        for j in range(len(x)):
            if i == j:
                continue
            y = inject(x,i,j)
            blocks = candidates(x,y)
            if not any(b['drop'][0] <= i <= b['drop'][1] and
                       b['repeat'][0] <= j <= b['repeat'][1] for b in blocks):
                raise AssertionError('injected pair lost')
            bins['invisible' if x == y else 'unique' if sum(map(count,blocks)) == 1
                 else 'ambiguous'] += 1
    return [bins[k] for k in ('invisible','ambiguous','unique')]


def chart(results):
    rows = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 436" role="img" aria-labelledby="caption">',
            '<title id="caption">Exact localization of a lost and repeated sample</title>',
            '<rect width="900" height="436" rx="16" fill="#102f39"/>',
            '<g font-family="system-ui,sans-serif" fill="#f9fcfa" font-size="18">',
            '<text x="36" y="45" fill="#82dfcc" font-size="15" letter-spacing="2">ARRAYSCOPE  /  SINK CAPTURE</text>',
            '<text x="36" y="89" font-size="30" font-weight="bold">Can we locate both recorder errors?</text>',
            '<text x="36" y="123" fill="#d0dce0">128 synthetic clocks · 16,256 ordered pairs per marker</text>']
    colors = ['#b0beca','#f8bf56','#65e0c3']
    for i, (label, totals) in enumerate(zip(['No marker','1-bit toggle','2-bit Gray'],results,strict=True)):
        y = 178+i*75
        rows.append(f'<text x="36" y="{y}">{label}</text>')
        x = 190
        for value,color in zip(totals,colors,strict=True):
            width = 460*value/sum(totals)
            rows.append(f'<rect x="{x:.3f}" y="{y-19}" width="{width:.3f}" height="23" fill="{color}"/>')
            x += width
        rows.append(f'<text x="674" y="{y}" font-weight="bold">{totals[2]:,} unique</text>')
    for i, label in enumerate(['Invisible','Ambiguous','Unique']):
        x = 36+i*195
        rows.append(f'<circle cx="{x+8}" cy="390" r="8" fill="{colors[i]}"/>')
        rows.append(f'<text x="{x+25}" y="396">{label}</text>')
    return '\n'.join([*rows,'</g></svg>',''])


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument('--write', action='store_true')
    mode.add_argument('--example', type=Path, help='create a new directory for the CSV pair')
    cli.add_argument('--bits', type=int, choices=range(3), default=0)
    cli.add_argument('--drop', type=int)
    cli.add_argument('--repeat', type=int)
    args = cli.parse_args()
    text, samples = capture()
    if args.example:
        try:
            rows = inject(project(samples,args.bits),args.drop,args.repeat)
            args.example.mkdir()
            (args.example/'reference.csv').write_text(text, encoding='ascii')
            (args.example/'samples.csv').write_text(csv(args.bits,rows), encoding='ascii')
        except (OSError,ValueError) as error:
            cli.error(str(error))
        return
    if args.drop is not None or args.repeat is not None or args.bits:
        cli.error('injection options require --example')
    results = [sweep(project(samples,b)) for b in range(3)]
    obj = dict(rows=samples, results=results)
    js = 'const sampleGap = '+json.dumps(obj)+';\n'
    for path, content in [(DATA, js), (DATA.with_suffix('.svg'), chart(results))]:
        if args.write:
            path.write_text(content)
        elif path.read_text() != content:
            raise AssertionError(f'stale example {path.name}')
    print('marker bits | invisible | ambiguous | unique')
    for b, row in enumerate(results):
        print(b,*row)


if __name__ == '__main__':
    main()
