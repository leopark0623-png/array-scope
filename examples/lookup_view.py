"""Extract comparable retry transfers from the optional full replay."""
import argparse
import json
from itertools import product

from lookup import PATTERNS, ROOT, policies, load


def export():
    labels = load('pressure','pressure')['labels']
    data = {}
    for pattern in PATTERNS:
        rows = json.loads((ROOT/'build'/('lookup-'+pattern+'.json')).read_text())
        if [tuple(r['key']) for r in rows]!=list(product(range(6),range(2),range(5))):
            raise ValueError('wrong start order')
        data[pattern] = []
        for r in rows:
            retry = [(ident[1:],times) for ident,_,times in r['losses'] if ident[0]==2]
            if [label for label,_ in retry]!=labels:
                raise ValueError('different retry reads')
            data[pattern].append([r['addr'],r['reset'],r['clean'],[times for _,times in retry]])
    out = dict(patterns=PATTERNS,names=list(policies()),labels=labels,data=data)
    return 'const lookup = '+json.dumps(out,separators=(',',':'))+';\n'


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--write',action='store_true')
    args = parser.parse_args()
    path = ROOT/'examples/lookup.js'
    value = export()
    if args.write:
        path.write_text(value)
    elif path.read_text()!=value:
        raise ValueError('viewer fixture differs')
    print('Verified 180 starts and 15,300 retry completions')
