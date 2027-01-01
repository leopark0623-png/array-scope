"""Replay an actual packed schedule table through a clocked byte port."""
from collections import Counter
from pathlib import Path
import subprocess

from phase_profile import BASE, mask, run, summary, sweep, train
from phase_error import neighborhood, rotate
from phase_guard import pack
from test_model import encode, matmul

EXE = Path(__file__).resolve().parents[1]/'build'/'slot-rom'


def fixture():
    jobs = sweep()
    base = run(jobs,dict.fromkeys(jobs,BASE))
    profiles,tables = train(jobs,base)
    _,table = neighborhood(jobs,base,tables[2])
    return jobs,base,profiles,table


def request(job):
    return (f"{job['read']} {job['write']} {job['reader_ready']} {job['reader_start']} 00100000\n"
            +encode(job['a'],job['b'])+encode(*job['update'])+encode(*job['replacement']))


def messages(image, count, queries):
    blocks = [f'{len(queries)} {count} {len(image)}\n', ' '.join(map(str,image))+'\n']
    for job,index,latency,mode in queries:
        blocks.extend([f'{index} {latency} {int(mode)}\n',request(job),
                       job.get('later',job['read'])+'\n'])
    return ''.join(blocks)


def access(image, index):
    """Compute the addresses independently by numbering bits in the file."""
    width = (image[0]-1).bit_length()
    first = (1+4*image[0])*8+width*index
    bits = range(first, first+width)
    code = sum(((image[b//8]>>(b%8))&1)<<j for j,b in enumerate(bits))
    return sorted({b//8 for b in bits})+[1+4*code+k for k in range(4)]


def replay(jobs, table, latency=1, mode=0, error=0):
    keys = sorted(table)
    codes = {k:i for i,k in enumerate(keys)}
    image = pack(mask(table[k]) for k in keys)
    queries = [(j,codes[rotate(k[:2],error)],latency,mode) for k,j in jobs.items()]
    lines = subprocess.check_output([EXE,'--edges'],input=messages(image,len(keys),queries),
                                    text=True).splitlines()
    if len(lines)!=len(jobs):
        raise AssertionError('incomplete replay')
    rows,meta = {},{}
    for key,(job,index,_,_),line in zip(jobs,queries,lines):
        ready,decision,fallback,word,n,*data = map(int,line.split())
        row = tuple(data[2*n:2*n+11])
        inputs = [(job['a'],job['b']),job['update'],job['replacement']]
        words = [v for pair in inputs+inputs[:1] for r in matmul(*pair) for v in r]
        if row[4]!=0 or data[2*n+11:]!=words:
            raise AssertionError(('owner or product',key))
        path = access(image,index)
        # Request completion uses only slots before the first armed edge.
        # Model a paused byte transfer by taking every Lth available slot.
        free = range(decision)
        if mode==2:
            a,b = job['read'],job['write']
            free = [t for t in free if a[t%len(a)]==b[t%len(b)]=='0']
        done = list(free[latency-1::latency][:len(path)])
        late = len(done)<len(path)
        elapsed = -1 if late else done[-1]+1
        schedule = BASE if late else table[keys[index]]
        if (decision!=row[6]+2 or ready!=elapsed
                or late!=fallback or (mode==1 and late)
                or word!=sum(1<<i for i in schedule)
                or data[:n]!=path[:len(done)] or data[n:2*n]!=done):
            raise AssertionError(('ROM mismatch',key,line,path))
        rows[key] = row
        meta[key] = (elapsed,decision,late,n)
    return rows,meta


def compare(jobs,base,profiles,table):
    results = {}
    for name,latency,mode in [('serial',1,1),('parallel',1,0),('shared',1,2),('slow',64,0)]:
        rows,meta = replay(jobs,table,latency,mode)
        for k,r in rows.items():
            elapsed,_,late,_ = meta[k]
            if mode==1:
                phase = k[1]
                period = len(jobs[k]['read'])
                if r[5]!=elapsed+(phase-elapsed)%period:
                    raise AssertionError(('wrong launch phase',k))
            else:
                expected = base[k][:3] if late else profiles[k].project(mask(table[k[:2]]))
                if r[:3]!=expected or r[3:]!=base[k][3:]:
                    raise AssertionError(('changed service',k))
        results[name] = rows,meta
    return results


def holdout(jobs, table, shift):
    """Change the operand phase at the boundary after the first job."""
    changed = {}
    for k,j in jobs.items():
        if k[0]<=12:
            n = len(j['read'])
            phase = (k[1]+shift)%n
            changed[k] = dict(j,later='0'*phase+'1'+'0'*(n-phase-1))
    baseline,_ = replay(changed,dict.fromkeys(table,BASE),mode=0)
    actual,meta = replay(changed,table,mode=2)
    return changed,baseline,actual,meta


if __name__=='__main__':
    jobs,base,profiles,table = fixture()
    for name,(rows,meta) in compare(jobs,base,profiles,table).items():
        print(name, 'total, min, max, faster, tied, slower',next(summary((base,rows))))
        print('Completed bytes',sorted(Counter(v[3] for v in meta.values()).items()),
              'fallback',sum(v[2] for v in meta.values()))
        k = max(rows,key=lambda k:rows[k][2]-base[k][2])
        print('Worst',k,meta[k],base[k],rows[k])
    for shift in (-1,1):
        changed,ref,actual,_ = holdout(jobs,table,shift)
        key = max(changed,key=lambda k:actual[k][2]-ref[k][2])
        print('Successor shift',shift,next(summary((ref,actual))),key,ref[key],actual[key])
