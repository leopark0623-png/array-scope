"""Independent clock map, observation limits and bit recording contract."""
import itertools
import json
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from examples.mesh_phase_study import HERE, ROOT, jobs, stream
from test_stream import oracle
from verify import mesh_phase as phase, pins, replay


class PhaseTest(unittest.TestCase):
    def test_schedule_and_coverage(self):
        results = json.loads((HERE/'phase-data.js').read_text().split('=',1)[1].strip()[:-1])
        self.assertEqual([r['name'] for r in results],['signed','varying','constant','zero'])
        for (key,a,b),r in zip(jobs(),results):
            trace = oracle(a,b,3,'snake',2,4,12,1,'101','001',-1)[2]
            self.assertEqual(trace,stream(a,b)['trace'])
            windows = [i for i,(x,y) in enumerate(zip(trace,trace[1:]))
                       if x['tile']==y['tile'] and {x['phase'],y['phase']}=={'mac','stall'}]
            self.assertEqual(len(windows),18)
            self.assertEqual(windows,[t['window'][1]['clock'] for t in r['trials']])
            self.assertEqual(r['totals'],dict(valid=10,data=18 if key in ('signed','varying')
                                              else 10 if key=='constant' else 0,
                                              sums=18 if key in ('signed','constant') else 0,
                                              full=10 if key=='zero' else 18,phase=18))

    def test_identical_csv(self):
        a,b = [(HERE/f'phase-{key}.txt').read_text() for key in ('request','early')]
        self.assertNotEqual(a,b)
        self.assertEqual(replay.drive(3,a),replay.drive(3,b))
        x,y = phase.drive(3,a),phase.drive(3,b)
        self.assertEqual([i for i in range(len(x)) if x[i]!=y[i]],[9])
        result=phase.compare(replay.decode(3,a),y)
        self.assertEqual(result['first'],dict(clock=9,epoch=0,local=9,requested=0,decoded=1))
        self.assertEqual(result['differences'],2)
        self.assertEqual(result['recovered'],[e['enable'] for e in replay.decode(3,b)['epochs']])

    def test_holds_and_resets(self):
        # Include truncated tiles, leading holds and consecutive clears.
        for p in (1,2,3,7,16):
            for h,w,k in [(1,1,3),(1,p,1),(p,1,2),(p,p,4)]:
                epoch=dict(a=[[-128]*k]*h,b=[[127]*w]*k)
                masks=['','0','1','', '0'+'100'*(k+h+w-2)]
                if p<4:
                    masks += [''.join(m) for m in itertools.product('01',repeat=7)
                              if m.count('1')<=k+h+w-2]
                case=dict(size=p,epochs=[dict(epoch,enable=m) for m in masks])
                bits=phase.drive(p,pins.vectors(case))
                result=phase.compare(case,bits)
                self.assertEqual(result['recovered'],masks)
                self.assertEqual(result['differences'],0)

    def test_invalid_data(self):
        case=dict(size=1,epochs=[dict(a=[[1]],b=[[0]],enable='10')]*2)
        for bits in ('','01101','0110110','011011\n\n','011111','00001x','011011\r'):
            with self.assertRaises(ValueError):
                phase.compare(case,bits)
        self.assertIsNone(phase.compare(case,'011011\r\n')['first'])
        for flag,extra in [('--phase','extra\n'),('--unknown','')]:
            result=subprocess.run([ROOT/'build/replay','1',flag],text=True,capture_output=True,
                                  input=pins.vectors(case)+extra)
            self.assertEqual((result.returncode,result.stdout),(2,''))

    def test_recording_ambiguity(self):
        # A flipped bit can mimic a real swap. No integrity claim is made.
        case=dict(size=1,epochs=[dict(a=[[2]],b=[[3]],enable='10')])
        other=dict(size=1,epochs=[dict(a=[[2]],b=[[3]],enable='01')])
        on_time=phase.drive(1,pins.vectors(case))
        late=phase.drive(1,pins.vectors(other))
        self.assertEqual(on_time[:1]+'0'+on_time[2:],late)
        self.assertEqual(phase.compare(case,late)['recovered'],['01'])
        # Different data, same timing bit stream.
        other['epochs'][0].update(a=[[-128]],enable='10')
        self.assertEqual(phase.drive(1,pins.vectors(other)),on_time)
        self.assertNotEqual(replay.drive(1,pins.vectors(case)),replay.drive(1,pins.vectors(other)))

    def test_cli(self):
        command=[sys.executable,'-B','-m','verify.mesh_phase','3',HERE/'phase-request.txt']
        with TemporaryDirectory() as folder:
            path=Path(folder)/'capture.bits'
            for bits,code in [(None,0),(phase.drive(3,(HERE/'phase-early.txt').read_text()),1),
                              ('0'*60+'x',2)]:
                if bits:
                    path.write_text(bits)
                args=command+(['--compare',path] if bits else [])
                p=subprocess.run(args,cwd=ROOT,capture_output=True,text=True)
                self.assertEqual(p.returncode,code,p.stderr)
                if code==2:
                    self.assertEqual(p.stdout,'')
                else:
                    self.assertEqual(json.loads(p.stdout)['differences'],2*code)
