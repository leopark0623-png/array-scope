"""Regenerate the compact offline trace from pairs of checked C++ captures."""
import json
from pathlib import Path
import sys
from collections import Counter
from test_producer_banks import checked
from producer_banks import sequence, metrics


def demo():
    labels = dict(bank_wait='W',load='L',mac='M',store='S',commit='K')
    rows = []
    for width in (1,2,4):
        counts = Counter()
        for bits in range(1,64):
            mask = format(bits,'06b')
            pair = []
            for n in (2,3):
                r = checked(sequence(n,width,mask))
                m = metrics(r)
                ticks = r['trace'][67:]
                phases = ''.join(labels[t['phase']] for t in ticks)
                pair.append([m['commit'],m['wait'],m['peak'],phases])
                accepted = [beat[0] for beat in r['reader']['beats'] if beat[4]]
                if n==2:
                    grants = accepted
                elif grants!=accepted:
                    raise AssertionError('reader service changed')
            counts[pair[0][0]-pair[1][0]] += 1
            rows.append([width,mask,grants,*pair])
        print('words',width,'delta counts',sorted(counts.items()))
    return rows


if __name__=='__main__':
    path = Path(__file__).resolve().parents[1]/'producer-banks.html'
    tag = '<script id="data" type="application/json">'
    prefix,rest = path.read_text().split(tag)
    saved,suffix = rest.split('</script>',1)
    payload = json.dumps(demo(),separators=(',',':'))
    if sys.argv[1:]==['--write']:
        path.write_text(prefix+tag+payload+'</script>'+suffix)
    elif saved!=payload:
        raise AssertionError('stale output bank comparison')
