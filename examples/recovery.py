"""Sweep the reset edge against one frozen pair of synthetic jobs."""
import csv
import io
import json
from pathlib import Path
import subprocess


def outputs(binary):
    source = Path(__file__).with_name('replacement.txt').read_text()
    args = ['--size','2','--order','snake','--bandwidth','3','--stage','10','--stalls','1',
            '--resume','1','--replace','1','--read-ready','10000','--write-ready','001',
            '--commit-ready','00001','--trace','1','--reset-at']

    def run(reset):
        proc = subprocess.run([binary,*args,str(reset)], input=source, text=True,
                              capture_output=True, check=True, timeout=10)
        return json.loads(proc.stdout)

    baseline = run(100)
    frames = baseline['trace']
    if len(frames) != 100 or baseline['transaction']['generation'] != 0:
        raise ValueError('unexpected first job duration')
    table = io.StringIO()
    writer = csv.writer(table, lineterminator='\n')
    writer.writerow(['reset','interrupted_phase','discarded_bytes','generation',
                     'commit_cycle','committed_bytes','total_write_bytes','cycles_after_reset'])
    records = []
    for tick in range(101):
        observed = run(tick)
        tx = observed['transaction']
        row = [tick, frames[tick]['phase'] if tick < 100 else 'complete', tx['discarded_bytes'],
               tx['generation'],tx['commit_cycle'],tx['committed_bytes'],
               observed['stats']['write_bytes'],tx['commit_cycle']-tick if tick < 100 else None]
        writer.writerow(row)
        records.append(row)
    yield 'recovery.csv', table.getvalue()
    yield 'recovery.js', 'window.recovery='+json.dumps(records,separators=(',',':'))+';\n'
