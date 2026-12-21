"""Compare a one-slot drain with tagged restart on every reset edge."""
import argparse
import csv
import io
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0,str(ROOT))
from examples import bank_reset_study as source
from verify import recycle, residency, stores
from verify.edges import require


def outputs(binary):
    data = source.stimulus()
    pair = stores.jobs_from(data)

    def simulate(policy,cut):
        flags = (source.FLAGS+' --response elastic --latency 1,36,2 '
                 f'--reset-at {cut} --return-path {policy}')
        run = json.loads(subprocess.check_output([binary,*flags.split()],input=data,text=True,timeout=15))
        audit = stores.audit(run,pair)
        require(not any(audit[k] for k in ('first_store','visible_errors','snapshot_drift')),'bad store')
        require(not residency.check(run,pair)['mismatches'],'bad PE state')
        recycle.check(run)
        return run

    baseline = simulate('drain',1000000)['trace']
    out = io.StringIO()
    table = csv.writer(out,lineterminator='\n')
    table.writerow(['cut','original','drop','drain_cycles','tagged_cycles',
                    'drain_first','tagged_first','drain_slow','tagged_slow','tagged_peak'])
    for cut in range(len(baseline)+1):
        a,b = [simulate(policy,cut) for policy in ('drain','tagged')]
        require(a['c']==b['c'],'result changed')
        require(a['return_path']['drop']==b['return_path']['drop'],'different discard edge')
        first,slow = [],[]
        for run in (a,b):
            trace = run['trace']
            require(trace[:cut]==baseline[:cut],'prefix changed')
            issues = [e['cycle'] for e in trace[cut+1:] if 'grants' in e]
            require(len(issues)==(22 if cut<len(baseline) else 0),'wrong packet count')
            first.append(issues[0] if issues else -1)
            slow.append(sum(t%3==1 for t in issues))
        table.writerow([cut,a.get('cancelled',{}).get('issued',-1),a['return_path']['drop'],
                        a['stats']['cycles'],b['stats']['cycles'],*first,*slow,b['return_path']['peak']])
    yield 'return-path.csv',out.getvalue()
    page = (ROOT/'return-path.html').read_text()
    marker = '<script id="samples" type="text/plain">'
    start = page.index(marker)+len(marker)
    yield '../return-path.html',page[:start]+out.getvalue()+page[page.index('</script>',start):]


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
