"""Independent finite certificates and streaming replay for two switch directions."""
from itertools import combinations,product
import subprocess
import unittest

from examples.calendar_switch import timeline
from examples.sample_time import (ROOT,TRAIN,audit,calendar,compare,compile_all,joint,
                                  lookup,parse,payload,select,source,stationary,table)
from test_pause_frontier import optimum


class SampleTime(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.c=table(),stationary()
        cls.outputs={job:joint(cls.c,job) for job in range(3,18)}
        cls.selected=select(compile_all(cls.c),cls.outputs)

    def test_replay(self):
        scan=[compare(self.outputs[j]) for j in range(3,18)]
        normal,_=audit(self.c,self.selected)
        stress,_=audit(self.c,self.selected,True)
        self.assertEqual(normal['original'][0],[750,1288])
        self.assertEqual(normal['bit'],[[588,1288],[612,1806],[754,1584],[812,1680]])
        self.assertEqual(normal['bins'][0],[588,1156])
        self.assertEqual(stress['bit'][0],[1116,1344])
        page=(ROOT/'sample-time.html').read_text()
        self.assertEqual(page.split('id="data">')[1].split('</script>')[0],
                         payload(self.c,self.selected,scan,normal,stress))

    def test_cpp(self):
        readings=[-1,1,879,880,895,896,911,912,927,928,943,944,959,960,975,976,65535]
        for job,raw in self.outputs.items():
            policies=parse(raw)
            self.assertEqual(sum(cap==0 for cap,_ in policies),33)
            result=subprocess.check_output([ROOT/'build/test-pause-history',str(job)],
                                           text=True,input=raw)
            it=iter(result.splitlines())
            for policy in policies.values():
                for a,b in product(readings,repeat=2):
                    x,y,*plan=map(int,next(it).split())
                    self.assertEqual((x,y),(a,b))
                    self.assertEqual(tuple(plan),lookup(policy,a//16,b//16))
            self.assertIsNone(next(it,None))

    def test_invalid(self):
        base=source(self.c)
        extra=' '.join(str(r[3]) for r in self.c[0])
        for tail in ['',extra,extra+' 2',extra+' 18',extra+' 11 0','0 '+extra+' 11']:
            self.assertEqual(subprocess.run([ROOT/'build/pause-frontier','--joint'],
                                            input=base+tail,text=True).returncode,2)

    def eliminate(self,job,key,window,full,cases,exact=False):
        paths=list(combinations(range(19,64),3))
        for start,p,cut,count in cases:
            rows=calendar(self.c,start,cut)
            sample=timeline(rows,p,True,paths[0])
            reports=[sample[i-1][1] for i in (job,18)]
            if exact:
                self.assertTrue(all(abs(x-y)<=2 for x,y in zip(key,reports)))
            else:
                self.assertEqual(tuple(x//16 for x in reports),key)
            limit=optimum(rows,p)+(window if p in TRAIN else full)
            paths=[z for z in paths if timeline(rows,p,True,z)[-1][2]+1-p<=limit]
            self.assertEqual(len(paths),count)
        self.assertFalse(paths)

    def test_six(self):
        self.eliminate(6,(886,890),611,None,[(0,2016,63,145),(1,2015,3,8),
                                             (1,2016,11,2),(1,2016,12,0)],True)

    def test_eleven(self):
        self.eliminate(11,(55,55),588,1155,[
            (1,2015,5,1560),(0,2015,64,285),(1,2015,7,100),(0,1059,64,52),
            (1,183,5,29),(0,711,46,18),(0,169,62,11),(0,2015,37,8),
            (0,1121,64,5),(1,2015,8,4),(0,209,47,3),(0,1723,48,2),
            (1,1239,9,1),(1,527,16,0)])

    def test_fifteen(self):
        self.eliminate(15,(55,60),551,None,[(1,2016,6,7),(1,2016,2,0)])

    def test_flight(self):
        cases=[('original',0,2017,64,64,750),('bit',0,2017,64,64,486),
               ('bit',0,2017,16,32,1116),('bit',0,169,57,64,1288),
               ('bins',0,1059,64,64,1156),('tight',1,2016,2,64,552)]
        for name,o,p,cut,back,expected in cases:
            rows=calendar(self.c,o,cut,back)
            job,policy=self.selected[name]
            base=timeline(rows,p,True,(19,20,21))
            a,b=((base[j-1][1]+2)//16 for j in (job,18))
            plan=lookup(policy,a,b)
            actual=timeline(rows,p,True,plan,self.c)
            self.assertEqual(actual[-1][2]+1-p-optimum(rows,p),expected)
