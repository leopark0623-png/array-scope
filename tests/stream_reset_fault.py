"""Rebuild a temporary copy with just the reset action changed."""
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

from test_stream_pins import demo, check_pins, oracle


def experiment(binary):
    base = demo.capture(**demo.CASE)
    blocked = [e['cycle'] for e in base['trace'] if e['valid'] and not e['ready']]
    detected, invisible, witness = [], [], []
    for clock in blocked:
        cfg = dict(demo.CASE,reset=clock)
        out,origins,events,stats = oracle(**cfg)
        run = demo.capture(**cfg,exe=binary)
        if (run['c'],run['origins'],run['trace'],run['stats']) != (out,origins,events,stats):
            raise AssertionError(f'memory or result changed at reset {clock}')
        prior = base['pins'][clock-1][2:] if clock else []
        dirty = any(x or y for x,y,*_ in prior)
        try:
            check_pins(cfg,'carry',run['pins'],origins,events)
        except AssertionError as exc:
            if not dirty or not str(exc).startswith(f'clock {clock} tile -1 reset PE '):
                raise
            detected.append(clock)
        else:
            if dirty:
                raise AssertionError(f'undetected at {clock}')
            invisible.append(clock)
        if clock==46:
            witness = [[p[:2] for p in frame[2:]] for frame in run['pins']]
    return dict(detected=detected,zero=invisible,witness=witness)


def run():
    with TemporaryDirectory() as tmp:
        src = Path(tmp)/'src'
        src.mkdir()
        for filename in ['main.cpp','model.hpp','operand_isolation.hpp','stream.hpp',
                         'stream_pins.hpp','store_reference.hpp','return_monitor.hpp',
                         'flight_range.hpp','sink.hpp','address_watch.hpp','wire.hpp']:
            shutil.copyfile(demo.ROOT/'src'/filename,src/filename)
        target = src/'stream.hpp'
        text = target.read_text()
        if text.count('pin_trace.mesh.clear();')!=1:
            raise AssertionError('reset site changed')
        target.write_text(text.replace('pin_trace.mesh.clear();','pin_trace.mesh.begin_tile(true);'))
        exe = Path(tmp)/'fault'
        subprocess.run([*shlex.split(os.environ.get('CXX','c++')),'-std=c++17','-O1',
                        '-DARRAYSCOPE_ISOLATION','-DARRAYSCOPE_STREAM_PINS',
                        str(src/'main.cpp'),'-o',str(exe)],check=True)
        return experiment(exe)


if __name__=='__main__':
    result = run()
    if sys.argv[1:]==['--check']:
        html = (demo.ROOT/'stream-pins.html').read_text()
        saved = json.loads(html.split('id="mutation">')[1].split('</script>')[0])
        if result!=saved or len(result['detected'])!=59 or len(result['zero'])!=32:
            raise AssertionError('fault results changed')
        print('91 blocked reset points matched the saved experiment')
    elif sys.argv[1:]==['--json']:
        print(json.dumps(result,separators=(',',':')))
    else:
        print('Blocked reset clocks with stale inputs:',len(result['detected']))
        print('Blocked reset clocks with previously zero inputs:',len(result['zero']))
        print('All final matrices and memory traces match the independent specification.')
