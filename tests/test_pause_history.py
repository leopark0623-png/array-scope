"""Use independent forward search for the lower bound and direct C++ batch checks."""
from itertools import combinations,product
import subprocess
import unittest

from examples.pause_history import (ROOT, audit, batch, compile_all, lookup, parse,
                                    source, stationary, table, playback)
from examples.calendar_switch import timeline
from test_pause_frontier import optimum


class History(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.c=table(),stationary()
        cls.raw=compile_all(cls.c)
        cls.p=parse(cls.raw)

    def test_bound(self):
        # Same bin pair even with zero errors. Keep all feasible triples.
        paths=list(combinations(range(19,64),3))
        for p,c,left in [(2015,6,1560),(2015,7,416),(2015,8,331),(2017,11,153),
                         (2017,12,9),(2017,14,4),(319,2,2),(399,2,1),(73,6,0)]:
            rows=batch(self.c,1,c)
            trace=timeline(rows,p,True,paths[0])
            self.assertEqual((trace[5][1]//16,trace[17][1]//16),(57,55))
            limit=optimum(rows,p)+(588 if p>=2015 else 1279)
            paths=[path for path in paths if timeline(rows,p,True,path)[-1][2]+1-p<=limit]
            self.assertEqual(len(paths),left)

    def test_masks_and_dropouts(self):
        masks={'0'+''.join(x) for x in product('01',repeat=5)}
        for cap,bit,full,single in [(572,1498,1416,1704),(588,1280,1280,1350)]:
            self.assertEqual({name for k,name in self.p if k==cap},masks|{'full'})
            self.assertEqual(min(self.p[cap,m][2][0][1] for m in masks),bit)
            self.assertEqual(self.p[cap,'full'][2][0],(cap,full))
            self.assertEqual(self.p[cap,'000011'][2],
                             [(cap,bit),(cap,single),(1106,1236),(1128,1260)])
            for m,count in [('000011',21),('full',46)]:
                self.assertEqual(len(self.p[cap,m][1]),count)

    def test_cpp_controller(self):
        lines=subprocess.check_output([ROOT/'build/test-pause-history'],input=self.raw,text=True)
        it=iter(lines.splitlines())
        readings=[-1,1,879,880,895,896,911,912,927,928,943,944,959,960,975,976,65535]
        for policy in self.p.values():
            for a,b in product(readings,repeat=2):
                u,v,*plan=map(int,next(it).split())
                self.assertEqual((a,b),(u,v))
                self.assertEqual(tuple(plan),lookup(policy,a//16,b//16))
        self.assertIsNone(next(it,None))

    def test_bad_input(self):
        raw=source(self.c)
        for args,data in [(['--unknown'],raw),(['--history'],raw+'18'),
                          (['--history'],'880 '+raw.split(' ',1)[1]),(['--history'],'')]:
            self.assertEqual(subprocess.run([ROOT/'build/pause-frontier',*args],
                                            input=data,text=True).returncode,2)

    def test_frozen_transfer(self):
        rev,_=audit(self.c,self.p)
        page=(ROOT/'pause-history.html').read_text()
        self.assertEqual(page.split('id="data">')[1].split('</script>')[0],
                         playback(self.c,self.p,rev))
        for cap,values in [(572,[1740,1524,1524]),(588,[1350,1288,1332])]:
            for m,peak in zip(('000000','000011','full'),values):
                self.assertEqual(rev[cap,m][0],(750,peak))

    def test_flights(self):
        cases=[(1,73,6,588,0,1280),(1,461,5,572,2,1498),
               (0,609,61,588,2,1288),(0,559,62,572,2,1524),
               (1,300,2,572,-2,782),(0,2017,64,588,-2,750)]
        for initial,phase,cut,cap,error,loss in cases:
            rows=batch(self.c,initial,cut)
            trace=timeline(rows,phase,True,(19,20,21))
            a,b=((trace[i][1]+error)//16 for i in (5,17))
            plan=lookup(self.p[cap,'000011'],a,b)
            actual=timeline(rows,phase,True,plan,self.c)
            self.assertEqual(actual[-1][2]+1-phase-optimum(rows,phase),loss)
