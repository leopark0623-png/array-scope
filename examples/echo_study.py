"""One extra memory transfer with an independently predictable ready calendar."""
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
from examples.guard_study import args, RAW, A, B, K
from verify import recycle, residency, stores
from verify.edges import require


def command(period,index):
    if not 1<=period<=64 or index not in (0,1,K):
        raise ValueError('period 1..64, copy 0, 1 or 32')
    mask = ''.join('1' if i==18%period else '0' for i in range(period))
    return args(1,0,(1,),mask)+(['--echo',str(index),'--echo-delay','1'] if index else [])


def capture(binary,period,index):
    run = json.loads(subprocess.check_output([binary,*command(period,index)],
                                            input=RAW,text=True,timeout=15))
    jobs = stores.jobs_from(RAW,2)
    require(not residency.check(run,jobs)['mismatches'],'PE input mismatch')
    recycle.check(run)
    out = stores.audit(run,jobs)
    require(not any(out[k] for k in ('first_store','visible_errors','snapshot_drift')),
            'bad output')
    require(run['c']==[[-77568]],'wrong result')
    # Closed form for this saturated workload. One port opportunity every P
    # clocks, starting at 18. An echo consumes one entire opportunity.
    beats = list(zip(A,B))
    schedule = [('take',i) for i in range(K)]
    if index:
        schedule.insert(index,('discard',index-1))
    want = [(18+j*period,kind,[[0,beats[i][0]],[1,beats[i][1]]])
            for j,(kind,i) in enumerate(schedule)]
    log = run['wire']
    require([(e[0],e[1],e[-1]) for e in log if e[1] in ('take','discard')]==want,
            'wrong service order')
    expected = [t for t,kind,_ in want if kind=='take']
    require([e[0] for e in log if e[1]=='collect']==expected,'wrong collection')
    commit = expected[-1]+2
    quiet = max(commit,want[-1][0])
    require(run['transaction']['commit_cycle']==commit and run['stats']['cycles']==commit+1 and
            run['return_path']['quiet_cycle']==quiet,'wrong completion')
    if index:
        saved = 18+(index-1)*period
        require(run['echo']==dict(index=index,delay=1,saved=saved,offered=saved+1,
                                  discarded=saved+period),'wrong copy interval')
        require([e[0] for e in log if e[1]=='hold-copy']==list(range(saved+1,saved+period)),
                'missing held offer')
    return run


def outputs(binary):
    out = io.StringIO()
    table = csv.writer(out,lineterminator='\n')
    table.writerow(['period','copy_index','first_offer','discard','held_clocks',
                    'clocks_through_commit','extra_clocks','quiet_edge','tail_clocks'])
    rows = []
    for period in range(1,65):
        for index in (0,1,K):
            run = capture(binary,period,index)
            e = run.get('echo',{})
            clocks = run['stats']['cycles']
            quiet = run['return_path']['quiet_cycle']
            if not index:
                baseline = clocks
            row = [period,index,e.get('offered'),e.get('discarded'),
                   sum(x[1]=='hold-copy' for x in run['wire']),clocks,clocks-baseline,
                   quiet,quiet-clocks+1]
            rows.append(row)
            table.writerow(row)
    yield 'echo.csv',out.getvalue()
    yield '../echo.html',(HERE/'echo.template').read_text().replace(
        'ECHO_ROWS',json.dumps(rows,separators=(',',':')))


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--check',action='store_true')
    mode.add_argument('--capture',nargs=2,type=int,metavar=('PERIOD','COPY'))
    options = parser.parse_args()
    exe = ROOT/'build/arrayscope'
    if options.capture:
        print(json.dumps(capture(exe,*options.capture)))
    else:
        for name,text in outputs(exe):
            path = HERE/name
            if options.check:
                require(path.read_bytes()==text.encode(),f'{name} differs')
                print('Verified',name)
            else:
                path.write_bytes(text.encode())
