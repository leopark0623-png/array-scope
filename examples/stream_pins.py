"""Capture committed clocks from the single-port ready/valid accelerator."""
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
EXE = ROOT/'build/stream-pins'
CASE = dict(a=[[0,1,0,-1,2],[-128,0,127,3,0],[0,-1,1,2,-2]],
            b=[[1,0,-128],[2,0,127],[-1,1,-1],[0,0,0],[1,-1,1]],
            size=2,order='snake',cache=2,width=2,space=16,holds=1,
            read='0001',write='010',reset=-1)


def capture(a,b,size,order,cache,width,space,holds,read,write,reset,
            mode='carry',tap=True,exe=EXE,bus=None,replacement=None,commit="1",ports=None,pack_banks=None,
            bank_timing=None,pack_ahead=None,commit_mode=None,update=None,
            reader_start=None,reader_width=None,reader_ready=None,stderr=None,producer_banks=None,
            output_port=None):
    args = [exe,'--resume','1','--trace','1','--size',str(size),'--cache',str(cache),
            '--order',order,'--bandwidth',str(width),'--stage',str(space),
            '--stalls',str(holds),'--read-ready',read,'--write-ready',write]
    for key,value in (('start',reader_start),('width',reader_width),('ready',reader_ready)):
        if value is not None:
            args += ['--reader-'+key,str(value)]
    if output_port is not None:
        args += ['--output-port',output_port]
    if producer_banks is not None:
        args += ['--producer-banks',str(producer_banks)]
    if commit_mode is not None:
        args += ['--commit-mode',commit_mode]
    if ports is not None:
        args += ['--pack-ports',ports]
    if pack_ahead is not None:
        args += ['--pack-ahead',str(pack_ahead)]
    if bank_timing is not None:
        args += ['--bank-timing',bank_timing]
    if pack_banks is not None:
        args += ['--pack-banks',pack_banks]
    if bus:
        args += ['--pin-bus',bus]
    if tap:
        args += ['--inspect','1','--tap','1']
    if mode:
        args += ['--stream-pins',mode]
    if reset>=0:
        args += ['--reset-at',str(reset)]
    values = [len(a),len(b),len(b[0])] + [v for row in a+b for v in row]
    if update is not None:
        args += ['--retain','1']
        x,y = update
        values += [len(x),len(y),len(y[0])] + [v for row in x+y for v in row]
    if replacement is not None:
        args += ['--replace','1','--commit-ready',commit]
        x,y = replacement
        values += [len(x),len(y),len(y[0])] + [v for row in x+y for v in row]
    raw = subprocess.check_output(args,input=' '.join(map(str,values)),text=True,timeout=20,stderr=stderr)
    return json.loads(raw)


def metrics(run):
    blocked = [r for r in run['trace'] if r['valid'] and not r['ready']]
    active = [run['pins'][r['cycle']] for r in blocked if run['pins'][r['cycle']][1]]
    return [len(run['trace']),len(blocked),len(active),
            sum(c[2] for frame in active for c in frame[2:])]


def panel():
    result = []
    for stage,reset in [(16,-1),(16,46),(0,-1)]:
        run = capture(**dict(CASE,space=stage,reset=reset))
        rows = []
        for r,p in zip(run['trace'],run['pins']):
            rows.append([r[k] for k in ('phase','tile','step','panel','target','offset',
                                        'data','valid','ready')] + p[:2]+[c[:5] for c in p[2:]])
        result.append(dict(metrics=metrics(run),rows=rows,c=run['c']))
    return result


if __name__=='__main__':
    runs = panel()
    if sys.argv[1:]==['--json']:
        print(json.dumps(runs,separators=(',',':')))
    else:
        print('Case / clocks / blocked / advances during blockage / enabled adds during blockage')
        for name,run in zip(('staged','reset46','unstaged'),runs):
            print(name,*run['metrics'])
