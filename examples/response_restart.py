"""Compare the first interrupted bank reply with an independent service calendar."""
import argparse
from collections import Counter
from itertools import product
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT/'tests')]
from examples.panel_restart import DEMO, EXE, SIGNED, command, encode, grant, offers, require
from verify.return_path import reservation, audit
from test_replace import calendar
from test_stream import sample

DEFAULT = '10000000'


def arguments(width, reply, latency, policy, cut, exe=EXE, mode='elastic'):
    args = command(width, ('10',reply), DEMO, (), 0, exe)
    for key, value in [('--return-path',policy), ('--latency',','.join(map(str,latency))),
                       ('--response',mode)]:
        args[args.index(key)+1] = value
    return args+['--response-reset',str(cut)]


def idle(t, phase, generation):
    return dict(sample(t,phase),generation=generation,pending=0,visible=-1)


def plan(job, width, reply, latency, policy, cut, mode, ports=('10','001','01')):
    """Generate both launches, all grants, response holds and result writes from operands."""
    read_mask,write_mask,commit_mask = ports
    pins = read_mask,reply
    issue = grant(width,pins,DEMO,job,0)
    rows = []
    for generation, reset in enumerate((0,cut)):
        rows.append(idle(reset,'reset',generation))
        for t, phase, _, _, _, valid, _, read, ready in offers(width,pins,DEMO,job,reset):
            if valid:
                break
            row = idle(t,phase,generation+1)
            if read is not None:
                row['sample_read'] = bool(read)
            if ready is not None:
                row['sample_ready'] = bool(ready)
            rows.append(row)
        origin = len(rows)
        # A stale packet can return while the retry gate is still sampling.
        old = reservation(dict(policy=policy,latency=latency),reply,
                          issue if generation else -1,reset+1,origin=origin)
        c, _, body = calendar(job,origin,generation+1,2,'snake',2,width,0,0,read_mask,write_mask,commit_mask,
                              banks=4,copy_width=2,response=mode,response_ready=reply,link=old)
        rows.extend(body)
        if generation==0:
            take = next(e['cycle'] for e in body if e.get('response',{}).get('ready'))
            require(issue<cut<=take, ('cut outside response window',issue,cut,take))
            rows = rows[:cut]
    lanes = [[g[0],g[3]] for g in rows[issue]['grants']]
    for row in rows[cut+1:]:
        when = row['cycle']-origin
        if old['due']<=when<=old['release'] and 'response' not in row:
            row['stale'] = dict(issued=issue,ready=when==old['release'],lanes=lanes)
    return rows,c,issue


def check(result, job, width, reply, latency, policy, cut, mode='elastic'):
    expected,c,issue = plan(job,width,reply,latency,policy,cut,mode)
    trace = result['trace']
    require(len(trace)==len(expected), ('length',len(trace),len(expected)))
    for t,(row,want) in enumerate(zip(trace,expected)):
        require(row==want, ('clock',t,row,want))
    require(result['response_reset']==cut and result['aborted_issue']==issue,'cancelled grant')
    link = result['return_path']
    require(link['policy']==policy and link['latency']==latency and
            result['responses']['mask']==reply and result['responses']['mode']==mode,'configuration')
    audit(result,result['responses'])
    a,b = job
    left,right = min(2,len(a))*len(b),min(2,len(b[0]))*len(b)
    require(result['panel_resets']==[dict(cycle=cut,generation=1,a_bytes=left,b_bytes=right)]
            and result['discarded_input_bytes']==left+right,'aborted panels')
    reads = sum(len(e['data'])//2 for e in expected if e['ready'] and e['panel'] in ('A','B'))
    require(result['stats']['read_bytes']==reads and result['stats']['resets']==2,'traffic')
    require(result['transaction']==dict(generation=2,commit_ready='01',commit_cycle=len(trace)-1,
            discarded_bytes=0,committed_bytes=4*len(a)*len(b[0])) and result['c']==c,'publication')
    watch = result['input_watch']
    require(not any(watch[k] for k in ('bad_lanes','source_errors','data_errors','lane_errors'))
            and watch['advances']==sum(e['phase']=='mac' for e in expected),'mesh provenance')


def run(width,reply,latency,policy,cut,job=SIGNED,exe=EXE,mode='elastic'):
    args = arguments(width,reply,latency,policy,cut,exe,mode)
    r = json.loads(subprocess.check_output(args,input=encode(*job)*2,text=True,timeout=10))
    check(r,job,width,reply,latency,policy,cut,mode)
    return r


def pattern(width, reply, lag, job=SIGNED):
    issue = grant(width,('10',reply),DEMO,job,0)
    latency = [1]*64
    latency[issue%64] = lag
    return issue,latency


def record(r):
    rows = r['trace']
    link = r['return_path']
    grants = [e['cycle'] for e in rows if 'grants' in e]
    return dict(commit=r['transaction']['commit_cycle'],drop=link['drop'],
                peak=link['peak'],payload=link['payload_bytes'],grants=grants,
                mac=next(e['cycle'] for e in rows if e['phase']=='mac'),
                stale=[e['cycle'] for e in rows if 'stale' in e],
                live=[e['cycle'] for e in rows if e.get('response',{}).get('ready')])


def compare(lag,period=64,exe=EXE):
    issue,latency = pattern(4,DEFAULT,lag)
    return {p:record(run(4,DEFAULT,latency[:period],p,issue+1,exe=exe))
            for p in ('drain','tagged')}


def sweep(exe=EXE):
    results = {}
    for period in (62,64):
        pairs = [compare(lag,period,exe) for lag in range(1,65)]
        results[str(period)] = pairs
        counts = Counter()
        for pair in pairs:
            diff = pair['tagged']['commit']-pair['drain']['commit']
            counts['earlier' if diff<0 else 'later' if diff else 'tied'] += 1
        print('period',period,'tagged',dict(counts))
    cases = 0
    for width,reply,lag in product((1,2,4),('00101',DEFAULT,'1'),(1,3,16,24,48)):
        issue,latency = pattern(width,reply,lag)
        due = issue+lag
        take = next(t for t in range(due,due+len(reply)) if reply[t%len(reply)]=='1')
        for cut in range(issue+1,take+1):
            for policy in ('drain','tagged'):
                run(width,reply,latency,policy,cut,exe=exe)
                cases += 1
    print(cases,'response window runs matched the calendar')
    return results


def figure(data):
    """Render the same two sweeps on one linear scale for Markdown readers."""
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 960 524" role="img">',
           '<title>Commit clocks saved by tagged returns versus draining</title>',
           '<desc>At period 64 tagging loses 24 clocks at latency 24 and saves 88 at latency 48. At period 62 it never loses in this sweep.</desc>',
           '<rect width="960" height="524" rx="16" fill="#102835"/>',
           '<g font-family="sans-serif" fill="#ecf7f9" font-size="16">',
           '<text x="40" y="44" font-size="25" font-weight="bold">How many clocks does tagging save?</text>',
           '<text x="40" y="75" fill="#bdd0d7">Drain commit − tagged commit  /  Synthetic 3 × 3 product  /  Reset at 16</text>']
    def x(t):
        return 88+13*(t-1)
    def y(d):
        return 308-2*d
    for step in (96,64,32,0,-32,-64):
        color = '#b2c8ca' if not step else '#365362'
        svg.append(f'<path stroke="{color}" d="M80 {y(step)}h838"/>')
        svg.append(f'<text x="64" y="{y(step)+5}" text-anchor="end">{step}</text>')
    for t in (1,8,16,24,32,40,48,56,64):
        svg.append(f'<text x="{x(t)}" y="461" text-anchor="middle">{t}</text>')
    for t, pair in enumerate(data['64'],1):
        d = pair['drain']['commit']-pair['tagged']['commit']
        color = '#65debf' if d>0 else '#ff956d' if d<0 else '#a9bcc8'
        svg.append(f'<rect x="{x(t)-5}" y="{min(y(d),308)}" width="10" height="{max(2,2*abs(d))}" fill="{color}"/>')
    path = ' '.join(f'{x(i)},{y(p["drain"]["commit"]-p["tagged"]["commit"])}'
                    for i,p in enumerate(data['62'],1))
    svg.append(f'<polyline fill="none" stroke="#fff5be" stroke-width="3" points="{path}"/>')
    svg.extend(['<text x="88" y="500">Slow latency (clocks)</text>',
                '<text x="391" y="500" fill="#65debf">64 · earlier</text>',
                '<text x="523" y="500" fill="#ff956d">64 · later</text>',
                '<path d="M665 494h31" stroke="#fff5be" stroke-width="3"/>',
                '<text x="706" y="500" fill="#fff5be">62-clock period</text>',
                '</g></svg>'])
    return '\n'.join(svg)+'\n'


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--exe',default=EXE)
    parser.add_argument('--lag',type=int,choices=range(1,65),metavar='1..64')
    parser.add_argument('--period',type=int,choices=(62,64),default=64)
    parser.add_argument('--check-demo',action='store_true')
    args = parser.parse_args()
    if args.lag:
        if args.check_demo:
            parser.error('demo check requires the full sweep')
        print(json.dumps(compare(args.lag,args.period,args.exe),indent=2))
    else:
        data = sweep(args.exe)
        if args.check_demo:
            page = (ROOT/'response-restart.html').read_text()
            embedded = page.split('id="records">',1)[1].split('</script>',1)[0]
            require(json.loads(embedded)==data,'stale response replay')
            require((ROOT/'examples/response-restart.svg').read_text()==figure(data),'stale figure')
            print('128 paired traces matched the demo and chart')
