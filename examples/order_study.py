"""Exhaust all routes and all read delays, including the same delay on two routes."""
import csv
from itertools import permutations, product
import io
import json
import subprocess

from bounds import Scheduler, bound, suffix
from minimax import solve
from sizing import size_for


def outputs(binary,stimulus):
    job = stimulus(3,2,3)
    model = Scheduler(3,2,3,size=2,cache=4,bandwidth=3,stage=5,stalls=1)
    table = {}
    csvfile = io.StringIO()
    out = csv.writer(csvfile,lineterminator='\n')
    out.writerow(['order','budget','zero_wait','worst','admissible','at_worst','read_waits'])
    scripts = list(product(range(3),repeat=6))
    for path in permutations(range(4)):
        key = ''.join(map(str,path))
        raw = subprocess.check_output([binary.parent/'waits','--path'],text=True,
                                      input='3 2 3 2 4 3 5 1 2 0 '+ ' '.join(map(str,path))+'\n')
        cycles = list(map(int,raw.split()))
        by_script = dict(zip(scripts,cycles,strict=True))
        table[key] = [cycles[0],''.join(format(v-cycles[0],'x') for v in cycles)]
        for budget in range(13):
            result = bound(model,path,2,0,budget)
            allowed = [v for script,v in by_script.items() if sum(script)<=budget]
            waits = tuple(result['read_waits'])
            if result['maximum'] != max(allowed) or by_script[waits] != max(allowed):
                raise ValueError('placement mismatch')
            out.writerow([key,budget,cycles[0],max(allowed),len(allowed),
                          allowed.count(max(allowed)),' '.join(map(str,waits))])
            if budget==8 and key in ('3102','1023'):
                replay = job+suffix(result)
                cli = [binary,'--size','2','--cache','4','--bandwidth','3','--stage','5',
                       '--stalls','1','--resume','1','--delays','1','--path',','.join(key)]
                run = json.loads(subprocess.check_output(cli,input=replay,text=True))
                if run['stats']['cycles'] != max(allowed) or run['stats']['blocked'] != 8:
                    raise ValueError('example does not replay')
                yield 'order-'+key+'.txt',replay
    for budget in range(13):
        answer = solve(model,2,0,budget)['selected']
        expected = min((max(base+int(c,16) for c,s in zip(values,scripts) if sum(s)<=budget),
                        base,key) for key,(base,values) in table.items())
        if (answer['maximum'],answer['baseline'],''.join(map(str,answer['path']))) != expected:
            raise ValueError('optimizer disagrees with compiled sweep')
    yield 'orders.csv',csvfile.getvalue()
    # Deduplicate identical response curves across routes and capacities.
    curves,lookup = [],[]
    for stage in range(9):
        ids = {}
        for key in table:
            if stage == 5:
                curve = table[key]
            else:
                args = f'3 2 3 2 4 3 {stage} 1 2 0 '+ ' '.join(key)+'\n'
                data = subprocess.check_output([binary.parent/'waits','--path'],input=args,text=True)
                values = list(map(int,data.split()))
                curve = [values[0],''.join(format(v-values[0],'x') for v in values)]
            if curve not in curves:
                curves.append(curve)
            ids[key] = curves.index(curve)
        lookup.append(ids)
    model = Scheduler(3,2,3,size=2,cache=4,bandwidth=3,stage=8,stalls=1)
    limits = io.StringIO()
    writer = csv.writer(limits,lineterminator='\n')
    writer.writerow(['budget','deadline','minimum_bytes','order','worst','previous_worst'])
    for budget in range(13):
        for deadline in range(30,46):
            result = size_for(model,2,0,budget,deadline)
            first,miss = result['first'],result['last_miss']
            row = [first['stage'],' '.join(map(str,first['path'])),first['maximum']] if first else ['']*3
            writer.writerow([budget,deadline,*row,miss['maximum'] if miss else ''])
    yield 'sizing.csv',limits.getvalue()
    payload = dict(curves=curves,lookup=lookup)
    yield 'orders.js','const db = '+json.dumps(payload,separators=(',',':'))+';\n'
