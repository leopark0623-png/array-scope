"""Run controlled event and arithmetic omissions in a temporary C++ mesh."""
import argparse
from contextlib import contextmanager
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.mutations import replace_once
from verify import edges, pins, replay, mac_events, sum_moments
from verify.edges import require

HERE = ROOT/'examples'


@contextmanager
def injected(driver='mac_loss.cpp'):
    with TemporaryDirectory() as folder:
        tmp = Path(folder)
        for name in ('model.hpp','mesh_phase.hpp','mesh_taps.hpp','mac_events.hpp','sum_moments.hpp',
                     'compact.hpp'):
            text = (ROOT/'src'/name).read_text()
            if name=='model.hpp':
                original = 'pe.sum += pe.east.value * pe.south.value;'
                text = replace_once(text,original,'''if (omit.at(z)) {
                    if (!sum_only) continue;
                } else '''+original)
            (tmp/name).write_text(text)
        (tmp/'trial.cpp').write_bytes((ROOT/'tests'/driver).read_bytes())
        exe = tmp/'trial'
        subprocess.run([*shlex.split(os.environ.get('CXX','c++')),'-std=c++17','-O2',
                        '-Wall','-Wextra','-Wpedantic',str(tmp/'trial.cpp'),'-o',str(exe)],
                       check=True,timeout=90)
        yield exe


def jobs():
    for name,p,h,w,k in [('outer',3,3,3,1),('zeros',3,3,3,1),('alias',2,2,2,3),
                         ('clipped',8,5,4,3),('deep',3,3,3,9),('wide',16,16,16,1),
                         ('dense',16,16,16,16)]:
        values = [-128,0,127,3,-4,0,2]
        a = [[values[(r+2*q)%7] for q in range(k)] for r in range(h)]
        b = [[values[(3*q+c+2)%7] for c in range(w)] for q in range(k)]
        if name=='outer':
            a,b = [[1],[2],[3]],[[4,-5,6]]
        if name in ('zeros','alias'):
            a,b = [[0]*k for _ in range(h)],[[0]*w for _ in range(k)]
        mask = ''.join(('00' if i%5==2 else '')+'1' for i in range(h+w+k-2))+'0'
        if name in ('outer','zeros'):
            mask = '111011'
        yield name,dict(size=p,epochs=[dict(a=a,b=b,enable=mask)])


def observers(p,h,w,k):
    # Independent set form of the two layouts. Count the corner just once.
    corner = (h-1)*p+w-1
    fixed = {r*p+c for r in range(1,h) for c in range(1,w)
             if (r-max(1,r+c-p+1))%2}
    planned = {corner}
    for d in range(max(h,w)+k-1,h+w-2,k):
        options = {r*p+(d-r) for r in (h-2,h-1)}
        selected = fixed & options
        require(len(selected)==1,'bad tap pair')
        planned.update(selected)
    return planned,fixed | {corner}


def measure(exe,name,case):
    p = case['size']
    e, = case['epochs']
    a,b,mask = e['a'],e['b'],e['enable']
    h,k,w = len(a),len(b),len(b[0])
    raw = ' '.join(map(str,[p,h,k,w,*sum(a,[]),*sum(b,[]),mask]))+'\n'
    output = subprocess.check_output([exe],input=raw,text=True,timeout=60)
    source = pins.vectors(case)
    require(replay.drive(p,source)==pins.verify_boundary(case,source),'clean replay mismatch')
    reference = subprocess.check_output([ROOT/'build/replay',str(p),'--commits'],
                                        input=source,text=True,timeout=20)
    require(not mac_events.compare(case,reference)['first'],'clean event disagreement')
    base = [int(x,16) for x in reference.splitlines()]
    moments = subprocess.check_output([ROOT/'build/replay',str(p),'--moments'],
                                      input=source,text=True,timeout=20)
    require(not sum_moments.compare(case,moments)['first'],'clean arithmetic disagreement')
    baseline = [list(map(int,x.split())) for x in moments.splitlines()]
    advances = [t for t,c in enumerate(mask,1) if c=='1']
    planned,fixed = observers(p,h,w,k)
    counts = dict(cases=0,zero=0,planned=0,fixed=0,signature=0,untapped=0,masked=0,
                  fixedUntapped=0,fixedMasked=0,neighbor=0,next=0,retire=0,sumChanges=0)
    seen,records,collisions = set(),[],[]
    expected = None
    trace = None
    last = 0
    for line in output.splitlines():
        kind,clock,*fields = line.split()
        t = int(clock)
        if kind=='base':
            require(t==last+1 and list(map(int,fields))==[base[t],*baseline[t]],'baseline clock drift')
            last = t
            s = mask[:t].count('1')
            expected = mac_events.active(p,h,w,k,s) if mask[t-1]=='1' else {}
            continue
        if kind=='trace':
            require(trace is None and t==5 and name in ('zeros','outer'),'wrong fixture')
            trace = list(map(int,fields))
            require(len(trace)==len(base) and [i for i,x in enumerate(trace) if x!=base[i]]==[5]
                    and trace[5]^base[5]==261,'unexpected complete capture')
            continue
        require(t==last and kind in ('mac','sum') and len(fields)==11,'bad trial')
        index,n,plan,wide,observed = map(int,fields[:5])
        toggles,total,guard,stop = fields[5:9]
        label = (kind,t,index,n)
        require(label not in seen,'duplicate injection')
        seen.add(label)
        targets = set(range(index,index+n))
        require(targets<=expected.keys() and len(toggles)==p*p and set(toggles)<=set('01'),
                'invalid event bitmap')
        lost = targets if kind=='mac' else set()
        actual = {i for i,x in enumerate(toggles) if x=='1'}
        require(actual==expected.keys()-lost and mac_events.signature(actual)==observed,
                'per-cell event mismatch')
        incoming = s<k+max(h,w)
        require(plan==int(incoming or bool(planned & actual)) and
                wide==int(incoming or bool(fixed & actual)), 'OR signal mismatch')
        r,c = divmod(index,p)
        q = expected[index]
        product = a[r][q]*b[q][c]
        require(int(total)==sum(a[r][j]*b[j][c] for j in range(q)), 'prefix mismatch')
        sums = list(map(int,fields[9:]))
        difference = sum_moments.explain(p,e,'1',s,baseline[t],sums)
        if n==1 and product:
            require(difference and difference['residual']==[product,index*product] and
                    (difference.get('row'),difference.get('col'),difference.get('term'))==(r,c,q),
                    'wrong arithmetic diagnosis')
        else:
            # All simultaneous trials in this sweep use the all-zero job.
            require(sums==baseline[t], 'unexpected arithmetic discrepancy')
        later = any(expected[i]<k-1 for i in lost)
        reason = 'next' if later else 'retire' if lost else 'none'
        when = advances[s] if later else len(mask)+1 if lost else 0
        require(guard==reason and int(stop)==when, 'wrong production guard')
        issue = mac_events.explain(p,expected,observed)
        if n>1:
            require(name=='alias' and t==advances[2] and kind=='mac' and index==0,
                    'unexpected multiple fault')
            collisions.append([n,observed,issue])
        elif kind=='sum':
            require(issue is None and plan==wide==1,'sum fault changed event trace')
            counts['sumChanges'] += int(product!=0)
        else:
            require(issue and (issue.get('row'),issue.get('col'),issue.get('term'))==(r,c,q),
                    'wrong fault location')
            counts['cases'] += 1
            counts['zero'] += product==0
            counts['planned'] += not plan
            counts['fixed'] += not wide
            counts['signature'] += 1
            counts['untapped'] += index not in planned
            counts['masked'] += index in planned and plan==1
            counts['fixedUntapped'] += index not in fixed
            counts['fixedMasked'] += index in fixed and wide==1
            counts['neighbor'] += index in fixed and wide==1 and not incoming
            counts[guard] += 1
            if p<=8:
                records.append(dict(t=t,s=s,r=r,c=c,q=q,x=a[r][q],y=b[q][c],prior=int(total),
                                    plan=plan,fixed=wide,selected=index in planned,monitored=index in fixed,
                                    incoming=incoming,other=len(fixed & actual),
                                    active=len(expected),expected=base[t],observed=observed,
                                    guard=guard,stop=when))
    require(last==len(mask) and counts['cases']==h*w*k and
            len(seen)==2*h*w*k+len(collisions) and
            counts['sumChanges']==counts['cases']-counts['zero'],'incomplete sweep')
    if name=='alias':
        require([x[0] for x in collisions]==[2,3,4] and
                'row' not in collisions[0][2] and collisions[1][2]['row']==1 and
                collisions[1][2]['col']==1 and collisions[2][2] is None,'collision drift')
    return dict(name=name,p=p,h=h,w=w,k=k,counts=counts,records=records,
                collisions=collisions),source,trace


def cancellation(exe):
    case = dict(size=4,epochs=[dict(a=[[1]*4],b=[[0,0,0,-1],[0,0,1,0],[0,-2,0,0],[1,0,0,0]],
                                    enable='110110111')])
    source = pins.vectors(case)
    events = subprocess.check_output([ROOT/'build/replay','4','--commits'],input=source,text=True)
    require(not mac_events.compare(case,events)['first'],'wrong clean events')
    words = [int(line,16) for line in events.splitlines()]
    output = subprocess.check_output([exe,'--cancellation'],text=True,timeout=10)
    traces = {bits:[] for bits in (0,2,9,7,15)}
    for line in output.splitlines():
        bits,word,total,weighted,*values = map(int,line.split())
        t = len(traces[bits])
        require(word==words[t] and len(values)==4,'bad cancellation sample')
        traces[bits].append(dict(values=values,total=total,weighted=weighted,word=word))
    files = {'moment-pins.txt':source}
    data = []
    for bits,rows in traces.items():
        omitted = [i for i in range(4) if bits>>i&1]
        for t,(_,action,step,frame) in enumerate(edges.expected(case)):
            expected = [pe[4] for pe in frame[:4]]
            if step>=4:
                for i in omitted:
                    expected[i]=0
            require(rows[t]['values']==expected and rows[t]['total']==sum(expected)
                    and rows[t]['weighted']==sum(i*x for i,x in enumerate(expected)),
                    'incorrect register or aggregate')
            rows[t].update(action=action,step=step)
        capture = ''.join(f"{x['total']} {x['weighted']}\n" for x in rows)
        result = sum_moments.compare(case,capture)
        issue = result['first']
        require(result['mismatches']==(0 if bits in (0,7) else 5),'wrong mismatch span')
        if issue:
            require(issue['clock']==5 and issue.get('col')=={2:1,9:None,15:3}[bits],
                    'wrong first divergence')
        if bits==9:
            files['moment-pair.txt'] = capture
        data.append(dict(omitted=omitted,rows=rows,issue=issue))
    files['moment-data.js'] = 'const momentStudy='+json.dumps(data,separators=(',',':'))+';\n'
    return files


def study():
    files = {}
    results = []
    with injected() as exe:
        files.update(cancellation(exe))
        for name,case in jobs():
            row,source,trace = measure(exe,name,case)
            results.append(row)
            if name=='zeros':
                # The last product at this PE is missing. Retirement rejects the tile.
                files['mac-loss-pins.txt'] = source
                files['mac-loss-trace.txt'] = ''.join(f'{x:03x}\n' for x in trace)
    totals = {key:sum(x['counts'][key] for x in results) for key in results[0]['counts']}
    print('Single omission sweep',totals)
    files['mac-loss-data.js'] = 'const macStudy='+json.dumps(results,separators=(',',':'))+';\n'
    return files


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--page',type=Path)
    args = parser.parse_args()
    for name,content in study().items():
        require((HERE/name).read_bytes()==content.encode(),'stale '+name)
    if args.page:
        html = (ROOT/'mac-loss.html').read_text()
        for name in ('mac-loss-data.js','moment-data.js','mac-loss.js'):
            html = replace_once(html,'<script src="examples/'+name+'"></script>',
                                '<script>\n'+(HERE/name).read_text()+'</script>')
        with args.page.open('x',encoding='utf8') as f:
            f.write(html)
