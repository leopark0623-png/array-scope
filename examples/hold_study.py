"""Inject a stale byte at different phases of the same reply."""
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
from examples.reused_reply import compile_probe
from verify.edges import require
from verify.hold import READY, audit, frames
from verify.watch import check
from verify.witness import diagnose, parse, restore

WATCH = ROOT/'build/watch'
HERE = ROOT/'examples'
MODES = ('pulse', 'stable', 'late', 'reset', 'clean', 'flow')


def build(tmp, protected):
    """Only the negative control omits the receiver's held-original comparison."""
    tmp.mkdir()
    if not protected:
        wire = (ROOT/'src/wire.hpp').read_text()
        guard = 'if (held && (prior.tag!=r.tag'
        require(wire.count(guard) == 1, 'guard moved')
        (tmp/'wire.hpp').write_text(wire.replace(guard, 'if (false && held && (prior.tag!=r.tag'))
    stream = (ROOT/'src/stream.hpp').read_text()
    hook = 'const bool old=receive_wire(reply,ready,now);'
    tap = 'if (observer) observer->ingress(now,false,ready,&reply);'
    require(stream.count(tap) == 1, 'ingress moved')
    require(stream.count(hook) == stream.count('class Stream {') == 1, 'probe moved')
    state = """
        bool armed=false, prior_hold=false;
        int saved_byte=0;
        const std::string injection=std::getenv("HOLD_MODE");
    """
    before = """
        const bool match_id=reply.tag==1 && reply.slot==1 && reply.sequence==0;
        auto& byte=reply.lanes.at(0).second;
        if (match_id && armed && injection=="sweep" && prior_hold && !ready)
            byte=std::stoi(std::getenv("HOLD_BYTE"));
        if (match_id && armed && (injection=="stable" ||
              (injection=="late" && ready) ||
              (injection=="pulse" && prior_hold && !ready)))
            byte=saved_byte;
        if (match_id && !armed && prior_hold && ready && injection=="reset")
            byte=byte==127 ? -128 : byte+1;
    """
    after = """
        bool old;
        try {
            old=receive_wire(reply,ready,now);
        } catch (const std::logic_error& e) {
            throw std::logic_error(std::string(e.what())+" "+std::to_string(now)
                +" "+std::to_string(ready)+" "+std::to_string(byte));
        }
        prior_hold=match_id && !ready;
        if (match_id && ready) {
            armed=old;
            if (old) saved_byte=byte;
        }
    """
    source = stream.replace('class Stream {', 'class Stream {'+state)
    source = source.replace(tap, before+tap).replace(hook, after)
    return compile_probe(tmp, '#include <cstdlib>\n'+source)


def run(binary, c, mode, value=0):
    return subprocess.run([binary], input=c.line(), capture_output=True, text=True,
                          timeout=30, env=dict(os.environ, HOLD_MODE=mode, HOLD_BYTE=str(value)))


def samples(lines):
    return [dict(edge=t, op=r[0] if r else edge, packet=list(r[1]) if r else [])
            for t, edge, r in frames(lines)]


def experiment(protected, control, seed, mode):
    c = parse(seed['stimulus'])
    if mode == 'pulse':
        # Add one stalled edge immediately after the victim's first presentation.
        stop = seed['first']['edge']+1
        mask = ''.join(c.mask[i % len(c.mask)] for i in range(stop))+'01'
        c = replace(c, mask=mask, stalls=2)
    if mode == 'flow':
        c = replace(c, mask='1')
    clean = subprocess.check_output([WATCH], input=c.line(), text=True, timeout=30).splitlines()
    check(c, clean)
    require(audit(clean)['first'] is None, 'clean run failed')
    a, b = run(protected, c, mode), run(control, c, mode)
    require(b.returncode == 0 and not b.stderr, 'control failed '+b.stderr)
    raw = b.stdout.splitlines()
    baseline, trace = samples(clean), samples(raw)
    changes = [i for i, (x, y) in enumerate(zip(clean, raw, strict=True)) if x != y]
    held = audit(raw)['first']
    diff = [i for i, (x, y) in enumerate(zip(baseline, trace, strict=True)) if x != y]
    expected = dict(pulse=[42], stable=[41, 42], late=[42], reset=[19], clean=[], flow=[])
    require(diff == expected[mode], 'unexpected divergence '+mode)
    for i in diff:
        x, y = baseline[i], trace[i]
        require(x['packet'][:4] == [1, 1, 0, 0] and
                x['packet'][4] == (-16 if mode == 'reset' else -15), 'wrong source')
        packet = x['packet'].copy()
        packet[4] = -15 if mode == 'reset' else -16
        require(y == dict(x, packet=packet), 'unrelated fields changed')
    end = clean[-1].split()
    scale = c.data[2][-1]
    if mode in ('stable', 'late'):
        end[-1] = str(int(end[-1])-scale)
    require(raw[-1] == ' '.join(end) and
            len(changes) == len(diff)+int(clean[-1] != raw[-1]), 'unexpected side effects')
    if mode in ('pulse', 'late', 'reset'):
        start = 17 if mode == 'reset' else 41
        t = diff[0]
        require(held and (held['start'], held['edge'], held['reason']) ==
                (start, t, 'payload'), 'checker missed failure')
        # Production observer is downstream of the check, so the failing
        # sample is absent from its stdout. Compare the prefix and rejection.
        fault = trace[t]
        message = f"changed held reply {t} {int(fault['op'] in READY)} {fault['packet'][4]}"
        require(a.returncode == 2 and a.stderr.strip() == message and
                a.stdout.splitlines() == raw[:changes[0]], 'wrong rejection '+a.stderr)
    else:
        require(not held and a.returncode == 0 and not a.stderr and
                a.stdout == b.stdout, 'unexpected rejection')
    if mode == 'stable':
        require(raw == restore(seed, WATCH), 'original fault drift')
    if mode == 'flow':
        require(audit(raw)['stalls'] == 0, 'unexpected backpressure')
    result = dict(mode=mode, scale=scale, mask=c.mask, baseline=baseline, trace=trace,
                  changed=diff, rejected=held['edge'] if held else None,
                  clean=int(clean[-1].split()[-1]), output=int(end[-1]))
    return result, raw, c


def sweep(protected, control, c):
    """Change only the second stalled byte, leaving both endpoints intact."""
    clean = subprocess.check_output([WATCH], input=c.line(), text=True).splitlines()
    check(c, clean)
    pos = clean.index('tick 42')-1
    fields = clean[pos].split()
    require(fields[:5] == ['hold', '1', '1', '0', '0'], 'missing second stall')
    original = int(fields[5])
    rejects = 0
    for value in range(-128, 128):
        a = run(protected, c, 'sweep', value)
        b = run(control, c, 'sweep', value)
        expected = clean.copy()
        fields[5] = str(value)
        expected[pos] = ' '.join(fields)
        raw = b.stdout.splitlines()
        require(b.returncode == 0 and not b.stderr and raw == expected, 'control drift')
        first = audit(raw)['first']
        if value == original:
            require(first is None and a.returncode == 0 and not a.stderr and
                    a.stdout == b.stdout, 'false rejection')
        else:
            require(first and (first['start'], first['edge'], first['reason']) ==
                    (41, 42, 'payload') and first['observed'][4] == value and
                    a.returncode == 2 and a.stderr.strip() == f'changed held reply 42 0 {value}'
                    and a.stdout.splitlines() == clean[:pos], 'missed pulse')
            rejects += 1
    require(rejects == 255, 'incomplete sweep')
    print('B[3,2]', c.data[2][-1], 'rejected', rejects, 'of 256, unchanged byte passed')


def study():
    with TemporaryDirectory() as tmp:
        protected = build(Path(tmp)/'guarded', True)
        control = build(Path(tmp)/'control', False)
        rows = []
        for label in ('masked', 'exposed'):
            seed = json.loads((HERE/f'reply_flex_{label}.json').read_text())
            runs = {m: experiment(protected, control, seed, m) for m in MODES}
            stable, late = runs['stable'][1], runs['late'][1]
            require([x for x in stable if x.split()[0] in READY] ==
                    [x for x in late if x.split()[0] in READY] and stable[-1] == late[-1],
                    'accepted packets differ')
            sweep(protected, control, runs["pulse"][2])
            rows.extend(r[0] for r in runs.values())
        _, pulse, case = runs['pulse']
        doc = diagnose(case, pulse)
        require(restore(doc, WATCH) == pulse, 'pulse replay failed')
        return rows, doc


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    rows, doc = study()
    for row in rows:
        print(row['mode'], row['scale'], row['changed'], row['rejected'], row['output'])
    files = {HERE/'hold_pulse.json': json.dumps(doc, indent=2)+'\n'}
    page = (HERE/'holds.template').read_text()
    require(page.count('__CAPTURES__') == 1, 'missing data slot')
    payload = json.dumps(rows, separators=(',', ':'))
    require('<' not in payload, 'invalid inline data')
    files[ROOT/'holds.html'] = page.replace('__CAPTURES__', payload)
    for path, text in files.items():
        if args.check:
            require(path.read_bytes() == text.encode(), 'stale '+path.name)
        else:
            path.write_bytes(text.encode())
