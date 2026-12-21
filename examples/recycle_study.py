"""Regenerate both the shared-port comparison and its standalone trace data."""
import argparse
from collections import Counter
import csv
import io
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
from verify import residency, recycle
from verify.edges import require


def mask(period, closed):
    return ''.join('0' if i in closed else '1' for i in range(period))


def run_job(binary, source, side, stage, read, write, on, width=2, rate=0, order="defer"):
    args = (f'--resume 1 --cache 2 --order snake --bandwidth {width} --size {side} '
            f'--stage {stage} --read-ready {read} --write-ready {write} '
            f'--recycle {on} --trace 1 --inspect 1 --tap 1')
    if rate:
        args += f' --copy-width {rate} --copy-order {order}'
    data = source.read_bytes()
    rows = [list(map(int, line.split())) for line in data.splitlines()]
    m, _, _ = rows[0]
    a, b = rows[1:m+1], rows[m+1:]
    run = json.loads(subprocess.check_output([binary,*args.split()], input=data, timeout=20))
    require(run['c'] == [[sum(x*y for x,y in zip(row,col)) for col in zip(*b)]
                         for row in a], 'wrong dot product')
    require(not residency.check(run, [(a,b)])['mismatches'], 'PE mismatch')
    if on or rate:
        recycle.check(run)
    return run


def pack(run):
    # One character per absolute clock. Lowercase means held valid.
    codes = dict(load='R', mac='P', drain='D', store='W')
    stream = []
    for f in run['trace']:
        symbol = codes[f['phase']]
        stream.append('.' if not f['valid'] else symbol if f['ready'] else symbol.lower())
    starts = [e['cycle'] for e in run['trace'] if e['phase']=='mac' and e['step']==0]
    return dict(bus=''.join(stream), starts=starts)


def copies(binary):
    """Keep fixed-address experiments separate from the ideal remap series."""
    buf = io.StringIO()
    out = csv.writer(buf, lineterminator='\n')
    out.writerow('job,rate,policy,cycles,copied_B,direct_B,copy_clocks,exposed,read_B,write_B'.split(','))
    data = {}
    for name, file, side, stage, width, read, write in [
            ('long','scale-24x16x24.txt',8,20,2,mask(62,[1,56]),mask(62,[16,19])),
            ('short','copy-tail.txt',3,8,8,'1','1'),
            ('held','copy-tail.txt',3,2,2,'000111','0110101')]:
        data[name] = {}
        for rate in (1,2,3,4,8):
            group = []
            for policy in ('fixed','first','defer','idle'):
                on = int(policy!='fixed')
                order = policy if on else 'defer'
                run = run_job(binary,HERE/file,side,stage,read,write,on,width,rate,order)
                stats, cp = run['stats'],run['copy']
                out.writerow([name,rate,policy,stats['cycles'],cp['bytes'],cp['direct'],
                              cp['clocks'],cp['exposed'],stats['read_bytes'],stats['write_bytes']])
                first = next(e['cycle'] for e in run['trace']
                             if e['phase']=='mac' and e['step']==run['k']+side-1)
                count = 28 if name=='long' else 10
                # Slot writes from the first release through the store window.
                cells = []
                for e in run['trace'][first:first+count]:
                    if e['tile'] != 0:
                        cells.append(['next'])
                    elif 'copy' in e:
                        cells.append([e['phase'],'copy',e['copy']['offset'],e['copy']['data']])
                    elif e['early']:
                        cells.append([e['phase'],'direct' if e['ready'] else 'held',e['offset'],e['data']])
                    else:
                        cells.append([e['phase']])
                group.append(dict(start=first,cells=cells,cycles=stats['cycles'],tail=cp['exposed']))
            data[name][rate] = group
    return buf.getvalue(), data


def outputs(binary):
    buf = io.StringIO()
    out = csv.writer(buf, lineterminator='\n')
    out.writerow('case,side,stage_B,input_budget_B,recycle,load,mac,drain,store,cycles,'
                 'read_B,write_B,prefetch_B,borrowed_peak_B'.split(','))
    cases = []
    for name, read, write in [('period62', mask(62,[1,56]), mask(62,[16,19])),
                              ('open','1','1'), ('loss','000111','1')]:
        small = name == 'loss'
        file = HERE/('recycle-loss.txt' if small else 'scale-24x16x24.txt')
        for d, stage in ([(2,0)] if small else [(6,52),(8,20)]):
            runs = [run_job(binary,file,d,stage,read,write,on) for on in (0,1)]
            for on, run in enumerate(runs):
                counts = Counter(e['phase'] for e in run['trace'])
                stats = run['stats']
                out.writerow([name,d,stage,2*d*run['k']+stage,on,
                              *(counts[k] for k in ('load','mac','drain','store')),
                              stats['cycles'],stats['read_bytes'],stats['write_bytes'],
                              stats['prefetched'],run.get('recycle',{}).get('borrowed_peak',0)])
            if d != 6:
                cases.append(dict(d=d,k=run['k'],stage=stage, origins=run['origins'],
                                  runs=[pack(r) for r in runs]))
    yield 'recycle.csv', buf.getvalue()
    offsets = io.StringIO()
    writer = csv.writer(offsets, lineterminator='\n')
    writer.writerow(['offset','fixed6','fixed8','recycle8'])
    file = HERE/'scale-24x16x24.txt'
    for start_clock in range(62):
        read, write = [m[start_clock:]+m[:start_clock]
                       for m in (mask(62,[1,56]), mask(62,[16,19]))]
        times = []
        for d, stage, on in [(6,52,0),(8,20,0),(8,20,1)]:
            args = (f'--resume 1 --cache 2 --order snake --bandwidth 2 --size {d} '
                    f'--stage {stage} --read-ready {read} --write-ready {write} --recycle {on}')
            result = json.loads(subprocess.check_output([binary,*args.split()],
                                input=file.read_bytes(),timeout=20))
            times.append(result['stats']['cycles'])
        writer.writerow([start_clock,*times])
    yield 'recycle-offsets.csv', offsets.getvalue()
    page = (ROOT/'recycle.html').read_text()
    start = page.index('<script id="cases" type="application/json">') + len('<script id="cases" type="application/json">')
    end = page.index('</script>',start)
    page = page[:start]+json.dumps(cases,separators=(',',':'))+page[end:]
    table, data = copies(binary)
    yield 'copy.csv', table
    marker = '<script id="copies" type="application/json">'
    start = page.index(marker)+len(marker)
    end = page.index('</script>',start)
    yield '../recycle.html', page[:start]+json.dumps(data,separators=(',',':'))+page[end:]


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--check', action='store_true')
    opts = parser.parse_args()
    for file, data in outputs(ROOT/'build/arrayscope'):
        if opts.check:
            require((HERE/file).read_bytes() == data.encode(), file+' differs')
            print('Verified', file)
        else:
            (HERE/file).write_bytes(data.encode())
