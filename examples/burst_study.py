"""Check arbitration against a periodic service oracle and export offline data."""
import argparse
import csv
import io
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0,str(ROOT))
from examples.guard_study import args, RAW, A, B
from verify import recycle, residency, stores
from verify.edges import require


def trial(binary,period,count,policy):
    require(1<=period<=16 and 2<=count<=16 and policy in ('batch','alternate','slack'),
            'expected period 1..16, copies 2..16, batch, alternate or slack')
    mask = ''.join('1' if i==18%period else '0' for i in range(period))
    case = args(16,3,(1,),mask) + ['--echo','1','--echo-delay','1',
                                  '--echo-count',str(count),'--echo-policy',policy]
    p = subprocess.run([binary,*case],input=RAW,text=True,capture_output=True,timeout=15)
    # The first reply transfers at 18. There is always an original due
    # between copies in this workload, and service starts one edge after
    # the previous transfer. Predict each deadline before reading the trace.
    # Count the spare service opportunities before the last allowed
    # presentation. The slack policy spends at most one after each copy.
    spare = max(0,15//period-(count-1))
    yields = {'batch':0,'alternate':count-1,'slack':spare}[policy]
    ages = [1+(j+min(j,yields))*period for j in range(count)]
    missed = next((j for j,age in enumerate(ages,1) if age>16),None)
    prefix = [period,count,policy]
    if missed:
        require(p.returncode==2 and not p.stdout and
                'echo first offer exceeds lifetime' in p.stderr,'expected deadline rejection')
        return prefix+['late',missed,ages[missed-1],None,None,None,None],None
    require(p.returncode==0,p.stderr)
    run = json.loads(p.stdout)
    jobs = stores.jobs_from(RAW,2)
    recycle.check(run)
    require(not residency.check(run,jobs)['mismatches'],'wrong PE input')
    audit = stores.audit(run,jobs)
    require(not any(audit[k] for k in ('first_store','visible_errors','snapshot_drift')),
            'store mismatch')
    require(run['c']==[[-77568]],'wrong product')
    windows = [[18+age,17+age+period] for age in ages]
    require(run['echo']['windows']==windows,'wrong copy offers')
    wire = run['wire']
    due = [t+1 for t,action,*_ in wire if action=='issue']
    takes = [t for t,action,*_ in wire if action=='take']
    payloads = [e[-1] for e in wire if e[1]=='take']
    require(payloads==[[[0,a],[1,b]] for a,b in zip(A,B)],'originals reordered')
    waits = [t-d for t,d in zip(takes,due)]
    require(len(waits)==32 and min(waits)>=0 and max(waits)==run['echo']['max_wait'],
            'incorrect original wait')
    # One character per opportunity including any idle address-reuse bubble.
    service = {t:'R' if action=='take' else 'C' for t,action,*_ in wire
               if action in ('take','discard')}
    line = ''.join(service.get(t,'-') for t in range(18,takes[-1]+1,period))
    require(line.count('C')==count and line.count('R')==32 and
            takes[-1]+3==run['stats']['cycles'],'wrong completion')
    return prefix+['ok',None,ages[-1],max(waits),run['stats']['cycles'],
                   waits.index(max(waits))+1,line],run


def outputs(binary):
    rows = [trial(binary,p,n,policy)[0] for p in range(1,17) for n in range(2,17)
            for policy in ('batch','alternate','slack')]
    out = io.StringIO()
    table = csv.writer(out,lineterminator='\n')
    table.writerow(['period','copies','policy','status','first_missed_copy','offer_age',
                    'max_wait','clocks','first_peak_read','opportunities'])
    table.writerows(rows)
    yield 'burst.csv',out.getvalue()
    yield '../burst.html',(HERE/'burst.template').read_text().replace(
        'BURST_DATA',json.dumps(rows,separators=(',',':')))


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--check',action='store_true')
    mode.add_argument('--capture',nargs=3,metavar=('PERIOD','COPIES','POLICY'))
    opts = parser.parse_args()
    exe = ROOT/'build/arrayscope'
    if opts.capture:
        p,n,policy = opts.capture
        try:
            row,run = trial(exe,int(p),int(n),policy)
        except ValueError as err:
            parser.error(str(err))
        if run is None:
            parser.error(f'copy {row[4]} would first appear at age {row[5]} (limit 16)')
        print(json.dumps(run))
    else:
        for name,content in outputs(exe):
            path = HERE/name
            if opts.check:
                require(path.read_bytes()==content.encode(),f'{name} differs')
                print('Verified',name)
            else:
                path.write_bytes(content.encode())
