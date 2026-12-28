"""Certify the C++ tap sets by disjoint requirements and replay a shallow tile."""
import argparse
from itertools import product
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from verify import edges, pins, replay
from verify.edges import require
from verify.phase_evidence import diagnose

HERE = ROOT/'examples'


def requirements(h, w, k):
    """Generate candidate cell sets from the product window at each silent advance."""
    products = (1 << k) - 1
    pending = (1 << (h+w+k-2)) - 1
    for lane in range(max(h,w)):
        pending &= ~(products << lane)
    pending &= ~(products << (h+w-2))
    cells = list(product(range(h), range(w))) if pending else []
    while pending:
        bit = pending & -pending
        yield frozenset((r,c) for r,c in cells if (products << (r+c)) & bit)
        pending ^= bit


def certify(points, needs):
    """A packing of disjoint requirements supplies a checkable lower bound."""
    selected = set(points)
    require(len(selected)==len(points), 'duplicate selection')
    used = set()
    bound = 0
    for options in needs:
        require(not selected.isdisjoint(options), 'unobserved product interval')
        if used.isdisjoint(options):
            used.update(options)
            bound += 1
    # A greedy packing could fall short in general. Accept only equality.
    require(bound==len(selected), 'minimum not certified')
    return bound


def audit():
    lines = subprocess.check_output([ROOT/'build/phase-shapes','--plans'], text=True,
                                    timeout=30).splitlines()
    require(len(lines)==16+16*16*128, 'wrong layout count')
    shared, families = {}, {}
    total = peak = 0
    pool, bottom = set(), set()
    for line in lines:
        h,w,k,*points = map(int,line.split())
        if w==k==0:
            require(1<=h<=16 and h not in shared, 'invalid fixed side')
            shared[h] = [divmod(x,h) for x in points]
            continue
        require(1<=h<=16 and 1<=w<=16 and 1<=k<=128 and (h,w,k) not in families,
                'invalid tile')
        needs = list(requirements(h,w,k))
        families[h,w,k] = needs
        taps = [divmod(x,16) for x in points]
        size = certify(taps, needs)
        pool.update(taps)
        # Same product windows, always routed from the bottom row.
        alternative = [(h-1,r+c-h+1) for r,c in taps]
        certify(alternative,needs)
        bottom.update(alternative)
        total += size
        peak = max(peak,size)
    require(len(shared)==16, 'incomplete fixed layouts')
    for side, points in shared.items():
        needs = {s for (h,w,k),sets in families.items() if max(h,w)<=side for s in sets}
        # First take the smallest requirements, breaking ties by cell coordinates.
        certify(points, sorted(needs,key=lambda s:(len(s),sorted(s))))
    require(pool==set(shared[16]) and len(bottom)==196,'source pool drift')
    print('Distinct planned sources, bottom row vs shared pool',len(bottom),len(pool))
    require((len(shared[16]),peak,total)==(105,14,2339), 'layout totals changed')
    print('Optimality certificates passed for',len(shared),'fixed and',len(families),'tile layouts')


def pulse(source, flag):
    out = subprocess.check_output([ROOT/'build/replay','3','--'+flag],input=source,
                                  text=True,timeout=10)
    require(out.endswith('\n') and set(out[:-1]) <= set('01'), 'bad capture')
    return out[:-1]


def shallow():
    files, records = {}, []
    for key,mask in [('request','111011'),('early','111101')]:
        case = dict(size=3,epochs=[dict(a=[[1],[2],[3]], b=[[4,-5,6]],enable=mask)])
        source = pins.vectors(case)
        files['tap-'+key+'.txt'] = source
        require(pins.verify_boundary(case,source)==replay.drive(3,source),'cell disagreement')
        captures = {mode:pulse(source,mode) for mode in ('phase','activity','fixed','planned')}
        require(captures['fixed']==captures['planned']=='0'+mask,'tap disagreement')
        records.append(captures)
    request = replay.decode(3,files['tap-request.txt'])
    a,b = records
    require(a['activity']==b['activity'] and diagnose(request,b['phase'],a['activity'])['verdict']
            =='ambiguous','missing baseline ambiguity')
    for record,cause in zip(records,('bit','shift')):
        for mode in ('fixed','planned'):
            result = diagnose(request,b['phase'],record[mode],'covered')
            require(result['clock']==4 and result['verdict']==cause,'lost shallow distinction')
    files['tap-records.js'] = 'const tapRecords = '+json.dumps(records)+';\n'
    return files


if __name__=='__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--page',type=Path,help='create a portable copy of the interactive view')
    args = ap.parse_args()
    audit()
    for name,content in shallow().items():
        require((HERE/name).read_bytes()==content.encode(), 'stale '+name)
    if args.page:
        page = (ROOT/'tap-plan.html').read_text()
        for name in ('tap-records.js','tap-plan.js'):
            tag = '<script src="examples/'+name+'"></script>'
            require(page.count(tag)==1, 'script tag drift')
            page = page.replace(tag,'<script>\n'+(HERE/name).read_text()+'</script>')
        with args.page.open('x', encoding='utf8') as out:
            out.write(page)
