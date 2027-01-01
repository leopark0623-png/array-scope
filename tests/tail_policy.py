"""Compare terminal publication with fixed spacing under changing traffic."""
from functools import lru_cache
import subprocess

from slot_rom import EXE, request, matmul, sweep, summary


@lru_cache(None)
def feasible(t, previous, count):
    """Enumerate continuations up to the fixed grid starting at clock 128."""
    if t==128:
        return count==0 and 130-previous<=9
    if t-previous>9 or count>4:
        return False
    for take in (False,True):
        used = count+take
        if t%32==31 and used!=4:
            continue
        if feasible(t+1,t if take else previous,0 if t%32==31 else used):
            return True
    return False


@lru_cache(None)
def optimum(phase, delay):
    """Earliest feasible service. Decisions before the delay are immutable."""
    arm = 32+phase
    fixed = list(range(2,160,8))
    normal = next(t for t in fixed if t>=arm)
    if delay<0 or arm+delay>=normal:
        return normal-32
    prefix = [t for t in fixed if t<arm+delay]
    for candidate in range(arm+delay,normal+1):
        if candidate-prefix[-1]>9:
            continue
        count = 1+sum(t//32==candidate//32 for t in prefix)
        if candidate%32==31:
            if count!=4:
                continue
            count=0
        if feasible(candidate+1,candidate,count):
            return candidate-32
    raise AssertionError('fixed grid was feasible')


def batch(cases, delay):
    blocks = [str(len(cases))+'\n']
    for k,j in cases.items():
        blocks.append(f"{k[0]} {delay}\n"+request(j)+j['later']+'\n')
    out = subprocess.check_output([EXE,'--tail'],text=True,input=''.join(blocks)).splitlines()
    if len(out)!=len(cases):
        raise AssertionError('truncated capture')
    rows = {}
    for (k,j),line in zip(cases.items(),out):
        data = tuple(map(int,line.split()))
        jobs = [(j['a'],j['b']),j['update'],j['replacement']]
        words = tuple(x for pair in jobs+jobs[:1] for row in matmul(*pair) for x in row)
        if data[4]!=0 or data[11:]!=words:
            raise AssertionError(('reader or product',k))
        rows[k] = data[:11]
    return rows


def groups():
    jobs = sweep()
    for boundary,shifts in [(1,(0,)),(1,(-1,1)),(2,(-1,1)),(2,(-2,2))]:
        cases = {}
        for (gap,phase,reader),job in jobs.items():
            n = len(job['read'])
            if shifts!=(0,) and gap>12:
                continue
            for shift in shifts:
                p = (phase+shift)%n
                later = '0'*p+'1'+'0'*(n-p-1)
                cases[boundary,shift,gap,phase,reader] = dict(job,later=later)
        yield cases


def study():
    for cases in groups():
        baseline = batch(cases,-1)
        results = []
        for delay in (0,1,2):
            rows = batch(cases,delay)
            for k,r in rows.items():
                b = baseline[k]
                arm = b[10]+2
                target = arm//32*32+optimum(arm%32,delay)
                if r!=(*b[:2],target,*b[3:]) or r[2]>b[2]:
                    raise AssertionError((k,delay,b,r,target))
            results.append(rows)
        yield cases,baseline,results


if __name__=='__main__':
    for cases,base,results in study():
        print(next(iter(cases))[:2],len(base),list(summary([base]+results)),flush=True)
        for k in [(1,1,6,6,1),max(base,key=lambda k:base[k][2]-results[0][k][2])]:
            if k in base:
                print(k,base[k],[r[k][2] for r in results],flush=True)


def grid():
    lines = subprocess.check_output([EXE,'--tail-grid'],text=True).splitlines()
    if len(lines)!=320:
        raise AssertionError('missing selector traces')
    return lines


def captures():
    # Encode opportunities in the arm frame and the two following frames.
    return [[i-32 for i,v in enumerate(s) if 32<=i<128 and v=='1'] for s in grid()]


def update(write=False):
    from pathlib import Path
    import json
    page = Path(__file__).resolve().parents[1]/'tail.html'
    tag = '<script id="captures" type="application/json">'
    before,rest = page.read_text(encoding='utf8').split(tag)
    old,after = rest.split('</script>',1)
    data = json.dumps(captures(),separators=(',',':'))
    if write:
        page.write_text(before+tag+data+'</script>'+after,encoding='utf8')
    elif data!=old:
        raise AssertionError('stale gate captures')
