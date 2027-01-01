"""Drive every single-slot operand phase through the three-job C++ model."""
from collections import Counter, defaultdict
from pathlib import Path
import json
import sys

from commit_sweep import BASE, fixtures, mask, probe
from phase_guard import Profile, choose, jump_range, policies, pack, lookup

FIXED = (3, 11, 18, 27)
PAGE = Path(__file__).resolve().parents[1]/'phase-guard.html'


def positions(bits):
    return tuple(i for i,v in enumerate(bits) if v=='1')


def sweep():
    jobs = {}
    for i,(gap, job) in enumerate(fixtures()):
        width = len(job['read'])
        for phase in range(width):
            bits = '0'*phase+'1'+'0'*(width-phase-1)
            jobs[gap,phase,i%2] = dict(job, read=bits)
    return jobs


def run(jobs, schedules):
    pairs = [(j, schedules[k]) for k,j in jobs.items()]
    return dict(zip(jobs, probe(pairs, edges=True)))


def records(jobs, baseline):
    profiles = {}
    for k,j in jobs.items():
        r = baseline[k]
        profiles[k] = Profile(j['read'], j['reader_start'], r[3], r[5::2], r[6::2], r[:3])
    return profiles


def train(jobs, baseline):
    profiles = records(jobs,baseline)
    candidates = list(policies())
    tables = []
    for n in (0,1,2):
        groups = defaultdict(list)
        for k,p in profiles.items():
            groups[k[:n]].append(p)
        tables.append({key:positions(choose(group,candidates)) for key,group in groups.items()})
    return profiles, tables


def verify(jobs, profiles, table, n):
    keys = sorted(table)
    data = pack(mask(table[key]) for key in keys)
    decoded = {key:positions(lookup(data,len(keys),i)) for i,key in enumerate(keys)}
    if decoded != table:
        raise AssertionError('packed policy changed')
    selected = {k:decoded[k[:n]] for k in jobs}
    rows = run(jobs,selected)
    for k,p in profiles.items():
        r = rows[k]
        expected = p.project(mask(selected[k]))
        if (r[:3]!=expected or r[2]>p.pubs[2] or r[3]!=p.release
                or r[5::2]!=p.first or r[6::2]!=p.stores):
            raise AssertionError((k,r,p))
    return rows


def experiment():
    jobs = sweep()
    base = run(jobs, dict.fromkeys(jobs,BASE))
    fixed = run(jobs, dict.fromkeys(jobs,FIXED))
    profiles, tables = train(jobs,base)
    if tables[0] != {():BASE}:
        raise AssertionError('unexpected global improvement')
    coarse = verify(jobs,profiles,tables[1],1)
    fine = verify(jobs,profiles,tables[2],2)
    for k,p in profiles.items():
        a,b = base[k],fixed[k]
        for j in (0,1):
            lo,hi = jump_range(p.read,b[j]-a[j])
            if not lo <= b[7+2*j]-a[7+2*j] <= hi:
                raise AssertionError('first grant outside phase envelope')
    return jobs, tables, (base,fixed,coarse,fine)


def summary(rows):
    base = rows[0]
    for y in rows[1:]:
        diff = Counter(y[k][2]-x[2] for k,x in base.items())
        yield (sum(d*n for d,n in diff.items()), min(diff), max(diff),
               sum(n for d,n in diff.items() if d<0), diff[0], sum(n for d,n in diff.items() if d>0))


def payload(jobs, tables, rows):
    # Compact rows store the changed publication times for the guarded
    # replays. Their read and store clocks were checked against baseline.
    def path(r):
        return [r[0],r[7],r[8],r[1],r[9],r[10],r[2]]
    data = {}
    for key in sorted(jobs):
        g,k,shift = key
        a,b,c,d = (r[key] for r in rows)
        data.setdefault(g,[]).append([jobs[key]['reader_start'],path(a),path(b),
                                     c[:3],d[:3],tables[1][g,],tables[2][g,k]])
    return json.dumps(data,separators=(',',':'))


def page(data, write=False):
    tag = '<script id="events" type="application/json">'
    head, tail = PAGE.read_text(encoding='utf-8').split(tag)
    saved, rest = tail.split('</script>',1)
    if write:
        PAGE.write_text(head+tag+data+'</script>'+rest,encoding='utf-8')
    elif data!=saved:
        raise AssertionError('stale phase replay')


if __name__=='__main__':
    jobs,tables,rows = experiment()
    print('Sum of baseline final clocks',sum(r[2] for r in rows[0].values()))
    for name,stats in zip(('Fixed','Gap','Gap and phase'),summary(rows)):
        print(name, 'total, min, max, faster, tied, slower',stats)
    for t in tables:
        print(len(t),'entries,',len(set(t.values())),'distinct masks,',len(pack(map(mask,t.values()))),'bytes')
    if '--write' in sys.argv:
        page(payload(jobs,tables,rows),True)
