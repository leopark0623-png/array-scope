"""Generate real model captures, inject temporary port faults, or audit local CSV."""
import argparse
from collections import Counter
from dataclasses import replace
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.coupled import workload
from verify.coupled import BINARY, Capture, measure, verify
from verify.diagnose import require
from verify.peer_audit import LIMIT, audit, export
from verify.split_k import run

DATA = ROOT/'examples'/'peer_audit-data.js'
TINY = Capture(1,0,3,7,service=('1','10000'),
               peer=('rr',2,0,3,0,2,'0'*15+'1','oldest',(3,1)))
REFILL = Capture(1,0,3,7,service=('1','1'),
                 peer=('rr',8,0,2,0,2,'0'*15+'1','ordered',(2,1),'buffer'))
BURST = Capture(2,1,18,79,resets=(68,134,148),service=('00001','000000100000'),
                peer=('rr',20,8,39,0,4,'000001000','oldest',(39,1,1,1)))


def raw(source,cfg,binary):
    args,opts,_ = source
    return run(*args,**opts,observe='data',binary=binary,capture=cfg.prefix(),
               service=cfg.service,peer=cfg.peer)


def build_fault(folder, *, stale=False):
    # Only the throwaway build may change a stalled response.
    path = Path(folder)/'src'
    shutil.copytree(ROOT/'src',path)
    header = path/'two_clients.hpp'
    rule = 'if (held>=0) return held;'
    code = header.read_text()
    replacement = '// Intentionally reselect every edge.'
    if stale:
        # A lost data write on refill advances ownership but retains old bits.
        rule = 'output=head.data;'
        replacement = 'if (!fire) output=head.data;'
    require(code.count(rule)==1,'fault target changed')
    header.write_text(code.replace(rule,replacement))
    binary = path/'mutant'
    subprocess.run([*shlex.split(os.environ.get('CXX','c++')),'-std=c++17','-O2',
                    '-DARRAYSCOPE_RESIDUE22','-DARRAYSCOPE_COUPLED',
                    str(path/'split_k.cpp'),'-o',str(binary)],check=True)
    return binary


def visibility(source,binary):
    # Count only activated faults. A missed write needs a drain and refill.
    leads = Counter()
    for depth in range(1,9):
        for period in range(1,33):
            peer = ('rr',8,0,2,0,depth,'0'*(period-1)+'1','ordered',(2,1),'buffer')
            cfg = replace(REFILL,peer=peer)
            job = raw(source,cfg,binary)
            report = audit(export(job,cfg))
            # When a transfer and a refill coincide, owner advances while
            # the captured word still belongs to the preceding transaction.
            pairs = list(zip(job['peer_sink'],job['peer_storage'],strict=True))
            refill = next((i for i,(h,r) in enumerate(pairs) if h[2] and r[1]>=0),None)
            wrong = [i for i,(h,_) in enumerate(pairs) if h[0]>=0 and h[1]!=0xa50000ff+255*h[0]]
            if refill is None:
                require(report.status=='match' and not wrong,'unexpected fault')
                continue
            require(report.edge==refill and set(report.changes)=={'output_word'},'wrong detection')
            require(wrong[0]==refill+1,'wrong offer timing')
            first = next(i for i in wrong if pairs[i][0][2])
            leads[first-refill]+=1
    require(leads=={2:7,**{i:8 for i in range(3,33)}},'changed visibility sweep')
    print(sum(leads.values()),'of 256 runs exercised a stale refill,',
          min(leads),'to',max(leads),'clocks before the first bad acceptance')


def generate():
    source = workload()
    with TemporaryDirectory() as folder:
        mutant = build_fault(folder)
        data = {}
        for name,cfg in [('tiny',TINY),('burst',BURST)]:
            good = measure(*source,cfg,BINARY)
            bad = raw(source,cfg,mutant)
            data[name] = export(good,cfg)
            data[name+'Fault'] = export(bad,cfg)
            require(audit(data[name]).status=='match','clean capture failed')
            report = audit(data[name+'Fault'])
            require(report.status=='mismatch' and 'return_id' in report.changes,'missed switch')
            require(audit(report.prefix)==report,'prefix did not reproduce')
            try:
                verify(bad,source[2],cfg)
            except ValueError as error:
                require(str(error)==f'clock {report.edge} incorrect peer service','checker disagrees')
            else:
                raise ValueError('accepted faulty build')
            if name=='tiny':
                require(report.edge==3 and report.changes=={'return_id':[1,0]},'wrong witness')
                require(good['c']==bad['c'] and good['coupled']==bad['coupled'],'trace changed')
                accepted = lambda j: [(t,r[:2]) for t,r in enumerate(j['peer_sink']) if r[2]]
                require(accepted(good)==accepted(bad),'sink changed')
            print(name,len(good['peer']),len(bad['peer']),report.edge,report.changes,flush=True)
    # At edge 27 the trace reader is idle. Compare exactly the same
    # no-reset run against a plan with a reset, with and without the probe.
    idle = replace(TINY,resets=(27,))
    plain = measure(*source,TINY)
    for name in ('silent','probed'):
        data[name] = export(plain,idle,workload=source[:2],record_reset=name=='probed')
    require(audit(data['silent']).status=='match','unexpected port activity')
    probe = audit(data['probed'])
    require(probe.edge==27 and probe.changes=={'reset':[1,0]},'wrong reset witness')
    reset = replace(TINY,resets=(6,))
    for name,observed,plan in [('missingRetry',TINY,reset),('extraRetry',reset,TINY),
                               ('plannedRetry',reset,reset)]:
        job = measure(*source,observed,BINARY)
        require(audit(export(job,observed)).status=='match','inconsistent port capture')
        data[name] = export(job,plan,workload=source[:2])
        report = audit(data[name])
        if observed==plan:
            require(report.status=='match','rejected planned retry')
        else:
            require(report.edge==7 and 'issue' in report.changes,'missed issue difference')
            require(audit(report.prefix)==report,'plan lost in prefix')
        print(name,report.status,report.edge,report.changes)
    with TemporaryDirectory() as folder:
        good = measure(*source,REFILL)
        mutant = build_fault(folder,stale=True)
        visibility(source,mutant)
        bad = raw(source,REFILL,mutant)
        require(good['c']==bad['c'] and good['peer']==bad['peer'],'unexpected traffic change')
        for name,job in [('refill',good),('refillFault',bad)]:
            data[name] = export(job,REFILL,workload=source[:2],record_reset=True)
        require(audit(data['refill']).status=='match','clean refill failed')
        report = audit(data['refillFault'])
        require(report.edge==15 and report.changes=={'output_word':[0xa50001fe,0xa50000ff]},
                'missed stale refill')
        require(audit(report.prefix)==report,'refill prefix changed')
        for k in (0,2):
            require([r[k] for r in good['peer_sink']]==[r[k] for r in bad['peer_sink']],
                    'unexpected ID or acceptance change')
        changed = [t for t,(a,b) in enumerate(zip(good['peer_sink'],bad['peer_sink'],strict=True)) if a!=b]
        require(changed[0]==16 and sum(good['peer_sink'][t][2] for t in changed)==7,
                'wrong downstream effect')
        print('Stale refill at',report.edge,'first incorrect offer at',changed[0],
              'first incorrect acceptance at',next(t for t in changed if good['peer_sink'][t][2]))
    return 'const peerAuditData = '+json.dumps(data,separators=(',',':'))+';\n'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group()
    action.add_argument('--write',action='store_true')
    action.add_argument('--check',type=Path)
    action.add_argument('--export',choices=('tiny','burst','tinyFault','burstFault',
                                            'missingRetry','extraRetry','plannedRetry','silent','probed',
                                            'refill','refillFault'))
    parser.add_argument('--prefix',type=Path,help='create a new CSV ending at the first mismatch')
    args = parser.parse_args()
    if args.prefix and not args.check:
        parser.error('--prefix requires --check')
    if args.check:
        try:
            with args.check.open('rb') as f:
                report = audit(f.read(LIMIT+1).decode('ascii'))
            if report.prefix and args.prefix:
                with args.prefix.open('x',encoding='ascii',newline='') as f:
                    f.write(report.prefix)
        except (OSError,ValueError) as error:
            print('Input or file error',error,file=sys.stderr)
            return 2
        print(json.dumps(dict(status=report.status,edge=report.edge,changes=report.changes)))
        return {'match':0,'mismatch':1,'prefix':3}[report.status]
    if args.export:
        data = json.loads(DATA.read_text().removeprefix('const peerAuditData = ').removesuffix(';\n'))
        sys.stdout.write(data[args.export])
        return 0
    js = generate()
    if args.write:
        DATA.write_text(js)
    else:
        require(DATA.read_text()==js,'stale capture data')
    return 0


if __name__=='__main__':
    sys.exit(main())
