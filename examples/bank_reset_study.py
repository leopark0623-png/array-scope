"""Sweep the absolute reset clock through publication with two signed workloads."""
import argparse
import csv
import io
import json
from pathlib import Path
import random
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0,str(ROOT))
from verify import recycle, residency, stores
from verify.edges import require

FLAGS = ('--resume 1 --order snake --size 3 --banks 4 --bandwidth 3 --copy-width 1 '
         '--stage 3 --recycle 1 --split-words 1 --read-ready 101 --write-ready 01 '
         '--response-ready 10011 --trace 1 --inspect 1 --tap 1 --replace 1 '
         '--commit-ready 001 --audit-output 1')


def stimulus():
    rng = random.Random(3901)
    rows = []
    for _ in range(2):
        rows.append('4 3 5')
        for width in [3]*4+[5]*3:
            rows.append(' '.join(str(rng.randrange(-128,128)) for _ in range(width)))
    return '\n'.join(rows)+'\n'


def outputs(binary):
    raw = stimulus()
    yield 'bank-reset.txt',raw
    jobs = stores.jobs_from(raw)
    out = io.StringIO()
    table = csv.writer(out,lineterminator='\n')
    table.writerow('mode cut original_phase original_ready refill issued prefix suffix discarded generation commit recovery'.split())
    for mode in ('serial','elastic'):
        def simulate(cut):
            args = FLAGS+f' --response {mode} --reset-at {cut}'
            run = json.loads(subprocess.check_output([binary,*args.split()],input=raw.encode()))
            audit = stores.audit(run,jobs)
            require(not any(audit[k] for k in ('first_store','visible_errors','snapshot_drift')),'bad store')
            require(not residency.check(run,jobs)['mismatches'],'bad cells')
            recycle.check(run)
            return run

        base = simulate(1000000)['trace']
        for cut,row in enumerate(base+[{}]):
            run = simulate(cut)
            tx = run['transaction']
            require(run['trace'][:cut]==base[:cut],'noncausal change')
            require(tx['generation']==int(bool(row)),'wrong publication')
            cancel = run.get('cancelled',{})
            response = row.get('response',{})
            require(response.get('issued',-1)==cancel.get('issued',-1),'wrong issue')
            table.writerow([mode,cut,row.get('phase','done'),int(response.get('ready',False)),
                            int(bool(response and row.get('grants'))),cancel.get('issued',-1),
                            cancel.get('prefix',0),cancel.get('suffix',0),tx['discarded_bytes'],
                            tx['generation'],tx['commit_cycle'],tx['commit_cycle']-cut if row else ''])
    yield 'bank-reset.csv',out.getvalue()
    page = (ROOT/'bank-reset.html').read_text()
    marker = '<script id="samples" type="text/plain">'
    start = page.index(marker)+len(marker)
    end = page.index('</script>',start)
    yield '../bank-reset.html',page[:start]+out.getvalue()+page[end:]


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--check',action='store_true')
    opts = parser.parse_args()
    for name,data in outputs(ROOT/'build/arrayscope'):
        if opts.check:
            require((HERE/name).read_bytes()==data.encode(),name+' differs')
            print('Verified',name)
        else:
            (HERE/name).write_bytes(data.encode())
