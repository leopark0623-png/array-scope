"""Sweep bus phases with a fixed local read latency and a one-packet return path."""
import argparse
from collections import Counter
import csv
import io
import json
from pathlib import Path
import subprocess
import sys

from scale_study import workload

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0,str(ROOT))
from verify import recycle, residency
from verify.edges import require

COMMON = ('--resume 1 --order snake --recycle 1 --split-words 1 --trace 1 --inspect 1 --tap 1 ')
TURN = '--size 5 --banks 6 --bandwidth 2 --copy-width 4 --copy-order first --stage 7'
FULL = '--size 8 --banks 8 --bandwidth 5 --copy-width 3 --copy-order idle --stage 20 --skew-a 1'


def pack(e):
    reply = e.get('response',{})
    return [e['phase'],e['tile'],e['step'],len(e.get('grants',[])),
            reply.get('issued',-1),int(reply.get('ready',False)),
            e['panel'],e['offset'],int(e['ready']),e['fill']]


def cases():
    for mask in ('1','01','11110000'):
        yield (24,9,24),FULL,'1','1',mask
    for i in range(5):
        for j in range(3):
            yield (3,2,9),TURN,'0'*i+'1'+'0'*(4-i),'0'*j+'1'+'0'*(2-j),'1'
    yield (3,2,9),TURN,'10000','100','001'


def outputs(binary):
    yield 'response-turn.txt',workload(3,2,9)[0]
    out = io.StringIO()
    table = csv.writer(out,lineterminator='\n')
    table.writerow('shape read write ready mode cycles load stall mac drain store fragment copy packets overlap blocked early_B read_B write_B register_B'.split())
    samples = {}
    for shape,config,read,write,mask in cases():
        m,k,n = shape
        source,c = workload(*shape)
        rows = [list(map(int,row.split())) for row in source.splitlines()[1:]]
        for mode in ('serial','elastic'):
            opts = (COMMON+config+f' --read-ready {read} --write-ready {write} '
                    f'--response {mode} --response-ready {mask}')
            run = json.loads(subprocess.check_output([binary,*opts.split()],input=source.encode()))
            require(run['c']==c,'signed product')
            require(not residency.check(run,[(rows[:m],rows[m:])])['mismatches'],'cell state')
            recycle.check(run)
            r,s = run['responses'],run['stats']
            phases = Counter(e['phase'] for e in run['trace'])
            durations = [phases[p] for p in ('load','stall','mac','drain','store','fragment','copy')]
            require(sum(durations)==s['cycles'],'missing phase')
            require((s['read_bytes'],s['write_bytes'])==((24,108) if m==3 else (720,2304)),'traffic')
            table.writerow(['x'.join(map(str,shape)),read,write,mask,mode,s['cycles'],*durations,
                            r['packets'],r['overlap'],r['blocked'],s['prefetched'],
                            s['read_bytes'],s['write_bytes'],r['bytes']])
            if m==3 and read=='10000' and write=='100':
                samples.setdefault(mask,[]).append([pack(e) for e in run['trace']])
    yield 'responses.csv',out.getvalue()
    page = (ROOT/'responses.html').read_text()
    marker = '<script id="cases" type="application/json">'
    begin = page.index(marker)+len(marker)
    end = page.index('</script>',begin)
    yield '../responses.html',page[:begin]+json.dumps(samples,separators=(',',':'))+page[end:]


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--check',action='store_true')
    opts = parser.parse_args()
    for name,data in outputs(ROOT/'build/arrayscope'):
        if opts.check:
            require((HERE/name).read_bytes()==data.encode(),name+' differs')
            print('Verified',name)
        else:
            (HERE/name).write_bytes(data.encode())
