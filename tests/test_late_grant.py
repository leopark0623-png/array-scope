"""Late admission, arithmetic phase wrap and exact interruption boundaries."""
import subprocess
import unittest

import batch_pair
from decision_work import FULL, check_prefix, cost
from late_grant import capture, experiment, finish, fresh, replay, run, sync, witness
from test_tile_forecast import rectangles, validate


class Late(unittest.TestCase):
    def test_previous_loss(self):
        case = witness()
        for space in (16,17,23,57):
            old,new,compact = replay(case,3,space)
            self.assertEqual(old[:2],{16:[496,431],17:[552,479]}.get(space,[530,479]))
            self.assertEqual(new,[499,431,1,1,6] if space<54 else [404,431,5,5,54])
            self.assertEqual(compact,[278,431,1,1,6])

    def test_interrupt(self):
        case = witness()
        a,b = next(iter(case.values()))
        for policy,end in ((0,404),(1,278)):
            jobs = dict.fromkeys(range(end+1),(a,b))
            limits = {i:i for i in jobs}
            fixed = capture(jobs,3,-1,3,matrix=True,drain=True)
            full = run(jobs,3,policy,71,FULL)
            partial = run(jobs,3,policy,71,limits)
            check_prefix(fixed,full[:2],partial[:2],limits)
            self.assertEqual(cost(full[1][0]),end)
            for i,info in partial[2].items():
                ahead,setup,ready,built,mask,size,controls,hits,direct = info
                self.assertEqual(controls,max(0,min(3,i-(68 if policy else 98))))
                self.assertFalse(mask and ready!=7)
                self.assertFalse(hits and not built)
                self.assertLessEqual(setup+controls+hits+direct,i)
                self.assertEqual(size,0 if controls<2 else 6 if controls==2 or policy else 54)
            edge = 113 if policy else 197
            info = partial[2]
            self.assertEqual(info[edge-1][3],0)
            self.assertEqual(info[edge][3],1 if policy else 4)
            self.assertEqual([info[q][7] for q in (edge,edge+1)],[0,1])

    def test_phase_wrap(self):
        seed,(left,right) = next(iter(witness().items()))
        jobs = {}
        for width in range(1,65):
            for phase in range(width):
                pulse = '0'*phase+'1'+'0'*(width-phase-1)
                masks = pulse,'1'*width,pulse[::-1]
                job = dict(right,read=masks[0],write=masks[1],reader_ready=masks[2])
                jobs[(*seed[:3],*masks,seed[-1])] = left,job
        rows,logs,info = run(jobs,3,1,192,FULL,0)
        self.assertEqual(len(rows),2080)
        validate(jobs,3,0,rows)
        self.assertEqual(rows,capture(jobs,3,0,7,matrix=True,drain=True))
        self.assertTrue(all(x[3:6]==(0,0,0) and not x[7] for x in info.values()))
        self.assertTrue(any(x[8] for x in info.values()))

    def test_mixed(self):
        pairs = dict(rectangles())
        pairs.update(fresh(90))
        fixed = capture(pairs,5,-1,3,matrix=True,drain=True)
        ref = capture(pairs,5,0,7,matrix=True,drain=True)
        capacities = {k:i%193 for i,k in enumerate(pairs)}
        for policy in (0,1):
            for advance in (0,16,192):
                full = run(pairs,5,policy,capacities,FULL,advance)
                self.assertEqual(full[0],ref)
                limits = {k:max(0,cost(full[1][k])-(i%3-1)) for i,k in enumerate(pairs)}
                cut = run(pairs,5,policy,capacities,limits,advance)
                check_prefix(fixed,full[:2],cut[:2],limits)
                for k,v in full[2].items():
                    if not v[6]:
                        self.assertEqual(v[4:6],(0,0))
                        continue
                    self.assertEqual(v[6],3)
                    mask = used = 0
                    for i in (1,0,2):
                        bits = k[3+i]
                        if '0' not in bits or (policy and bits.count('1')==1):
                            continue
                        if i==0 and all(max(m,n)<=2 for m,_,n in k[-1]):
                            continue
                        if i==2 and k[2][0]*k[2][2]==1:
                            continue
                        if used+len(bits)<=capacities[k]:
                            used += len(bits)
                            mask |= 1<<i
                    self.assertEqual(v[4:6],(mask,used))

    def test_control_cost(self):
        from drain_sweep import workloads
        for pairs,pause,early,late in ((dict(workloads()),11,610,618),(dict(fresh()),5,370,386)):
            base = run(pairs,pause,-1,57)
            compact = run(pairs,pause,1,57)
            slower = [k for k in pairs if finish(base[0][k])<finish(compact[0][k])]
            k, = slower
            case = {k:pairs[k]}
            self.assertEqual([r[:2] for r in replay(case,pause,57)],
                             [[512,early],[515,late],[515,late]])
            for limit in (514,515):
                rows,logs,info = run(case,pause,1,57,limit)
                self.assertEqual(info[k][6],3)
                self.assertEqual(finish(rows[k]),late if limit<515 else early)

    def test_invalid(self):
        a,b = next(iter(witness().values()))
        for p,advance,size in ((2,0,0),(-1,16,1),(1,-1,8),(0,0,-1),(1,16,193)):
            header = f'1\n0 0 7 1 1 1 1 1 1 1 1 1 3 2 3 512 {p} {advance} {size}\n'
            data = header+batch_pair.request(a)+batch_pair.request(b)
            out = subprocess.run([batch_pair.EXE,'--late-pair'],input=data,text=True,capture_output=True)
            self.assertEqual(out.returncode,1)
            self.assertIn('descriptor',out.stderr)
        with self.assertRaises(ValueError):
            capture({},3,0,7,late=True)

    def test_sweep(self):
        data = experiment(validate)
        self.assertEqual([g['count'] for g in data['groups']],[25200,1200,1200])
        self.assertEqual(data['groups'][0]['rows'][0][:3],[40165,2092769,680])
        self.assertEqual(data['groups'][0]['rows'][2][:3],[41794,2010720,472])
        self.assertEqual(data['groups'][2]['rows'][8][8:10],[9,1])
        self.assertEqual(data['prices'],[[41794,37162,34012,29860],
                                         [1161,889,857,745],[645,422,342,216]])
        for g,prices in zip(data['groups'],data['prices']):
            self.assertEqual(g['rows'][3*g['spaces'].index(57)+2][0],prices[0])
            self.assertEqual(prices,sorted(prices,reverse=True))
        sync(data)
