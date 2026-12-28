"""Drive the instrumented C++ mesh and audit every link, sum and signature."""
import argparse
from collections import Counter
from itertools import combinations
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.advance import DEMO, operands
from examples.write_budget import verify_plan
from verify import edges
from verify.local_write import LABEL, active, diagnose, expected, fold

DATA = ROOT/'examples'/'local_write.js'


def scenarios():
    yield 0,()
    for step in range(10):
        for width in (1,2):
            for group in combinations(active(step),width):
                yield step,group


def captures(control, cases, prior=False, exe=ROOT/'build'/'local-write', *, extended=False):
    """Read C++ observations. Compute the reference from dot-product prefixes."""
    expected(control)
    a,b = operands(4,prior)
    case = dict(size=4,epochs=[dict(a=a,b=b,enable=control)])
    frames = edges.compare(case,edges.drive(case))
    if frames['first']:
        raise AssertionError('unmodified mesh disagrees with geometric reference')
    commands = [f'{int(prior)} {len(cases)}']
    for step,cells in cases:
        commands.append(f'{control} {step} {sum(1<<z for z in cells)}')
    command = [exe,'--byte'] if extended else [exe]
    result = subprocess.run(command,input='\n'.join(commands)+'\n',text=True,
                            capture_output=True,check=True,timeout=60)
    lines = iter(result.stdout.splitlines())
    clocks = [i for i,go in enumerate(control,1) if go=='1']
    final = [sum(x*y for x,y in zip(row,col)) for row in a for col in zip(*b)]
    for step,cells in cases:
        target = clocks[step]
        trace, low, global_bit = [],[],[]
        packed = bytearray()
        for t,(_,_,count,grid,_) in enumerate(frames['frames']):
            value,*raw = map(int,next(lines).split())
            if extended:
                packed.append(raw.pop(0))
            if len(raw)!=80:
                raise AssertionError('bad C++ register count')
            for z,ref in enumerate(grid):
                r,c = divmod(z,4)
                q = count-1-r-c
                tag = q if 0<=q<4 else -1
                wanted = [tag,ref[1],tag,ref[3],ref[4]]
                if z in cells and t==target:
                    # The selected sum still has the preceding edge's value.
                    wanted[-1] = frames['frames'][t-1][3][z][-1]
                if raw[5*z:5*z+5]!=wanted:
                    raise AssertionError((step,cells,t,z,wanted,raw[5*z:5*z+5]))
            sums = raw[4::5]
            if value!=fold(z for z,v in enumerate(sums) if v%2):
                raise AssertionError('incorrect C++ reduction')
            trace.append(value)
            low.append(sum((v%2)<<z for z,v in enumerate(sums)))
            global_bit.append((sums[0]+sums[3]+sums[15])%2)
        if list(map(int,next(lines).split()))!=final:
            raise AssertionError('wrong final matrix')
        record = dict(step=step,cells=list(cells),clock=target,trace=trace,low=low,corner=global_bit)
        if extended:
            record['packed'] = bytes(packed)
        yield record
    if next(lines,None) is not None:
        raise AssertionError('extra C++ data')


def study():
    cases = list(scenarios())
    clean,*runs = captures(DEMO,cases)
    if clean['trace']!=expected(DEMO):
        raise AssertionError('clean signature differs')
    singles = {}
    counts = Counter()
    records = []
    for run in runs:
        t = run['clock']
        cells = run['cells']
        delta = run['trace'][t]^clean['trace'][t]
        report = diagnose(DEMO,run['trace'])
        if (report['clocks']!=[t] or report['status']!=('single' if len(cells)==1 else 'pair')
                or [list(divmod(z,4)) for z in cells] not in report['candidates']):
            raise AssertionError(report)
        if len(cells)==1:
            singles[t,delta&15] = cells[0]
            counts['singles'] += 1
            counts['corner_hits'] += run['corner']!=clean['corner']
        else:
            counts['pairs'] += 1
            counts['aliases'] += (t,delta&15) in singles
            counts['unique_pairs'] += len(report['candidates'])==1
        records.append([t,*cells,delta])
    # Repeat the single-site campaign on the previous global calibration.
    prior,*faults = captures(DEMO,[case for case in cases if len(case[1])<=1],True)
    counts['prior_hits'] = sum(r['trace']!=prior['trace'] for r in faults)
    counts['prior_corner_hits'] = sum(r['corner']!=prior['corner'] for r in faults)
    return dict(control=DEMO,labels=LABEL,clean=clean['trace'],records=records,counts=counts,
                best4=verify_plan(clean,runs))


def chart(data):
    counts = data['counts']
    total = counts['pairs']
    unique = counts['unique_pairs']
    singles = {tuple(r[:1]+r[-1:]) for r in data['records'] if len(r)==3}
    collisions = sum((r[0],r[-1]) in singles for r in data['records'] if len(r)==4)
    rows = [('Low four bits',counts['aliases']),
            ('Best four-bit wiring',data['best4']['aliases']),
            ('Five-bit wiring',collisions)]
    out = ['<svg xmlns="http://www.w3.org/2000/svg" width="920" height="422" '
           'viewBox="0 0 920 422" role="img" aria-labelledby="title">',
           '<title id="title">Pairs of delayed writes that look like one delayed write</title>',
           '<rect width="920" height="422" rx="16" fill="#eef4f3"/>',
           '<g font-family="DejaVu Sans, sans-serif" fill="#163543">']

    def label(x,y,size,content,bold=False):
        weight = 'bold' if bold else 'normal'
        out.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}">{content}</text>')

    label(32,42,16,'ARRAYSCOPE    /    4 × 4 MESH    /    SYNTHETIC C++ FAULT INJECTION',True)
    label(32,92,32,'When do two late writes look like one?',True)
    label(32,128,19,f'Each bar counts ambiguous cases among {total} simultaneous pairs.')
    for i,(name,n) in enumerate(rows):
        y = 176+i*57
        label(32,y+7,20,name,True)
        out.append(f'<rect x="285" y="{y-14}" width="516" height="28" fill="#d6e2e2"/>')
        out.append(f'<rect x="285" y="{y-14}" width="{516*n/total:g}" height="28" fill="#b84815"/>')
        label(826,y+8,23,n,True)
    out.append('<rect x="0" y="334" width="920" height="88" fill="#134644"/>')
    out.append('<g fill="#ffffff">')
    label(32,370,21,f'Five bits identify all {counts["singles"]} single delays.',True)
    label(32,401,19,f'Only {unique} pairs have a unique location. The remaining {total-unique} have multiple explanations.')
    return '\n'.join(out+['</g></g></svg>',''])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--write',action='store_true')
    mode.add_argument('--example',type=Path,help='write five-bit captures to a new directory')
    args = parser.parse_args()
    if args.example:
        cases = [(0,()),(2,(5,)),(2,(0,1)),(4,(1,2))]
        results = list(captures(DEMO,cases))
        try:
            args.example.mkdir()
            for name,r in zip(('clean','single','pair','ambiguous'),results):
                (args.example/(name+'.bits')).write_text(
                    ''.join(f'{v:05b}\n' for v in r['trace']),encoding='ascii')
        except OSError as exc:
            parser.error(str(exc))
        return
    data = study()
    text = 'const writeData = '+json.dumps(data,separators=(',',':'))+';\n'
    for path,content in [(DATA,text),(DATA.with_suffix('.svg'),chart(data))]:
        if args.write:
            path.write_text(content,encoding='utf-8')
        elif path.read_text(encoding='utf-8')!=content:
            raise AssertionError(f'stale demo file {path.name}')
    print(dict(data['counts']))
    print('Best four-bit plan',data['best4'])


if __name__=='__main__':
    main()
