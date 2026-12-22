"""Measure address reuse on one signed dot product with two outstanding reads."""
import argparse
import csv
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0,str(ROOT))
from examples.series_study import flags
from examples.wire_study import build_fault
from verify import recycle, residency, stores
from verify.edges import require

K = 32
A = [(37*i)%256-128 for i in range(K)]
B = [127-(19*i)%256 for i in range(K)]
RAW = (f'1 {K} 1\n'+' '.join(map(str,A))+'\n'+'\n'.join(map(str,B))+'\n')*2
DELAYS = ((1,), (4,1,3,2), (8,2))
MASKS = ('1','1001','11000')
BOUNDS = (1,2,3,4,7,8,12,16,32,64)


def args(bound,bits,delay,mask):
    a = flags(1,9)
    for key,v in [('--reset-list','0'),('--latency',','.join(map(str,delay))),
                  ('--response-ready',mask)]:
        a[a.index(key)+1] = v
    a += ['--wire','1']
    if bound:
        a += ['--lifetime',str(bound),'--sequence-bits',str(bits)]
    return a


def predict(bound,bits,delay,mask):
    """Build the bus schedule solely from the workload and timing parameters."""
    t = 1+2*(K//4)  # Reset, then two panels of four bytes per clock.
    owners = [None,None]
    history = [[],[]]
    sent = []
    memory = []
    received = set()
    collected = 0
    log = []
    states = 2**bits

    def emit(action,i):
        slot,seq = sent[i]
        lanes = [] if action in ('issue','collect') else [[0,A[i]],[1,B[i]]]
        log.append([t,action,0,slot,*([seq] if bound else []),lanes])

    while collected<K:
        require(t<10000,'reference failed to terminate')
        if memory and min(memory)[0]<=t:
            item = min(memory)
            i = item[1]
            if mask[t%len(mask)]=='1':
                emit('take',i)
                memory.remove(item)
                received.add(i)
                history[sent[i][0]].append(t)
            else:
                emit('hold',i)
        if collected in received:
            emit('collect',collected)
            owners[sent[collected][0]] = None
            collected += 1
        if len(sent)<K:
            for slot,h in enumerate(history):
                # Compare against the Nth previous transfer, without a deadline table.
                if owners[slot] is not None or (len(h)>=states and t-h[-states]<bound):
                    continue
                owners[slot] = i = len(sent)
                sent.append((slot,len(h)%states))
                emit('issue',i)
                memory.append((t+delay[t%len(delay)],i))
                break
        t += 1
    return log,t+1  # One store followed by commit.


def measure(exe,bound,bits,delay,mask):
    run = json.loads(subprocess.check_output([exe,*args(bound,bits,delay,mask)],
                                            input=RAW,text=True,timeout=10))
    events,end = predict(bound,bits,delay,mask)
    require(run['wire']==events and run['transaction']['commit_cycle']==end,
            f'wrong schedule for {bound}, {bits}, {delay}, {mask}')
    jobs = stores.jobs_from(RAW,2)
    require(not residency.check(run,jobs)['mismatches'],'wrong PE operands')
    recycle.check(run)
    report = stores.audit(run,jobs)
    require(not any(report[k] for k in ('first_store','visible_errors','snapshot_drift')),
            'store mismatch')
    require(run['c']==[[sum(x*y for x,y in zip(A,B))]],'wrong dot product')
    return run


def trials(binary):
    """Use the same isolated substitution as the original reply experiment."""
    with tempfile.TemporaryDirectory() as tmp:
        fault = build_fault(Path(tmp))
        for bound,bits in [(0,0),(4,0),(4,1),(4,2)]:
            run = measure(binary,bound,bits,(1,),'1')
            replies = [e for e in run['wire'] if e[1]=='take']
            first = replies[0]
            for j,e in enumerate(replies[1:],1):
                age = e[0]-first[0]
                if age>5:
                    break
                proc = subprocess.run([fault,*args(bound,bits,(1,),'1')],input=RAW,text=True,
                                      timeout=10,capture_output=True,
                                      env=dict(os.environ,SAVE_EDGE=str(first[0]),REPLAY_EDGE=str(e[0])))
                if e[2:-1]!=first[2:-1]:
                    reason = 'reply to free slot' if first[3]!=e[3] else 'wrong reply sequence'
                    require(proc.returncode==1 and not proc.stdout and reason in proc.stderr,
                            'missing receiver rejection')
                    result = None
                else:
                    require(age>bound,'in-window alias')
                    bad = json.loads(proc.stdout)
                    result = bad['c'][0][0]
                    require(result==run['c'][0][0]+A[0]*B[0]-A[j]*B[j] and result!=run['c'][0][0],
                            'wrong alias result')
                    try:
                        recycle.check(bad)
                    except ValueError as err:
                        require(f'wire mismatch at clock {e[0]}:' in str(err),str(err))
                    else:
                        raise AssertionError('observer missed alias')
                    reason = 'wrong result'
                yield [bound,bits,first[0],e[0],age,reason,result]


def wait_sum(run):
    # Every A byte is unique in this workload. Match independent of slot reuse.
    arrival = {e[-1][0][1]:e[0] for e in run['wire'] if e[1]=='take'}
    collected = [e[0] for e in run['wire'] if e[1]=='collect']
    require(len(arrival)==len(collected)==K,'incomplete packet history')
    return sum(collected[i]-arrival[x] for i,x in enumerate(A))


def outputs(binary):
    out = io.StringIO()
    table = csv.writer(out,lineterminator='\n')
    table.writerow(['latency','ready','lifetime','sequence_bits','deadline_entries',
                    'baseline_clocks','clocks','additional_clocks','baseline_buffer_clocks','buffer_clocks'])
    records = []
    for delay in DELAYS:
        for mask in MASKS:
            base = measure(binary,0,0,delay,mask)
            ref = base['stats']['cycles']
            for bound in BOUNDS:
                for bits in range(4):
                    run = measure(binary,bound,bits,delay,mask)
                    cycles = run['stats']['cycles']
                    row = [','.join(map(str,delay)),mask,bound,bits,2<<bits,ref,cycles,cycles-ref,
                           wait_sum(base),wait_sum(run)]
                    table.writerow(row)
                    records.append(row)
    yield 'guard.txt',RAW
    yield 'guard.csv',out.getvalue()
    faults = list(trials(binary))
    require(all(any(r[:2]==[4,bits] and r[4:6]==[5,'wrong result'] for r in faults)
                for bits in range(3)),'missing boundary witness')
    out = io.StringIO()
    table = csv.writer(out,lineterminator='\n')
    table.writerow(['lifetime','sequence_bits','saved','target','age','outcome','result'])
    table.writerows(faults)
    yield 'guard-faults.csv',out.getvalue()
    data = json.dumps(dict(rows=records,faults=faults),separators=(',',':'))
    yield '../guard.html',(HERE/'guard.template').read_text().replace('GUARD_DATA',data)


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--check',action='store_true')
    options = parser.parse_args()
    for name,text in outputs(ROOT/'build/arrayscope'):
        path = HERE/name
        if options.check:
            require(path.read_bytes()==text.encode(),f'{name} differs')
            print('Verified',name)
        else:
            path.write_bytes(text.encode())
