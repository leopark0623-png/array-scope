"""Sampling, cancellation, observability and counterexamples on a single return port."""
from copy import deepcopy
import csv
import unittest

import test_model
from examples.launch_study import capture, stimulus
from examples.offer_study import CASES, GRID, HERE, discriminate, study
from verify import residency, stores
from verify.prediction import decisions

EXE = test_model.EXE


class OfferTests(unittest.TestCase):
    def test_indistinguishable_flights(self):
        ordinary,delayed = discriminate(EXE)
        self.assertEqual([len(set(r[1] for r in trial)) for trial in (ordinary,delayed)],[62,64])
        self.assertEqual([r[2] for r in ordinary[:4]],[9,9,9,10])
        self.assertEqual([r[2] for r in delayed[:4]],[7,8,9,10])
        # Independent decoder using the observed issue and reply trace only.
        for k in range(1,65):
            f = (1,)*6+(k,)+(1,)*57
            _,_,run = capture(EXE,8,f,'1100',0,7,0,False,(5,))
            observed = next(t for t,act,tag,slot,*_ in run['wire']
                            if slot==0 and act in ('hold','take'))
            self.assertEqual(observed-6,k)

    def test_queue_and_lost_information(self):
        row,details,runs = study(EXE,404)
        self.assertEqual(row[10:15],[36,39,39,36,36])
        self.assertEqual(details['offer'][0][1],[6,7,9,9,9,3,1])
        self.assertEqual(runs['clear']['training'][:2],[[8,5,1],[9,6,0]])
        self.assertEqual(study(EXE,444)[0][10:15],[116,87,87,116,85])

    def test_hold_reset_and_reused_slot(self):
        args = (8,(1,),'0001',7,2,1,True)
        for mode in ('offer','clear'):
            run = capture(EXE,*args,predict=(0,4),sample=mode)[2]
            self.assertEqual([e[0] for e in run['wire'] if e[1]=='drop'],[11,15])
            self.assertEqual(run['training'][0],[19,15,1])
            self.assertEqual(next(e for e in decisions(run) if e[0]>7)[1:3],(0,0))

    def test_no_training_while_held(self):
        args = (8,(1,),'0001',0,2,1,True)
        run = capture(EXE,*args,predict=(0,0),sample='offer')[2]
        self.assertEqual(run['training'][:2],[[7,5,1],[11,6,2]])
        self.assertEqual(list(decisions(run))[1:3],[(6,0,0,'issue'),(7,1,0,'issue')])
        # Eligibility to train is based on launch, even across a long hold.
        late = capture(EXE,*args,predict=(7,0),sample='offer')[2]
        self.assertEqual(late['training'][0],[15,7,5])

    def test_clipping_and_compatibility(self):
        args = (8,(12,),'1',0,2,0,True)
        run = capture(EXE,*args,predict=(0,0),sample='clear')[2]
        self.assertEqual(run['training'][0],[17,5,7])
        self.assertEqual(capture(EXE,*args,predict=(1,4),sample='accept')[2],
                         capture(EXE,*args,predict=(1,4))[2])

    def test_tamper(self):
        args = CASES[404][0]
        run = capture(EXE,*args,predict=(1,0),sample='clear')[2]
        jobs = stores.jobs_from(stimulus(*args)[0],2)
        for key,value in [('training',[]),('sample_at','offer'),('sample_at',False)]:
            with self.assertRaises(ValueError):
                residency.check(dict(run,**{key:value}),jobs)
        for index,value in enumerate((7,6,True)):
            bad = deepcopy(run)
            bad['training'][0][index] = value
            with self.assertRaises(ValueError):
                residency.check(bad,jobs)

    def test_bad_options(self):
        raw,flags = stimulus(*CASES[404][0])
        for extra in ('--sample-at offer','--predict-from 1 --sample-at due',
                      '--sample-at clear --predict-from 0 --sample-at offer'):
            proc = test_model.invoke(raw,*flags,*extra.split())
            self.assertEqual((proc.returncode,proc.stdout),(2,''))

    def test_changed_future(self):
        for mode in ('offer','clear'):
            for t in range(6,22):
                runs = []
                for f,m in [((1,4),'1100'),((1,4)*32,'1100'*16)]:
                    if len(f)>2:
                        f,m = f[:t]+(5,)*(64-t),m[:t]+'1'*(64-t)
                    run = capture(EXE,8,f,m,0,2,0,True,predict=(0,4),sample=mode)[2]
                    runs.append([[x for x in run[k] if x[0]<t]
                                 for k in ('issue_audit','wire','training')])
                self.assertEqual(*runs)

    def test_grid(self):
        with (HERE/'offer.csv').open() as f:
            rows = list(csv.DictReader(f))
        with (HERE/'predict.csv').open() as f:
            old = list(csv.DictReader(f))
        self.assertEqual((len(old),len(rows)),(504,792))
        self.assertFalse({x[0] for x in GRID[504:]} & {x[0] for x in CASES})
        for i,r in enumerate(rows):
            if i<504:
                self.assertEqual([r[k] for k in ('immediate','accept','offline')],
                                 [old[i][k] for k in ('immediate','feedback','offline')])
            if r['flight'] in ('1-1','1','3'):
                self.assertEqual(r['clear'],r['immediate'])
            self.assertEqual(r['clear_wrong'],'0')
            self.assertGreaterEqual(min(int(r[k]) for k in ('accept','offer','clear')),
                                    int(r['offline']))
