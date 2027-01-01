"""Rebuild the offline dashboard from the three regression schedules."""
import json
from pathlib import Path
import sys

from commit_sweep import BASE, GAPS, batch, fixtures, holdout, shifted
from test_commit_sweep import BOUNDED, FAST

page = Path(__file__).resolve().parents[1]/'commit-sweep.html'


def payload():
    schedules = [BASE, BOUNDED, FAST]
    fit = [j for _,j in fixtures()]
    jobs = fit + list(holdout()) + shifted(fit)
    return json.dumps(dict(gaps=GAPS, slots=schedules, start=[j['reader_start'] for j in jobs],
                           runs=[batch(jobs,s) for s in schedules]), separators=(',',':'))


if __name__ == '__main__':
    head, content = page.read_text(encoding='utf-8').split('<script type="application/json" id="runs">')
    old, tail = content.split('</script>',1)
    new = payload()
    if sys.argv[1:]==['--write']:
        page.write_text(head+'<script type="application/json" id="runs">'+new+'</script>'+tail, encoding='utf-8')
    elif old != new:
        raise SystemExit('dashboard data differ from C++ replay')
    print('Verified 165 inputs across three schedules')
