"""Inject a one-beat read mux error in an isolated copy of the C++ sink."""
import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from observed_fault import compile_fault
from retained_pins import job, capture
from pin_reference import check

ROOT = Path(__file__).resolve().parents[1]


def inject(src):
    path = src/'sink.hpp'
    site = 'v = 256*v+b.data[4*(r*b.cols+c)+j];'
    if path.read_text().count(site)!=1:
        raise AssertionError('snapshot reader changed')
    # Select the pending low lanes as long as just one 3-byte beat is present.
    # The published tag, shape and high byte still come from the correct bank.
    path.write_text(path.read_text().replace(site,'''v = 256*v + ((pending.generation==1 && count==3 &&
                        r==0 && c==0 && j<3) ? pending.data[j] : b.data[4*(r*b.cols+c)+j]);'''))


def compact(run):
    return dict(runs=run['snapshots'],clocks=[
        [e['phase'],e['generation'],e['pending'],e['live'],e['commit_slot'],e['commit_fire']]
        for e in run['trace']])


def experiment(exe):
    total = 0
    samples = {}
    for cut in range(27,68):
        cfg = job(cut)
        good = capture(**cfg)
        check(cfg,good)
        bad = capture(**cfg,exe=exe)
        if cut<=39:
            if good!=bad:
                raise AssertionError('fault before first update beat')
            continue
        try:
            check(cfg,bad)
        except AssertionError as error:
            if str(error)!='clock 39 consumer snapshot mismatch':
                raise
        else:
            raise AssertionError('missed transient bank selection')
        total += 1
        if bad['snapshots'][2:4]!=[[39,0,[[-4,-22],[33,22]]],[40,0,good['initial']]]:
            raise AssertionError('wrong transient duration or value')
        if dict(bad,snapshots=good['snapshots'])!=good:
            raise AssertionError('another signal changed')
        if cut in (66,67):
            samples[str(cut)] = dict(**compact(good),fault=bad['snapshots'])
    print(total,'transient reads detected at clock 39 across 41 reset positions')
    return samples


if __name__=='__main__':
    with TemporaryDirectory() as tmp:
        data = experiment(compile_fault(tmp,inject))
    path = ROOT/'retained.html'
    marker = '<script id="data" type="application/json">'
    prefix,rest = path.read_text().split(marker)
    saved,suffix = rest.split('</script>',1)
    payload = json.dumps(data,separators=(',',':'))
    if sys.argv[1:]==['--write']:
        path.write_text(prefix+marker+payload+'</script>'+suffix)
    elif saved!=payload:
        raise AssertionError('outdated retained replay')
