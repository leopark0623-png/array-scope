"""Intervene on interrupted jobs and size the per-slot sequence space."""
import argparse
from collections import Counter
from dataclasses import replace
from itertools import product
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.share_study import Case, capture, panel, policies, sources, table
from verify.edges import require


def jobs(name):
    if name=='dev':
        for c in panel():
            if c.tags==2:
                yield policies(c)[1]
    elif name=='transfer':
        for length in (6,7):
            for m,d,a,g in product(range(1,1<<length),(5,13,37),(3,6),(2,6,8)):
                mask = format(m,f'0{length}b')
                base = policies(Case(2,d,mask,a,a+g))[1]
                yield replace(base,pattern='single' if length==6 else 'double')
    else:
        raise ValueError('unknown panel')


def designs(c,name):
    g = replace(c,sharing='greedy')
    yield 'reserve',c
    yield 'greedy',g
    yield 'credit',replace(c,sharing='credit')
    yield 'reserve10',replace(c,extra=9)
    yield 'greedy10',replace(g,extra=9)
    yield 'reserve16',replace(c,bits=2)
    yield 'greedy16',replace(g,bits=2)
    if name=='dev':
        for k in (3,5,6,10,12):
            yield f'mask{k}',replace(g,extra=k)


def prefix(lines):
    counts = [0,0]
    gen = 0
    for line in lines:
        if line.startswith('reset '):
            gen += 1
            if gen==2:
                return tuple(counts)
        if line.startswith('issue '):
            counts[gen] += 1
    raise ValueError('missing replacement')


def checked(result,stamp):
    c,t,q,g = result
    require(t is not None and sources(g)==stamp and g[-1]==f'end {t} -30728'
            and sum(l.startswith('discard ') for l in g)==2,'invalid matched replay')
    return t,q


def compare(binary,name):
    def variants():
        for c in jobs(name):
            for _,case in designs(c,name):
                yield case
    counts = {}
    cases = []
    rejected = 0
    examples = {}
    runs = iter(capture(binary,variants()))
    for base in runs:
        c,a,_,lines = base
        variants_here = list(designs(c,name))
        group = [base]+[next(runs) for _ in variants_here[1:]]
        require([r[0] for r in group]==[v for _,v in variants_here],'case order')
        stamp = sources(lines)
        if a is None:
            require(all(r[3][-1]=='unproven' and sources(r[3])==stamp for r in group),'admission drift')
            rejected += 1
            continue
        greedy,b,_,other = group[1]
        for (key,case),result in zip(variants_here,group,strict=True):
            t,q = checked(result,stamp)
            stats = counts.setdefault(key,Counter())
            ref = group[3][1] if case.extra==9 else group[5][1] if case.bits==2 else a
            stats.update(jobs=1,publish=t,drain=q,delta=t-a,vs_greedy=t-b,
                         reuse=result[3].count('wait reuse'),same_ids_delta=t-ref)
            stats['win' if t<a else 'tie' if t==a else 'loss'] += 1
            stats['same_ids_loss'] += t>ref
            stats['worst'] = max(stats['worst'],t-a)
            stats['new_loss'] += b<=a<t
            stats['remaining'] += b>a and t>a
            if key=='greedy10':
                stats['vs_greedy_loss'] += t>b
                if 'worst' not in examples or t-b>examples['worst'][0]:
                    examples['worst'] = t-b,case.line().strip(),a,b,t
        if b>a:
            cap = prefix(lines)
            extra = sum(prefix(other))-sum(cap)
            cases.append((greedy,stamp,cap,a,b,extra,other.count('wait reuse')-lines.count('wait reuse')))
    require(counts['reserve']['jobs']+rejected=={'dev':8370,'transfer':3420}[name],'missing jobs')
    return counts,cases,examples['worst']


def intervene(binary,cases):
    # Offline only. Match Reserve's issue ceilings in the jobs killed by reset.
    def variants():
        for c,_,caps,*_ in cases:
            yield replace(c,sharing='fill')
            yield replace(c,caps=caps)
            yield replace(c,sharing='fill',caps=caps)
    runs = iter(capture(binary,variants()))
    rows = {}
    for _,stamp,cap,a,b,extra,reuse in cases:
        fill,limited,both = next(runs),next(runs),next(runs)
        f,l,h = (checked(r,stamp)[0] for r in (fill,limited,both))
        require(all(all(i<=j for i,j in zip(prefix(r[3]),cap)) for r in (limited,both)),
                'exceeded replay ceiling')
        key = extra,int(reuse>0)
        row = rows.setdefault(key,Counter())
        row.update(jobs=1,loss_clocks=b-a,fill_loss=f>a,cap_loss=l>a,both_loss=h>a,
                   cap_equal=l==a,cap_win=l<a,cap_delta=l-a,fill_delta=f-a,
                   cap_exact=prefix(limited[3])==cap,fill_cap_delta=h-a)
    require(next(runs,None) is None,'extra replay')
    return rows


def chart(totals):
    """Normalize by matched jobs so different panel sizes remain comparable."""
    rows = {(r[0],r[1]):r for r in totals}
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 490" role="img">',
           '<title>Greedy scheduling with 8, 10 and 16 legal reply identifiers</title>',
           '<rect width="1000" height="490" fill="#eff4f6"/>']

    def label(x,y,s,size=16,color='#132f46',anchor='start'):
        svg.append(f'<text x="{x}" y="{y}" font-family="DejaVu Sans,sans-serif" '
                   f'font-size="{size}" fill="{color}" text-anchor="{anchor}">{s}</text>')

    label(28,40,'Which jobs still finish late when the ID space grows?',26)
    label(28,72,'Each bar counts jobs slower than Reserve. Lower is better. Both bars use the same jobs.',17)
    for x,color,caption in [(28,'#146d70','Fixed 8-ID baseline'),(300,'#b25424','Baseline with the same ID layout')]:
        svg.append(f'<rect x="{x}" y="94" width="14" height="14" fill="{color}"/>')
        label(x+24,107,caption)
    for panel,x,title in [('dev',25,'Development'),('transfer',515,'New masks and delays')]:
        jobs = rows[panel,'greedy'][4]
        svg.append(f'<rect x="{x}" y="132" width="460" height="287" rx="12" fill="white"/>')
        label(x+15,165,f'{title}  /  {jobs:,} jobs',19)
        label(x+15,199,'IDs',14)
        label(x+66,199,'Slower jobs   ·   scale 0–12%',14)
        label(x+442,199,'Clocks/job',14,anchor='end')
        for index,key in enumerate(('greedy','greedy10','greedy16')):
            r = rows[panel,key]
            y = 234+index*68
            label(x+15,y+7,r[3],20)
            label(x+442,y+7,f'{r[5]/jobs:.2f}',19,anchor='end')
            for z,n,color in [(y-17,r[10],'#146d70'),(y+5,r[-1],'#b25424')]:
                width = 252*n/(jobs*.12)
                svg.append(f'<rect x="{x+66}" y="{z}" width="{width:.2f}" height="14" fill="{color}"/>')
                label(x+73+width,z+13,n,15,color)
    label(28,451,'The 10-ID design adds a third sequence value at addresses 0 and 3. It still needs a wider return field.',16)
    label(28,477,'Synthetic INT8 simulation   /   Publication clock averages exclude drain time.',15,'#40586c')
    return '\n'.join(svg+['</svg>',''])


def outputs(binary):
    totals,causes,witnesses = [],[],[]
    cols = 'jobs publish drain delta win tie loss worst reuse vs_greedy remaining new_loss same_ids_delta same_ids_loss'
    fields = 'jobs loss_clocks fill_loss cap_loss both_loss cap_equal cap_win cap_delta fill_delta fill_cap_delta cap_exact'
    for name in ('dev','transfer'):
        counts,cases,witness = compare(binary,name)
        for key,r in counts.items():
            k = int(key[4:]) if key.startswith('mask') else (9 if key.endswith('10') else 0)
            ids = 16 if key.endswith('16') else 8+k.bit_count()
            # Other placements have no matching Reserve run.
            totals.append([name,key,k,ids]+[
                '' if key.startswith('mask') and f.startswith('same_ids') else r[f]
                for f in cols.split()])
        for (extra,reuse),row in sorted(intervene(binary,cases).items()):
            causes.append([name,extra,reuse]+[row[f] for f in fields.split()])
        witnesses.append([name,*witness,counts['greedy10']['vs_greedy_loss']])
    yield 'reuse.svg',chart(totals)
    yield 'reuse_totals.csv',table('panel policy mask ids '+cols,totals)
    yield 'reuse_controls.csv',table('panel extra_issues more_reuse_waits '+fields,causes)
    yield 'reuse_witness.csv',table('panel worst_delta input reserve greedy greedy10 slower_than_greedy',witnesses)


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--check',action='store_true')
    args = parser.parse_args()
    for name,data in outputs(ROOT/'build/watch'):
        path = ROOT/'examples'/name
        if args.check:
            require(path.read_bytes()==data.encode(),name+' differs')
            print('Verified',name)
        else:
            path.write_bytes(data.encode())
