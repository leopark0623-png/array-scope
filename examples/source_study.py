"""Seed a stable lane fault before either observer sees the packet."""
import argparse
from dataclasses import replace
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from examples.ingress_study import HERE, WATCH, clean, seed
from examples.operand_replay import read_jobs
from examples.reused_reply import compile_probe
from examples.shape_study import BASE
from verify.edges import require
from verify.source_bytes import audit
from verify.witness import origins


def build(tmp):
    """Change only the temporary memory queue or its saved replay bank."""
    s = (ROOT/'src/stream.hpp').read_text()
    hooks = {
        'class Stream {': """
        static void inject(int issued, int lane, int& value, bool copy) {
            const char* spec=std::getenv("SOURCE_EDITS");
            if (!spec) return;
            std::istringstream edits(spec);
            int clock, index, byte, bank;
            while (edits>>clock>>index>>byte>>bank)
                if (issued==clock && index==lane && copy==bank) value=byte;
        }
        """,
        'memory.push_back(p);': """
        for (auto& item : memory.back().data)
            inject(p.issued,item.first,item.second.value,false);
        """,
        'pair.packet[pair.count]=reply;': """
        for (auto& item : pair.packet[pair.count].lanes)
            inject(it->issued,item.first,item.second,true);
        """
    }
    for anchor, body in hooks.items():
        require(s.count(anchor)==1, 'moved hook '+anchor)
        s = s.replace(anchor, anchor+body)
    return compile_probe(tmp, '#include <sstream>\n#include <cstdlib>\n'+s)


def run(binary, c, edits):
    spec = ' '.join(str(x) for edit in edits for x in edit)
    p = subprocess.run([binary,'--ingress'], input=c.line(), text=True, capture_output=True,
                       env=dict(os.environ, SOURCE_EDITS=spec), timeout=30, check=True)
    return p.stderr.splitlines(), p.stdout.splitlines()


def cases():
    pulse = seed('hold_pulse')
    tail = replace(BASE, shape=(1,2,1), first=3, second=4, mask='1011', stalls=1)
    return dict(reuse=pulse, reset=replace(pulse,first=6,second=7,mask='1011'),
                tail=tail, balance=replace(tail,data=((3,4,2,2),)*3),
                split=read_jobs(HERE/'operands.json'),
                tiles=replace(BASE, shape=(3,5,3), mask='1011', stalls=1, width=1))


def trials(binary, baseline):
    """Flip each stored bit of each original and each saved copy separately."""
    counts = dict(original=0, copy=0, unchanged=0, changed=0, tail=0, interrupted=0, zero=0)
    for name, c in cases().items():
        raw, events = clean(baseline, c)
        require(run(binary, c, []) == (raw, events), 'probe changed clean execution')
        require(not audit(c, raw, events)['first'], 'clean trace failed')
        seen = set()
        for line, (t, _, origin) in zip(events, origins(c, events), strict=True):
            op, *words = line.split()
            if op not in ('take','hold','old','drop','hold-copy','discard'):
                continue
            bank = int(op in ('hold-copy','discard'))
            issued = origin['issued']
            if (issued, bank) in seen:
                continue
            seen.add((issued, bank))
            for lane, byte in zip(map(int,words[3::2]), map(int,words[4::2]), strict=True):
                for bit in range(8):
                    value = ((byte ^ (1<<bit))+128)%256-128
                    edit = (issued, lane, value, bank)
                    r, e = run(binary, c, [edit])
                    report = audit(c, r, e)
                    first = report['first']
                    require(first and (first['edge'], first['issued'], first['lane'],
                            first['expected'], first['observed']) == (t,issued,lane,byte,value),
                            f'wrong location for {name} {edit}')
                    changed = events[-1] != e[-1]
                    require(bool(report['changes']) == changed, 'wrong product classification')
                    require(not changed or (bank==0 and origin['job']==2), 'discard changed output')
                    counts['copy' if bank else 'original'] += 1
                    counts['changed' if changed else 'unchanged'] += 1
                    counts['tail'] += int(first['tail'])
                    if not bank and origin['job'] < 2:
                        require(not report['terms'], 'aborted operand reached final job')
                        counts['interrupted'] += 1
                    elif not bank and not changed:
                        terms = report['terms']
                        require(terms and all(0 in term['expected'] and 0 in term['received']
                                              for term in terms), 'unexplained masking')
                        counts['zero'] += 1
    require(counts == dict(original=1256, copy=224, unchanged=472, changed=1008, tail=32,
                           interrupted=232, zero=16),
            'single-bit sweep coverage changed')
    return counts


def study(binary):
    fixtures = {}
    for name, edits in [('balance', [(7,0,4,0),(8,0,3,0)]), ('tail', [(2,2,-128,1)]),
                        ('reset', [(3,0,127,0)]), ('reuse', [(39,0,-16,0)]),
                        ('split', [(10,1,1,0)])]:
        c = cases()[name]
        raw, events = run(binary, c, edits)
        report = audit(c, raw, events)
        require(report['first'] is not None, 'missed '+name)
        fixtures[name] = dict(stimulus=c.line().strip(), edits=edits, raw=raw,
                              events=events, report=report)
    return json.dumps(fixtures, indent=2)+'\n'


def check_clean(c, raw, events):
    report = audit(c, raw, events)
    require(not report['first'] and not report['terms'] and not report['changes'],
            'unexpected error in clean sweep')
    return report['edges']


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    parser.add_argument('--sweep', action='store_true')
    parser.add_argument('--panel', action='store_true')
    args = parser.parse_args()
    with TemporaryDirectory() as tmp:
        binary = build(Path(tmp))
        content = study(binary)
        template = (HERE/'source.html.in').read_text()
        data = {name:case['report'] for name,case in json.loads(content).items()}
        require(template.count('@REPORTS@') == 1, 'missing report slot')
        page = template.replace('@REPORTS@',json.dumps(data))
        for path, result in [(HERE/'source_faults.json',content),(ROOT/'source.html',page)]:
            if args.check:
                require(path.read_text() == result, 'stale '+path.name)
            else:
                path.write_text(result)
        if args.sweep:
            print(trials(binary, WATCH))
    if args.panel:
        from examples.ingress_sweep import sweep
        print(sweep(WATCH, check_clean))


if __name__ == '__main__':
    main()
