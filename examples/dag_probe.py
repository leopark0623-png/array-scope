"""Check the C++ decoder on all shapes and on every short binary image."""
from itertools import product
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from dag_plan import candidates, compile_dag, Profile
from verify.edges import require


def short(bits):
    # Direct specification for terminal, one branch and two branches.
    if len(bits)==2:
        return ('0'+'RC!'[int(bits,2)])*8 if bits!='11' else 'invalid'
    w = 2 if len(bits)==4 else 3
    left, right, *root = [int(bits[i:i+w],2) for i in range(0,len(bits),w)]
    if max(left,right)>2 or (root and max(root)!=3):
        return 'invalid'
    result = ''
    for first,second in product(range(2),repeat=2):
        target = (root or [left,right])[first]
        pair = '2'+'RC!'[[left,right][second]] if target==3 else '1'+'RC!'[target]
        result += pair*2
    return result


def check(rows):
    proc = subprocess.run([ROOT/'build/dag-probe'],input=''.join(b+'\n' for b,_ in rows),
                          text=True,capture_output=True,check=True,timeout=30)
    lines = proc.stdout.splitlines()
    require(len(lines)==len(rows),'missing decoder output')
    for (bits,expected),actual in zip(rows,lines):
        require(expected==actual,f'{bits} expected {expected}, got {actual}')


if __name__=='__main__':
    images = [format(x,f'0{n}b') for n in (2,4,12) for x in range(1<<n)]
    check([(b,short(b)) for b in images])
    rows = []
    # The first cyclic mask contains all eight triples. The other two
    # force reject leaves and repeated histories.
    for mask in ('00010111','10001','01'):
        for x in candidates(2,2,Profile(mask)):
            rules = list(x.tree.terminals())
            expected = ''
            for h in range(8):
                matches = [(p,a) for p,a in rules if format(h,'03b').startswith(p)]
                require(len(matches)==1,'prefix coverage')
                p,a = matches[0]
                expected += str(len(p))+a
            for share in (False,True):
                rows.append((compile_dag(x.tree,share).bits,expected))
    check(rows)
    print(len(images),'short images,',len(rows),'compiled images,',8*len(rows),'histories')
