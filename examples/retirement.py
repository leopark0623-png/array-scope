"""Time result publication and cancellation retirement separately."""
import argparse
from collections import Counter
from itertools import product
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.response_restart import DEFAULT, EXE, arguments, check, encode, pattern, require

SIGNED = ([[-128]],[[127]])
JOBS = (([[0]],[[0]]), SIGNED, ([[1,3]],[[5],[7]]))
SHORT_MASKS = ('1','01','00001',DEFAULT)
SPARSE = '0'*24+'1'+'0'*39
MASKS = (*SHORT_MASKS,SPARSE)


def replay(lag, policy='tagged', reply=DEFAULT, width=4, job=SIGNED, exe=EXE, baseline=None):
    issue,latency = pattern(width,reply,lag,job)
    cut = issue+1
    args = arguments(width,reply,latency,policy,cut,exe)
    raw = encode(*job)*2
    def invoke(cmd):
        return json.loads(subprocess.check_output(cmd,input=raw,text=True,timeout=10))
    run = invoke([*args,'--trace-retirement','1'])
    require('retirement' in run, 'missing retirement trace')
    check(run,job,width,reply,latency,policy,cut)
    original = invoke([baseline or exe,*args[1:]])
    require({k:v for k,v in run.items() if k!='retirement'}==original, 'commit record changed')
    return run


def summary(run):
    link = run['return_path']
    tx = run['transaction']
    tail = run['retirement']
    cut = run['response_reset']
    issue = run['aborted_issue']
    # Each symbol represents one post-commit clock. A READY pulse without
    # an offer is idle. Only a simultaneous offer and READY releases the slot.
    states = ''.join('I' if 'issued' not in row else 'D' if row['ready'] else 'H'
                     for row in tail['edges'])
    drop = tail['quiet_cycle'] if states else link['drop']
    live = next(e['cycle'] for e in run['trace'] if e.get('response',{}).get('ready'))
    return dict(issue=issue,reset=cut,live=live,first=next(e['cycle'] for e in run['trace'][cut+1:]
                if 'grants' in e),drop=drop,commit=tx['commit_cycle'],quiet=tail['quiet_cycle'],
                states=states,bytes=link['payload_bytes'],result=run['c'][0][0])


def compare(lag,reply=DEFAULT,**opts):
    return {policy:summary(replay(lag,policy,reply,**opts)) for policy in ('drain','tagged')}


def sweep(exe=EXE,baseline=None):
    opts = dict(exe=exe,baseline=baseline)
    counts = Counter()
    for job,reply,lag,width in product(JOBS,SHORT_MASKS,range(8,65,4),(2,4)):
        case = summary(replay(lag,reply=reply,width=width,job=job,**opts))
        counts[len(case['states'])] += 1
    print(sum(counts.values()),'short jobs,',sum(counts.values())-counts[0],
          'late drops, maximum tail',max(counts))
    data = {reply:[compare(lag,reply,**opts) for lag in range(1,65)] for reply in MASKS}
    for reply,pairs in data.items():
        print('mask',reply,'late drops',sum(bool(p['tagged']['states']) for p in pairs),
              'longest tail',max(len(p['tagged']['states']) for p in pairs))
    return data


def graph(data):
    """Compare absolute clocks for the tie and the following latency."""
    a,b = [p['tagged'] for p in data[SPARSE][12:14]]
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 960 416" role="img">',
           '<title>One clock changes which reply takes the return port</title>',
           '<desc>The result arrives 64 clocks earlier, but the port is quiet just three clocks earlier.</desc>',
           '<rect width="960" height="416" rx="14" fill="#112d3d"/>',
           '<g font-family="sans-serif" fill="#f4fafb" font-size="17">',
           '<text x="38" y="47" font-size="26" font-weight="bold">The two completion times</text>',
           '<text x="38" y="78" fill="#c0d6df">Tagged recovery  /  Synthetic signed product  /  Reset at clock 12</text>']
    x = lambda t: 134+8*t
    for tick in (0,24,48,72,88):
        svg.append(f'<path d="M{x(tick)} 120v175" stroke="#446276" stroke-dasharray="4 4"/>')
        svg.append(f'<text x="{x(tick)}" y="111" text-anchor="middle">{tick}</text>')
    for y,lag,p in [(145,13,a),(235,14,b)]:
        commit,quiet = p['commit'],p['quiet']
        svg.append(f'<text x="38" y="{y+21}">Lag {lag}</text>')
        svg.append(f'<rect x="134" y="{y}" width="{8*commit}" height="28" fill="#71e1c3"/>')
        svg.append(f'<rect x="{x(commit)}" y="{y}" width="{8*(quiet-commit)}" height="28" fill="#ffaf75"/>')
        if quiet==commit:
            svg.append(f'<text x="{x(quiet)}" y="{y+52}" text-anchor="end">Commit and quiet · {quiet}</text>')
        else:
            svg.append(f'<text x="{x(commit)}" y="{y+52}" text-anchor="middle">Commit · {commit}</text>')
            svg.append(f'<text x="{x(quiet)}" y="{y+52}" text-anchor="end">Quiet · {quiet}</text>')
    svg.extend(['<text x="134" y="337" fill="#71e1c3">Time to publication</text>',
                '<text x="410" y="337" fill="#ffaf75">Old reply still held after publication</text>',
                f'<text x="38" y="386" font-size="21">Result visible {a["commit"]-b["commit"]} clocks sooner   /   Port quiet {a["quiet"]-b["quiet"]} clocks sooner</text>',
                '</g></svg>'])
    return '\n'.join(svg)+'\n'


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--exe',default=EXE)
    parser.add_argument('--baseline',help='previous flight binary for the commit-only run')
    parser.add_argument('--lag',type=int,choices=range(1,65),metavar='1..64')
    parser.add_argument('--reply',choices=(*SHORT_MASKS,'sparse'),default='sparse')
    parser.add_argument('--check-demo',action='store_true')
    args = parser.parse_args()
    if args.lag:
        if args.check_demo:
            parser.error('--check-demo needs the complete sweep')
        print(json.dumps(compare(args.lag,SPARSE if args.reply=='sparse' else args.reply,exe=args.exe,baseline=args.baseline),indent=2))
    else:
        data = sweep(args.exe,args.baseline)
        if args.check_demo:
            page = (ROOT/'retirement.html').read_text()
            raw = page.split('id="records">',1)[1].split('</script>',1)[0]
            require(json.loads(raw)==data,'replay differs from regenerated records')
            require((ROOT/'examples/retirement.svg').read_text()==graph(data),'stale graph')
            print('320 paired records and graph matched')
