"""Optional exhaustive replay of both 64-entry tables from the offline demo."""
import json
from disturbance import ROOT, WAITS, DEADLINE, address, capture, read


def load(stem,name):
    source = (ROOT/'examples'/(stem+'.js')).read_text()
    return json.loads(source.removeprefix('const '+name+' = ').removesuffix(';\n'))


def replay(binary):
    data = load('disturbance','study')
    fitted = load('repair','repair')
    paired = {(tuple(key),tick):(history,reset,times)
              for history,reset,times,key,tick in fitted['rows']}
    for policy in fitted['policies']:
        if policy['bits']!=5:
            continue
        count = missed = clocks = recovered = lost = 0
        table = policy['table']
        for case in data['cases']:
            key = tuple(case['key'])
            clean = capture(binary,key,bits=5,waits=table)
            if len(clean['trace'])!=case['clocks'] or clean.get('retry_wait',0)!=WAITS[case['index']]:
                raise ValueError('changed clean schedule')
            if [e['cycle'] for e in clean['trace'] if read(e)]!=[e[0] for e in case['events']]:
                raise ValueError('changed target set')
            for tick,release,reset,i,total,_,_,_ in case['events']:
                run = capture(binary,key,tick,bits=5,waits=table)
                if tick<6:
                    h,r,times = paired[key,tick]
                    if r!=reset:
                        raise ValueError('paired reset mismatch')
                    expected = times[table[address(h,r,5)]]
                else:
                    expected = total
                    if run.get('retry_wait',0)!=WAITS[i]:
                        raise ValueError('unexpected later decision')
                trace = run['trace']
                if len(trace)!=expected or run['reset_at']!=reset or not read(trace[release]):
                    raise ValueError((key,tick,'replay mismatch'))
                count += 1
                clocks += len(trace)
                missed += len(trace)>DEADLINE
                lost += len(trace)>DEADLINE>=total
                recovered += total>DEADLINE>=len(trace)
        totals = (count,missed,recovered,lost)
        if totals!=((3190,379,6,0) if policy['protect'] else (3190,377,9,1)):
            raise ValueError(totals)
        print('protect',policy['protect'],'trials/misses/recovered/lost',totals,
              'disturbed clocks',clocks,flush=True)


if __name__=='__main__':
    replay(ROOT/'build/arrayscope')
