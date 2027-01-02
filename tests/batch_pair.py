"""Two cold three-product streams share a publication clock."""
import subprocess

from commit_sweep import fixtures
from tail_policy import EXE, matmul, request


def pulse(period, phase):
    return '0'*phase+'1'+'0'*(period-phase-1)


def cases():
    seed = dict(next(fixtures())[1],reader_ready='1',reader_start=0)
    for gap in range(1,9):
        for phase in range(2*gap):
            a = dict(seed,read=pulse(2*gap,phase),write=pulse(gap,0))
            for period in range(1,7):
                for offset in range(period):
                    b = dict(seed,read=pulse(period,offset),write='1',a=[[-128]],b=[[127]])
                    yield (gap,phase,period,offset),(a,b)


def capture(pairs, pause, delay, guard, *, matrix=False, drain=False, work=None, setup=None, lazy=False,
            advance=None, pool=None, late=False, prices=None, phase=None, response=None, windows=None,
            history=None, search=None, prune=False, traces=None, handoff=False):
    if prune and search is None:
        raise ValueError('pruning requires search settings')
    if search is not None and (history is None or len(search)!=3 or any(type(i)!=int for i in search)):
        raise ValueError('search requires history and integer limit, order and fill mode')
    if history is not None and (windows is None or len(history)!=2 or any(type(i)!=int for i in history)):
        raise ValueError('history requires tagged windows and integer capacity and policy')
    if windows is not None and response is None:
        raise ValueError('windows require clocked responses')
    if response is not None and (phase is None or not isinstance(response,str) or
                                 not 1<=len(response)<=64 or '1' not in response or set(response)-set('01')):
        raise ValueError('expected a live response pattern in phase mode')
    if phase is not None and (not late or prices is not None or len(phase)!=2 or
                              any(type(x)!=int for x in phase)):
        raise ValueError('phase mode requires two integers and no prices')
    if prices is not None and (not late or len(prices)!=3 or any(type(p)!=int for p in prices)):
        raise ValueError('expected three integer prices in late mode')
    if late and pool is None:
        raise ValueError('late placement requires storage budget')
    if pool is not None and advance is None:
        raise ValueError('pool requires advance budget')
    if advance is not None and (lazy or setup is None):
        raise ValueError('staged preparation requires a separate setup report')
    if lazy and setup is None:
        raise ValueError('lazy preparation requires setup reporting')
    blocks = [str(len(pairs))+'\n']
    if history is not None:
        blocks.append(f'{history[0]} {history[1]}\n')
    if search is not None:
        blocks.append(' '.join(map(str,search))+'\n')
    if setup is not None and work is None:
        raise ValueError('setup requires work accounting')
    if work is not None:
        if guard!=7 or not matrix or not drain:
            raise ValueError('work requires tile forecast')
        limits,indexed,report = work
    for key,(a,b) in pairs.items():
        if matrix:
            shape = (len(b['a']),len(b['b']),len(b['b'][0]))
            spacing = ' '.join(map(str,(guard,*shape,b['read'],b['write'])))
            if guard>=4:
                spacing += ' '+b['reader_ready']
            if guard>=6:
                for x,y in (b['update'],b['replacement']):
                    spacing += f' {len(x)} {len(y)} {len(y[0])}'
        else:
            spacing = len(b['read']) if guard=='period' else guard
        if work is not None:
            spacing += f' {limits[key]} {int(indexed)}'
            if advance is not None:
                spacing += f' {advance}'
                if pool is not None:
                    spacing += ' '+str(pool[key] if isinstance(pool,dict) else pool)
                    if phase is not None:
                        spacing += ' '+' '.join(map(str,phase))
                        if response is not None:
                            spacing += ' '+response
                            if windows is not None:
                                hint,release = windows[key]
                                if type(hint)!=int or type(release)!=int:
                                    raise ValueError('integer timing required')
                                spacing += f' {hint} {release}'
                    if prices is not None:
                        spacing += ' '+' '.join(map(str,prices))
        blocks.append(f'{pause} {delay} {spacing}\n'+request(a)+request(b))
    option = '--shape-pair' if matrix else '--pair'
    if drain:
        if not matrix:
            raise ValueError('reader trace needs a matrix pair')
        option = '--work-pair' if work is not None else '--drain-pair'
        if setup is not None:
            option = '--lazy-pair' if lazy else '--reuse-pair'
            if advance is not None:
                option = '--pool-pair' if pool is not None else '--staged-pair'
                if late:
                    option = '--late-pair' if prices is None else '--priced-pair'
                    if phase is not None:
                        option = '--clocked-pair' if response is not None else '--phase-pair'
                        if windows is not None:
                            option = '--history-pair' if history is not None else '--window-pair'
                            if search is not None:
                                option = '--pruned-pair' if prune else '--search-pair'
    if handoff and traces is None:
        raise ValueError('handoff requires a trace destination')
    if traces is not None:
        if option!='--pruned-pair':
            raise ValueError('capture requires pruned search')
        option = '--handoff-pair' if handoff else '--capture-pair'
    lines = subprocess.check_output([EXE,option],input=''.join(blocks),text=True).splitlines()
    if len(lines)!=2*len(pairs):
        raise AssertionError('incomplete pair')
    rows = {}
    for i,(key,pair) in enumerate(pairs.items()):
        events = []
        for j,job in enumerate(pair):
            line,sep,trace = lines[2*i+j].partition('|')
            if traces is not None and (handoff or j):
                samples,line = line.split('#')
                if not samples.endswith(';'):
                    raise AssertionError('partial capture')
                segment = samples[:-1].split(';')
                if handoff and j:
                    traces[key].extend(segment)
                else:
                    traces[key] = segment
            if bool(sep)!=drain:
                raise AssertionError('reader trace format')
            if work is not None and j:
                line,log = line.split(':')
                if setup is not None:
                    line,charges = line.split('/')
                    setup[key] = tuple(map(int,charges.split()))
                fields = list(map(int,log.split()))
                if len(fields)%4:
                    raise AssertionError('partial work log')
                report[key] = [tuple(fields[n:n+4]) for n in range(0,len(fields),4)]
            start,*raw = map(int,line.split())
            inputs = [(job['a'],job['b']),job['update'],job['replacement']]
            expected = [v for p in inputs+inputs[:1] for r in matmul(*p) for v in r]
            if raw[11:]!=expected or raw[4]!=0:
                raise AssertionError(('product or reader',key,j))
            if start!=(events[0][2]+1+pause if j else 0):
                raise AssertionError(('start',key,j,start))
            entry = tuple(start+x for x in raw[:4]+raw[5:11])
            if drain:
                values = list(map(int,trace.split()))
                if not values or len(values)%2:
                    raise AssertionError('partial reader trace')
                entry += (tuple((start+t,ok) for t,ok in zip(values[::2],values[1::2])),)
            events.append(entry)
        rows[key] = tuple(events)
    return rows


def compare(pairs,pause,delay=0):
    return [capture(pairs,pause,d,g) for d,g in [(-1,0),(delay,0),(delay,1),(delay,'period')]]


def differences(base,rows):
    gain = [a[2]-rows[k][0][2] for k,(a,b) in base.items()]
    first = [rows[k][1][0]-b[0] for k,(a,b) in base.items()]
    delta = [rows[k][1][2]-b[2] for k,(a,b) in base.items()]
    return (sum(gain),sum(x>0 for x in first),sum(x<0 for x in delta),
            delta.count(0),sum(x>0 for x in delta),max(delta),sum(delta))


if __name__=='__main__':
    pairs = dict(cases())
    print('idle, A savings, B first later, B faster, tied, slower, worst, total change')
    for pause in (0,1,2,10,11,20,29):
        base,early,safe,period = compare(pairs,pause)
        for name,rows in [('early',early),('guard',safe),('period',period)]:
            print(name,pause,differences(base,rows),flush=True)
        if not pause:
            k = max(pairs,key=lambda k:early[k][1][2]-base[k][1][2])
            print('Witness',k,base[k],early[k],safe[k],period[k],flush=True)
