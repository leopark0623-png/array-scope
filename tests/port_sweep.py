"""Exhaust every nonempty seven-clock write-ready mask at a fixed bus width."""
from collections import Counter
import json
import sys

from pin_reference import check
from test_stream_pins import demo
from two_ports import job, reads


def export():
    # For this shape, the same tile-relative words are required for each
    # mask. Share the schedule of reads only after checking that invariant.
    plans = {}
    cases = {}
    for n in range(1,128):
        mask = format(n,'07b')
        for bus in ('parallel','priority'):
            pair = []
            for mode in (None,'reread','reuse'):
                trial = job(mask,mode,bus)
                r = demo.capture(**trial)
                check(trial,r)
                if mode is None:
                    baseline = r
                    continue
                if mode=='reuse' and {k:v for k,v in r.items() if k!='collections'}!=baseline:
                    raise AssertionError('unlimited reference differs')
                if reads(r)!=(13 if mode=='reread' else 9):
                    raise AssertionError('word reads')
                plan = [s[2:] for s in r['collections']]
                if plans.setdefault(mode,plan)!=plan:
                    raise AssertionError('unexpected order')
                issue = [s[0] for s in r['collections']]
                transfers = [[first,t] for t,g,first,tile,x in r['offers'] if r['trace'][t]['ready']]
                pair.append([len(r['trace']),issue,transfers])
            if cases.setdefault(mask,pair)!=pair:
                raise AssertionError('arbitration changes this workload')
    return dict(plans=plans,cases=cases)


if __name__=='__main__':
    data = export()
    counts = Counter(a[0]-b[0] for a,b in data['cases'].values())
    if counts!={0:101,1:8,2:2,4:2,5:1,6:4,7:9}:
        raise AssertionError(counts)
    if sys.argv[1:]==['--json']:
        print(json.dumps(data,separators=(',',':')))
    else:
        page = (demo.ROOT/'port-replay.html').read_text()
        if data!=json.loads(page.split('id="runs">')[1].split('</script>')[0]):
            raise AssertionError('regenerate port replay data')
        print('Cycles saved and number of masks',sorted(counts.items()))
