import itertools
import random
import subprocess
import unittest

from examples.tap_plan import HERE, ROOT, certify, requirements, shallow
from verify import pins
from verify.phase_evidence import diagnose


def capture(side, source, mode, status=0):
    p = subprocess.run([ROOT/'build/replay',str(side),'--'+mode], input=source, text=True,
                       capture_output=True,timeout=10)
    if p.returncode!=status or (status and p.stdout):
        raise AssertionError((p.returncode,p.stderr,p.stdout[:120]))
    return p.stdout


def tile(h,w,k,mask):
    values = [-128,0,127,0]
    return dict(a=[[values[(r+q)%4] for q in range(k)] for r in range(h)],
                b=[[values[(q-c)%4] for c in range(w)] for q in range(k)], enable=mask)


class TapTests(unittest.TestCase):
    def check_epochs(self, side, epochs):
        case = dict(size=side,epochs=epochs)
        source = pins.vectors(case)
        expected = ''.join('0'+e['enable'] for e in epochs)+'\n'
        for mode in ('fixed','planned'):
            self.assertEqual(capture(side,source,mode),expected)

    def test_reset_and_incomplete(self):
        # Interrupt before, on and after the depth becomes observable.
        for p in (1,2,3,5,8,16):
            self.check_epochs(p,[tile(p,p,1,'10'*(2*p-1)),tile(1,1,1,''),
                                 tile(p,1,2,''),tile(1,p,7,'0'*12),
                                 tile(p,p,3,'1101'),tile(p,p,3,'111001' if p>1 else '11100'),
                                 tile(p,p,3,'1110011' if p>1 else '11100'),tile(1,p,128,'01'*(127+p))])

    def test_all_short_masks(self):
        epochs = []
        for n in range(8):
            for bits in itertools.product('01',repeat=n):
                if bits.count('1')<=5:
                    epochs.append(tile(3,3,1,''.join(bits)))
        self.check_epochs(3,epochs)

    def test_random_clipping(self):
        rng = random.Random(608)
        for p in range(3,17):
            epochs = []
            for i in range(10):
                h,w = rng.randint(1,p),rng.randint(1,p)
                k = rng.randint(1,min(h,w))
                mask = ''.join('0'*rng.randrange(3)+'1' for _ in range(h+w+k-2))+'00'
                epochs.append(tile(h,w,k,mask))
            self.check_epochs(p,epochs)

    def test_both_faults_and_missing_samples(self):
        requested = dict(size=3,epochs=[tile(3,3,1,'111011')])
        moved = dict(size=3,epochs=[tile(3,3,1,'111101')])
        observed = capture(3,pins.vectors(moved),'phase').strip()
        for source, label in ((requested,'bit'),(moved,'shift')):
            for mode in ('planned','fixed'):
                pulses = capture(3,pins.vectors(source),mode).strip()
                for erased in [(),(4,),(5,),(4,5)]:
                    data = ''.join('?' if i in erased else c for i,c in enumerate(pulses))
                    verdict = diagnose(requested,observed,data,'covered')['verdict']
                    self.assertEqual(verdict,'ambiguous' if len(erased)==2 else label)
                self.assertEqual(diagnose(requested,observed,pulses[:-1]+'0','covered')
                                 ['verdict'],'inconsistent')
        for name,data in shallow().items():
            self.assertEqual((HERE/name).read_text(),data)

    def test_invalid_frames(self):
        clean = (HERE/'tap-request.txt').read_text()
        for mode in ('planned','fixed'):
            for source in (clean+'0\n',clean[:-1],clean.replace('1 0 3 3','0 0 3 3'),
                           clean.replace('0 0 3 3','0 0 3 2'),
                           clean.replace('0 0 3 3 0 0','0 0 3 3 1 0')):
                capture(3,source,mode,2)

    def test_reject_bad_certificates(self):
        needs = list(requirements(3,3,1))
        self.assertEqual(needs,[{(1,2),(2,1)}])
        for points in ([],[(0,0)],[(1,2),(1,2)],[(1,2),(2,1)]):
            with self.assertRaises(ValueError):
                certify(points,needs)

    def test_brute_force_small_rectangles(self):
        for h,w,k in itertools.product(range(1,6),range(1,6),range(1,5)):
            needs = list(requirements(h,w,k))
            cells = set().union(*needs)
            minimum = next(n for n in range(len(cells)+1)
                           if any(all(not s.isdisjoint(choice) for s in needs)
                                  for choice in itertools.combinations(cells,n)))
            self.assertEqual(minimum,max(0,(min(h,w)-2)//k))
