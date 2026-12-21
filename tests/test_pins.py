"""Exercise retained handoffs, interrupted tiles, held offers and packed stimuli."""
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'examples'))
from test_model import EXE, invoke
from pin_study import record, JOBS
from retain_study import JOBS as DEMO, flags, inputs, OPTS
from verify import edges, pins
from verify.lineage import locate


class PinTests(unittest.TestCase):
    def test_extremes_and_inactive_lanes(self):
        case = dict(size=16,epochs=[dict(a=[[1]],b=[[1]],enable='')]*2+[
            dict(a=[[-128,127],[127,0]],b=[[-1,127],[-128,1]],enable='0101110'),
            dict(a=[[-128]*128]*16,b=[[-128]*16]*128,enable='1'*158)])
        src = pins.vectors(case)
        probe = pins.verify_boundary(case,src)
        self.assertIn('0 1 2 2 1 1 80 ff',src)
        self.assertIn('2097152',probe)
        self.assertEqual(src.splitlines()[4],'0 0 2 2 0 0 0 0')

    def test_reject_bad_pins(self):
        case = dict(size=1,epochs=[dict(a=[[-1]],b=[[0]],enable='10')])
        good = pins.vectors(case)
        pins.verify_boundary(case,good)
        for bad in [good[:-1],good+'\n',good.replace('ff','xx'),good.replace('ff','100'),
                    good.replace('ff','0ff'),good.replace('ff','FF'),good.replace('3\n','2\n'),
                    good[:-2]+'1\n']:
            with self.assertRaises(ValueError):
                pins.verify_boundary(case,bad)
        for i in range(8):
            lines = good.splitlines()
            row = lines[2].split()
            row[i] = '0' if row[i]!='0' else '1'
            lines[2] = ' '.join(row)
            with self.subTest(field=i),self.assertRaises(ValueError):
                pins.verify_boundary(case,'\n'.join(lines)+'\n')

    def test_every_reset_through_missed_update(self):
        seen = set()
        for reset in range(33,94):
            proc = invoke(inputs(DEMO),*flags(OPTS,reset),'--inspect','1','--tap','1')
            self.assertEqual(proc.returncode,0,proc.stderr)
            run = json.loads(proc.stdout)
            report,_,_ = pins.replay(run,DEMO)
            self.assertIsNone(report['first'])
            self.assertEqual(report['tap']['input_errors']+report['tap']['latch_errors'],0)
            stream = report['stream']
            self.assertEqual([t for t in stream['absolute'] if t is not None],
                             [f['cycle'] for f in run['inspection']])
            self.assertEqual(stream['tiles'][-1]['generation'],2 if reset<93 else 1)
            seen.update(e['phase'] for e in run['trace'] if e['generation']==1)
        self.assertTrue({'load','mac','store','commit','reset'}<=seen)

    def test_source_across_store_and_drain(self):
        for run,cycle,accepted in [(record(EXE),368,365),
                                   (record(EXE,'000111',(0,1,2),335),366,339)]:
            frame = next(f for f in run['inspection'] if f['cycle']==cycle)
            frame['cells'][0][4] += 1
            result,_,_ = pins.replay(run,JOBS)
            stream = result['stream']
            self.assertEqual(stream['absolute'][result['first']['clock']],cycle)
            self.assertEqual(result['mismatches'],1)
            src = stream['issue']['sources']['B']
            self.assertEqual((src['accepted'],src['coord'],src['byte']),(accepted,[0,0],83))
            if accepted==365:
                self.assertEqual(src['offer'],332)
            self.assertEqual(run['trace'][accepted]['phase'],'drain' if accepted==365 else 'store')

    def test_reject_invalid_grants_and_stale_data(self):
        for tick,k,v in [(333,'contended',False),(333,'ready',True),(334,'data','ff'),
                         (334,'panel','A'),(335,'offset',1)]:
            r = record(EXE)
            r['trace'][tick]['input'][k] = v
            with self.subTest(tick=tick,k=k),self.assertRaises(ValueError):
                locate(r,JOBS)
        r = record(EXE,'000111',(0,1,2),335)
        del r['trace'][339]['input']
        with self.assertRaises(ValueError):
            locate(r,JOBS)
        r = record(EXE)
        r['trace'][265]['generation'] = 0
        with self.assertRaises(ValueError):
            locate(r,JOBS)

    def test_preserve_holds_and_interrupted_tiles(self):
        run = record(EXE)
        result,packed,_ = pins.replay(run,JOBS)
        self.assertEqual(len(result['frames']),65)
        self.assertEqual(result['stream']['absolute'].count(None),13)
        rows = packed.splitlines()[1:]
        holds = [i for i,f in enumerate(result['frames']) if f[1]=='0']
        self.assertTrue(holds)
        for t in holds:
            self.assertEqual(rows[t].split()[4:],['0']*4)
            self.assertEqual(result['frames'][t][3],result['frames'][t-1][3])
