import json
import subprocess
import unittest

from examples.retry_integrity_scan import (ALPHABET, BINARY, MASK, PAGE, SPARSE,
                                           decode, pack, profiles, saved_groups, square_free)


class RetryIntegrityTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        html = PAGE.read_text(encoding='utf-8')
        cls.groups = saved_groups(html)
        cls.rows = json.loads(html.split('id="observations">')[1].split('</script>')[0])
        cls.cases = [scenario for scenario,_,_ in profiles()]

    def report(self,delay,phase,length,a,b,side=0):
        line = subprocess.check_output([BINARY],input=f'{delay} {phase}\n',text=True)
        truth,*items = map(int,line.split())
        size = len(self.cases)
        j = self.cases.index((length,a,b))
        left,right = (items[0 if side else j],items[size+(j if side else 0)])
        times = f'{left&MASK:030b}{right&MASK:030b}'
        return truth,(left if not side else right)>>30,times

    def test_smallest_alphabet(self):
        self.assertIsNone(square_free(length=4,alphabet='01'))
        tags = square_free()
        self.assertEqual(tags,'010201202101201')
        for i in range(15):
            for n in range(1,1+(15-i)//2):
                self.assertNotEqual(tags[i:i+n],tags[i+n:i+2*n])

    def test_false_matches(self):
        for delay,phase,n,a,b,side,truth,wrong,flags in [
                (25,0,1,1,15,0,0,1,7), (56,11,2,1,3,0,2,1,6),
                (41,9,4,5,1,0,0,5,4), (33,41,7,8,1,1,8,0,7)]:
            actual,errors,bits = self.report(delay,phase,n,a,b,side)
            self.assertEqual((actual,errors),(truth,flags))
            self.assertEqual(decode(self.groups,'00'+bits)['candidates'],[wrong])
            frame = ('01' if side else '10')+bits
            self.assertEqual(decode(self.groups,frame)['state'],'reject')

    def test_unchanged_samples(self):
        truth,bad,word = self.report(25,0,1,3,4)
        self.assertEqual((truth,bad),(0,7))
        self.assertEqual(word,self.report(25,0,0,0,0)[2])
        self.assertEqual(decode(self.groups,'10'+word)['candidates'],[])

    def test_swap_outside_contract(self):
        # Exchange direct observations 11 and 14, which carry the same tag.
        tags = square_free()
        self.assertEqual(tags[10],tags[13])
        times = list(map(ALPHABET.index,self.rows[0]))
        self.assertEqual(times[30],0)
        times[10],times[13] = times[13],times[10]
        bits = ''.join(f'{pack([times[p+i-1] for p in SPARSE]):030b}' for i in (0,15))
        self.assertEqual(decode(self.groups,'00'+bits)['candidates'],[8])

    def test_missing_and_bad_inputs(self):
        for line in ('24 0','65 63','25 -1','25 64','25','25 0 extra','','25 x'):
            run = subprocess.run([BINARY],input=line+'\n',capture_output=True,text=True)
            self.assertEqual((run.returncode,run.stdout),(2,''))
        for word in ('','1'*61,'11'+'0'*59+'z','0'*63):
            with self.assertRaises(ValueError):
                decode(self.groups,word)
        self.assertEqual(decode(self.groups,'0'*62)['state'],'unknown')
        self.assertEqual(decode({},'11'+'0'*60)['runs'],['direct','registered'])
